"""Independent study boards and approximate playing preferences."""
from collections import Counter
from functools import lru_cache
from types import SimpleNamespace
import json

import secrets
import player_archive as archive
import providers
from tempo import Game, root, notation, names
from analyzer import load_game
from coach import opening, ranked, threats, variation
from strategy import strategy

STYLES={'Tal':'Forcing moves and piece offers', 'Carlsen':'Sustained pressure and active endings',
        'Sindarov':'Counterplay and central pawn breaks', 'Karpov':'Restricting replies',
        'Capablanca':'Simplification and king activity'}


@lru_cache(maxsize=1)
def library():
    return json.loads((root/'masters.json').read_text())


def profile(games):
    counts=Counter()
    first=Counter()
    for game in games:
        first[' '.join(game['start'])]+=1
        for tags in game['tags'].values():
            counts.update(tags)
    total=sum(counts[t] for t in ('Opening','Middlegame','Endgame'))
    return dict(total=total,pair=first.most_common(1)[0],
                rates={k:round(100*counts[k]/total,1) for k in ('Check','Capture','Pawn')})


def style_weights(game,name,pool,weights):
    games=library()[name]
    n=len(game.moves)
    book=Counter(d['moves'][n] for d in games if d['side']==n%2 and len(d['moves'])>n
                 and d['moves'][:n]==game.moves) if not hasattr(game,'practice') else {}
    rates=profile(games)['rates']
    factors=[]
    for _,pv in pool:
        m=pv[0]
        b=game.pos['board']
        after=game.engine.inspect(game.moves+[m])
        dest=m[2:4]
        piece=b[m[:2]].lower()
        capture=b[dest]!='.'
        check=after['check']
        pressure=len(threats(after['board'],dest)[0])
        can_take=any(reply[2:4]==dest for reply in after['legal'])
        end=sum(p.lower() in 'qrbn' for p in b.values())<=6
        bonus={'Tal':4*check+3*(can_take and not capture and piece in 'bnrq')+pressure,
               'Carlsen':2*pressure+3*(end and piece in 'krp')+(not capture),
               'Sindarov':3*(piece=='p' and dest[0] in 'cdef')+2*check+2*pressure,
               'Karpov':60/(4+len(after['legal']))+2*(not can_take and not capture),
               'Capablanca':3*capture+4*(end and piece=='k')+2*(capture and can_take)}[name]
        measured=(rates['Check']*check+rates['Capture']*capture+rates['Pawn']*(piece=='p'))/30
        factors.append(1+bonus+measured+5*book.get(m,0))
    return [w*f for w,f in zip(weights,factors)]


def save_review(store,series):
    from academy import catalog
    relevant=({'row':m,'opening':series.entries[m['game']].get('opening','')}
              for m in series.moves if m['error'])
    recommendations=catalog(relevant)['recommendations']
    items=[]
    for row in sorted((m for m in series.moves if m['error']),key=lambda m:-m['loss']):
        entry=series.entries[row['game']]
        items.append(dict(pgn=entry['pgn'],opening=entry.get('opening',''),row=row))
        if len(items)==30:
            break
    with store.connect() as db:
        store.replace_review(db,items)
        db.execute('INSERT OR REPLACE INTO study_data VALUES (?,?)',('skills',json.dumps(recommendations)))


def match(g,row,games):
    i=row['i']
    targets=set(row['missed']+row['allowed'])
    if 'Material gain' in targets:
        targets.add('Capture')
    if row['context']=='Pawn move':
        targets.add('Pawn')
    if row['context']=='Capture':
        targets.add('Capture')
    options=[]
    for index,d in enumerate(games):
        prefix=0
        for x,y in zip(g.moves[:min(i,10)],d['moves']):
            if x!=y: break
            prefix+=1
        for ply,tags in d['tags'].items():
            if tags[0]!=row['phase']:continue
            common=targets.intersection(tags)
            reasons=[tags[0]]+sorted(common)
            same=d['side']==i%2
            if same: reasons.append('same color')
            if prefix>=2:reasons.append(f'{prefix} opening plies shared')
            score=len(common)*12+prefix+3*same-min(3,abs(int(ply)-i)/10)
            options.append((score,index,int(ply),reasons))
    if options:
        _,index,ply,reasons=max(options)
        return dict(index=index,ply=ply,why=' · '.join(reasons))


def evaluation(score):
    if abs(score)>90000:
        return ('Mate in ' if score>0 else 'Facing mate in ')+str(100000-abs(score))
    return f'{score/100:+.2f}'


def intent(g,i,phase):
    move=g.moves[i]
    src,dst=move[:2],move[2:4]
    b=g.history[i]['board']
    piece=b[src].lower()
    if g.labels[i].endswith('#'):return 'The last check leaves no escape.'
    if i+1<len(g.moves) and g.moves[i+1][2:4]==dst and b[dst]=='.' and piece in 'nbrq':
        return f'The {dst} piece was taken immediately. Check what opened up and whether the next forcing move justifies the offer.'
    if piece=='k' and abs(ord(src[0])-ord(dst[0]))==2:
        return 'Castling brings the rook into play. Which file can it use next?'
    if piece=='p':
        if phase=='Endgame':return f'Count how many moves the {dst} pawn needs to promote. Can the other king catch it?'
        return (f'Challenge the center from {dst}. Check which bishop or rook benefits if pawns trade.' if dst[0] in 'cdef'
                else f'Gain space on the {"king" if dst[0] in "gh" else "queen"}side. Check the squares left behind at {src}.')
    if piece=='r':return f'Look down the {dst[0]}-file from {dst}. Can the rook enter the other side’s second rank?'
    if phase=='Endgame' and piece=='k':return f'Use the king on {dst} to support a pawn or approach a weakness.'
    if i+2<len(g.moves) and g.moves[i+2][:2]==dst:
        return f'{dst} was a stepping stone. The same piece continued to {g.moves[i+2][2:4]} on its next turn.'
    return f'Compare the squares controlled from {src} and {dst}. Look for a target the next piece can join in attacking.'


class Study:
    def __init__(self,store,engine):
        self.store,self.engine=store,engine
        self.preview=None
        self.download=providers.ProviderJob()
        self.ai=providers.Explanations()
        self.catalogs={name:providers.ProviderJob() for name in providers.PROVIDERS}
        self.replay=lru_cache(maxsize=4)(self.replay)
        self.downloads={}
        self.style=self.read('style','normal')

    def read(self,key,default):
        if key=='review':return self.store.review()
        with self.store.connect() as db:
            row=db.execute('SELECT value FROM study_data WHERE id=?',(key,)).fetchone()
            return json.loads(row[0]) if row else default

    def set_style(self,name):
        if name!='normal' and name not in STYLES:
            raise ValueError('Unknown style.')
        with self.store.connect() as db:
            db.execute('INSERT OR REPLACE INTO study_data VALUES (?,?)',('style',json.dumps(name)))
        self.style=name

    def player_menu(self):
        counts={name:len(games) for name,games in library().items()}
        with self.store.connect() as db:
            for name,n in db.execute('SELECT player,count(*) FROM study_games GROUP BY player'):
                counts[name]=counts.get(name,0)+n
        return dict(directory=archive.DIRECTORY,counts=counts)

    def games(self,name):
        if name.startswith('preview:'):
            if not self.preview or name!=self.preview[0]:
                raise ValueError('Preview expired. Fetch the player again.')
            return self.preview[2]
        archive.player_label(name)
        with self.store.connect() as db:
            rows=db.execute('SELECT game FROM study_games WHERE player=?',(name,))
            games=list(library().get(name,[]))+[json.loads(row[0]) for row in rows]
        return sorted(games,key=lambda g:g['date'].replace('?','0'),reverse=True)

    def fetch_player(self,data):
        if 'token' in data:
            return self.download.poll(data['token'])
        player=data['player']
        label=archive.player_label(player)
        n=int(data['count'])
        if not 1<=n<=50:raise ValueError('Choose a game count between 1 and 50.')
        def load():
            try:
                games=archive.fetch(player,n)
            except ValueError as exc:
                return dict(error=str(exc))
            except Exception:
                return dict(error='Could not download or read that game archive. Try again later.')
            key='preview:'+secrets.token_hex(12)
            self.preview=(key,player,games)
            return dict(name=key,label=label,count=len(games),player=player)
        return self.download.launch(load)

    def save_player(self,data):
        preview=self.preview
        if not preview or data['name']!=preview[0]:
            raise ValueError('Fetch the player before saving.')
        _,name,games=preview
        if 'index' in data:
            games=[games[int(data['index'])]]
        bundled={tuple(d['moves']) for d in library().get(name,[])}
        added=0
        with self.store.connect() as db:
            db.execute('INSERT OR IGNORE INTO study_players VALUES (?)',(name,))
            for game in games:
                if tuple(game['moves']) in bundled:continue
                added+=db.execute('INSERT OR IGNORE INTO study_games VALUES (?,?,?)',
                                  (name,' '.join(game['moves']),json.dumps(game,separators=(',',':')))).rowcount
        return dict(added=added,**self.player_menu())

    def replay(self,moves):
        g=Game(self.engine)
        for m in moves:g.play(m)
        return g

    def master(self,name,index):
        return self.replay(tuple(self.games(name)[index]['moves']))

    def remember(self,raw,theme,difficulty):
        p=raw['puzzle']
        # Retain only the playable line, without Lichess player metadata.
        clean=dict(game=dict(pgn=raw['game']['pgn']),puzzle=dict(id=p['id'],rating=int(p['rating']),
                   solution=p['solution'],themes=[t for t in p['themes'] if isinstance(t,str) and t.isalnum()]))
        self.downloads[p['id']]=(clean,theme,difficulty)

    def handle(self,data):
        action=data['task']
        if action=='savePuzzle':
            pid=data['id']
            if pid not in self.downloads:raise ValueError('This puzzle session has ended.')
            self.store.save_puzzle(self.downloads[pid][0])
            return dict(saved=True,puzzles=self.store.saved_puzzles())
        if action=='curriculum':
            from academy import catalog
            data=catalog(self.read('review',[]))
            from calculation import LOCAL,THEMES,GUIDES
            data.update(puzzles=self.store.saved_puzzles(),recommendations=self.read('skills',data['recommendations']),
                        topics={k:v[0] for k,v in LOCAL.items()},themes=THEMES,guides=GUIDES,providers=providers.options())
            return data
        if action in ('calculation','academyAI'):
            from calculation import Trainer
            if not hasattr(self,'trainer'):self.trainer=Trainer(self)
            if action=='academyAI':return self.trainer.explain(data)
            if data.get('source') in ('saved','session'):
                lesson=self.trainer.reopen(data['theme'],data['source'])
            elif data.get('source')=='lichess':
                lesson=self.trainer.online(data)
                if isinstance(lesson,dict):return lesson
            else:
                lesson=self.trainer.generate(data)
            self.practice=lesson
            return lesson.data
        if action=='lesson':
            from academy import Practice
            self.practice=Practice(self.engine,data.get('key'))
            return self.practice.data
        if action in ('continueLesson','playLesson'):
            if not hasattr(self,'practice'):
                raise ValueError('Reopen the lesson to continue.')
            if action=='playLesson':return self.practice.play(data)
            return self.practice.branch(data)
        if action=='players':return self.player_menu()
        if action=='fetchPlayer':return self.fetch_player(data)
        if action=='savePlayer':return self.save_player(data)
        if action=='models':
            job=self.catalogs[data['provider']]
            return job.poll(data['token']) if 'token' in data else job.refresh(data)
        if action=='poll':
            return self.ai.poll(data['token'])
        name=data['name']
        games=self.games(name)
        limit=int(data.get('limit',5))
        if not 1<=limit<=len(games):raise ValueError('Choose 1 to '+str(len(games))+' games.')
        if action=='list':
            items=self.read('review',[])
            return dict(games=[{k:v for k,v in d.items() if k not in ('moves','tags')} for d in games],
                        profile=profile(games[:limit]),style=STYLES.get(name),providers=providers.options(),
                        lessons=[dict(phase=d['row']['phase'],theme=d['row']['theme'],i=d['row']['i'],
                                      game=d['row']['game']) for d in items])
        index=int(data['index'])
        personal=data.get('personal') is True
        if personal:
            if action=='explain':raise ValueError('Personal games stay local.')
            item=self.read('review',[])[index]
            g,players=load_game(self.engine,item['pgn'],None)
            row=item['row']
            i=row['i']
            side=i%2
        else:
            d=games[index]
            g=self.replay(tuple(d['moves']))
            players=d['players']
            side=d['side']
            i=int(data.get('ply',side))
        if not 0<=i<len(g.moves):raise ValueError('Choose an available move.')
        pos=g.history[i]
        view=SimpleNamespace(engine=self.engine,moves=g.moves[:i],labels=g.labels[:i],pos=pos,side='wb'[i%2])
        actual=variation(view,g.moves[i:],6)
        phase,focus=strategy(view,actual)
        if action=='explain':
            score,pv=ranked(self.engine,view.moves,1)[0]
            return self.ai.start(data,dict(fen=pos['fen'],recent=g.labels[max(0,i-6):i],
                played=g.labels[i:i+6],engine=[s['label'] for s in variation(view,pv,6)],
                phase=phase,scoreForMover=evaluation(score)),None if name.startswith('preview:') else self.store)
        result=dict(**pos,side='wb'[side],moves=view.moves,players=players,phase=phase,
                    i=i,length=len(g.moves),focus=focus,recent=view.labels[-6:],
                    opening=opening(view)['title'],personal=personal)
        if personal:
            result.update(match=match(g,row,games[:limit]),theme=row['theme'],grade=row['grade'])
        else:
            result['jumps']={phaseName:next((int(j) for j,t in d['tags'].items() if t[0]==phaseName),None)
                             for phaseName in ('Opening','Middlegame','Endgame')}
        if action=='position':return result
        guess=data.get('guess')
        if guess and guess not in pos['legal']:raise ValueError('Try a legal move.')
        score,pv=ranked(self.engine,view.moves,1,72000)[0]
        best=variation(view,pv,6)
        def compare(m):
            if m==pv[0]:return score,pv
            after=self.engine.inspect(view.moves+[m])
            if not after['legal']:return (99999 if after['check'] else 0),[m]
            value,line=ranked(self.engine,view.moves+[m],1,48000)[0]
            return -value,[m]+line
        played,defense=compare(g.moves[i])
        reason=intent(g,i,phase)
        if name=='Tal' and not personal and d['featured'] and i==41:
            reason='Tal offers his knight on f4. After gxf4 exf4 the g-pawn has left the king’s shelter and Black’s bishop on g7 has a clearer diagonal. Watch how the queen takes b2 and the pawn on f4 later pushes to f3.'
        follow=[]
        for j in range(i,min(len(g.moves),i+7),2):
            move=g.moves[j]
            role=names[g.history[j]['board'][move[:2]].lower()]
            follow.append(f'{role} to {move[2:4]}')
        result.update(actual=actual,best=best,score=evaluation(score),played=evaluation(played),
                      defense=variation(view,defense,6),idea=reason,sequence=' → '.join(follow))
        if guess:
            value,line=compare(guess)
            result.update(attempt=variation(view,line,6),feedback=notation(pos,guess)+' · '+evaluation(value)+' · '+
                          ('Top engine move' if guess==pv[0] else 'Matches the game' if guess==g.moves[i]
                           else 'Also competitive' if value>=score-45 else 'Compare the reply'))
        return result
