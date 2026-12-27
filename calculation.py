"""On-demand calculation practice. Network jobs never use the shared UCI process."""
from collections import deque
import hashlib
import json
import random
from functools import lru_cache

from academy import Practice
from analyzer import load_game
from coach import ranked, variation
from patterns import material
from puzzles import Puzzles, DIFFICULTIES, puzzle_line
from tempo import root, Game
import providers

LOCAL={
    'calculate': ('Calculate the continuation','Build two candidate lines. Predict the toughest reply to each before choosing.'),
    'win': ('Find the winning move','Find the move that preserves a clear advantage. Check the runner-up after solving.'),
    'hold': ('Find the defensive save','Look for a move that keeps the position near level. Checks and counterattacks may buy time.'),
    'sacrifice': ('Find a sound sacrifice','Look for a temporary investment of material. Calculate the compensation after the opponent takes.'),
    'pawn': ('Calculate a pawn move','Which pawn move changes the balance? Check the squares it stops defending.'),
    'personal': ('Recalculate a mistake','Replay a decision from your latest review. Find a stronger continuation.'),
}
THEMES={
    'sacrifice':'Sacrifices','defensiveMove':'Defensive moves','intermezzo':'Intermediate moves',
    'deflection':'Deflection','attraction':'Attraction','quietMove':'Quiet moves','long':'Long combinations',
    'veryLong':'Very long combinations','fork':'Forks','pin':'Pins','skewer':'Skewers','discoveredAttack':'Discovered attacks',
    'capturingDefender':'Remove a defender','doubleCheck':'Double checks','advancedPawn':'Advanced pawns',
    'promotion':'Promotion','mateIn2':'Mate in two','mateIn3':'Mate in three','opening':'Opening tactics',
    'middlegame':'Middlegames','endgame':'Endgames','rookEndgame':'Rook endings'
}


GUIDES={
    'sacrifice':'Before offering material, calculate acceptance and refusal. Name the concrete compensation in each line.',
    'defensiveMove':'Give the opponent an extra turn in your head. Identify the threat and compare a direct defense with a counterattack.',
    'intermezzo':'Delay the obvious recapture. Look for a check or threat that changes the order of the exchange.',
    'deflection':'Which enemy piece is doing two jobs? Find a threat that pulls it away from the more important one.',
    'attraction':'Choose the square where the enemy piece would be most vulnerable. Calculate how to lure it there.',
    'quietMove':'If immediate checks fail, find a move that takes away an escape square or prepares two threats.',
    'long':'Calculate to the next quiet position. Track every capture and re-count the material at the end.',
    'veryLong':'Divide the sequence into forcing moves and defensive resources. Visualize each new position before continuing.',
    'fork':'Identify two valuable targets and a square from which one piece attacks both. Check whether it can be taken.',
    'pin':'Trace a line through the defender to its king or queen. Can you increase pressure on that defender?',
    'skewer':'Find two targets on a line. Force the more valuable one to move, then calculate the capture behind it.',
    'discoveredAttack':'Look behind each movable piece. Can moving it open an attack while creating a second threat?',
    'capturingDefender':'Find the piece holding a target together. Calculate its capture first and check for an intermediate move.',
    'doubleCheck':'Find a move that gives check while uncovering another check. Only a king move can answer both.',
    'advancedPawn':'Count the moves to promotion and identify the square where a blockade could stop the pawn.',
    'promotion':'Calculate all four promotions. A knight check or a smaller piece can avoid a draw.',
    'mateIn2':'Work backward from mate. Which check or threat leaves a mating move against every defense?',
    'mateIn3':'List the escapes after each candidate. Predict two defenses before committing to the final check.',
    'opening':'Look for undefended pieces, uncastled kings and pins on central pawns before developing automatically.',
    'middlegame':'Compare a forcing move with a move that improves your least active piece. Test both against counterplay.',
    'endgame':'Calculate king routes and promotion races. Recheck for stalemate before simplifying.',
    'rookEndgame':'Compare active checks with getting behind a passed pawn. Track which king gets cut off.',
}


for key,(title,guide) in {'pawnEndgame': ('Pawn endgames', 'Count king moves, opposition and spare pawn moves before starting the race.'),
    'knightEndgame': ('Knight endgames', 'Check whether a knight can stop the passer with a fork.'),
    'bishopEndgame': ('Bishop endgames', 'Trace the promotion diagonal and look for pawns fixed on the bishop’s color.'),
    'queenEndgame': ('Queen endgames', 'Calculate checks and king shelter before pushing a passed pawn.'),
    'zugzwang': ('Zugzwang', 'Which squares must the opponent keep guarding? Find a waiting move.'),
    'underPromotion': ('Underpromotion', 'Compare the knight check with rook and bishop promotions. Check stalemate.'),
    'clearance': ('Clearance', 'Find a square or file your own piece needs. How can you vacate it with tempo?'),
    'kingsideAttack': ('Kingside attack', 'Identify a weak point in the pawn shield and count the attackers that can reach it.'),
    'queensideAttack': ('Queenside attack', 'Look for a file leading toward the castled king.'),
    'exposedKing': ('Exposed king', 'Find the safest escape square for the enemy king and cover it.'),
    'backRankMate': ('Back rank mate', 'Check the escape squares and remove the last back rank defender.'),
    'smotheredMate': ('Smothered mate', 'Trap the king behind its own pieces before checking with the knight.'),
    'discoveredCheck': ('Discovered check', 'Move a blocker with a threat while uncovering check.'),
    'hangingPiece': ('Hanging pieces', 'Count attackers and defenders after each forcing reply.'),
    'trappedPiece': ('Trapped pieces', 'Map every retreat before attacking the trapped piece.'),
    'xRayAttack': ('X-ray attacks', 'Look through the blocking piece to the valuable target behind it.'),
    'interference': ('Interference', 'Block a defensive line at its most vulnerable point.'),
    'attackingF2F7': ('Attacking f2 or f7', 'Look for checks that draw the king toward the center.'),
    'mateIn1': ('Mate in one', 'Check every possible king move, capture and block.'),
    'mateIn4': ('Mate in four', 'Calculate the best defense against each check before moving.'),
    'enPassant': ('En passant', 'Check which files and diagonals open when both pawns leave their squares.'),
    'castling': ('Castling', 'Track both the king’s new shelter and the rook’s new line of attack.')}.items():
    THEMES[key]=title
    GUIDES[key]=guide


def save_cache(store,kind,key,value,limit):
    prefix='academy:'+kind+':'
    with store.connect() as db:
        db.execute('INSERT OR REPLACE INTO study_data VALUES (?,?)',(prefix+key,json.dumps(value)))
        db.execute('DELETE FROM study_data WHERE rowid IN (SELECT rowid FROM study_data WHERE id LIKE ? '
                   'ORDER BY rowid DESC LIMIT -1 OFFSET ?)',(prefix+'%',limit))


@lru_cache(maxsize=1)
def seeds():
    # Shortlist from a low-depth MultiPV scan of bundled master games.
    # Entries are [collection, game index, ply]. Recheck before showing one.
    return json.loads((root/'calculation_seeds.json').read_text())


def comparison(engine,moves,lines=None):
    if lines is None:
        n=min(3,len(engine.inspect(moves)['legal']))
        lines=ranked(engine,moves,n,45000)
    from study import evaluation
    from types import SimpleNamespace
    g=SimpleNamespace(engine=engine,moves=moves,pos=engine.inspect(moves))
    return [dict(score=evaluation(score),line=' '.join(x['label'] for x in variation(g,pv,5)))
            for score,pv in lines]


def enrich(practice,title,goal,credit,lines=None,**extra):
    g,i=practice.g,practice.start
    choices=comparison(g.engine,g.moves[:i],lines)
    if title in (LOCAL['sacrifice'][0],LOCAL['pawn'][0],THEMES['sacrifice'],THEMES['advancedPawn']):
        practice.balance()
    practice.data.update(credit=credit,choices=choices,**extra)
    practice.data['lesson']=dict(title=title,group='Calculation',key='drill',
        theory=goal,goal='Predict both sides. The score measures a match to one reference line.',
        takeaway='Compare the candidate moves below. Evaluations are from the starting player’s side and depend on search depth.')
    return practice


class Trainer:
    def __init__(self,study):
        self.study=study
        self.puzzles=Puzzles(study.engine)
        self.fetch=providers.ProviderJob()
        self.recent=deque(maxlen=32)
        self.notes={}

    def generate(self,data):
        from study import library
        theme=data.get('theme','calculate')
        depth=data.get('depth',3)
        if theme not in LOCAL or type(depth)!=int or depth not in (3,5,7,9):
            raise ValueError('Choose a listed calculation exercise and depth.')
        engine=self.study.engine
        if theme=='personal':
            items=self.study.read('review',[])
            pool=list(range(len(items)))
            if not pool:raise ValueError('Review your games under Recommended for you first.')
        elif theme in ('calculate','pawn'):
            pool=[(name,n,int(i)) for name,games in library().items() for n,d in enumerate(games)
                  for i,tags in d['tags'].items() if int(i)>=10 and (theme!='pawn' or 'Pawn' in tags)]
        else:
            pool=[tuple(x) for x in seeds()[theme]]
        random.shuffle(pool)
        pool.sort(key=lambda key:(theme,key) in self.recent)
        for key in pool[:(35 if theme=='sacrifice' else 20)]:
            if theme=='personal':
                item=items[key]
                source,_=load_game(engine,item['pgn'],None)
                moves=source.moves[:item['row']['i']]
                credit='Your review · Game '+str(item['row']['game']+1)+' · Move '+str(len(moves)//2+1)
            else:
                name,n,i=key
                game=library()[name][n]
                moves=game['moves'][:i]
                credit=' vs '.join(game['players'])+' · '+game['date']+' · Move '+str(i//2+1)
            pos=engine.inspect(moves)
            if len(pos['legal'])<2:continue
            lines=ranked(engine,moves,min(3,len(pos['legal'])),45000)
            if len(lines)<2:continue
            best,pv=lines[0]
            second=lines[1][0]
            if len(pv)<depth and abs(best)<90000:continue
            if theme=='win' and not (best>=160 and second<=50):continue
            if theme=='hold' and not (abs(best)<=40 and second<=-150):continue
            if theme=='pawn' and pos['board'][pv[0][:2]].lower()!='p':continue
            if theme=='sacrifice':
                if best<50 or len(pv)<3 or pv[1][2:4]!=pv[0][2:4]:continue
                after=engine.inspect(moves+pv[:2])
                delta=(material(after['board'])-material(pos['board']))*(1 if len(moves)%2==0 else -1)
                if delta>-2:continue
            g=Game(engine)
            try:
                for move in moves:g.play(move)
                practice=Practice.from_line(g,pv[:depth])
            except ValueError:
                continue
            if len(pv)<depth and not practice.data['result']:continue
            self.recent.append((theme,key))
            return enrich(practice,*LOCAL[theme],credit,lines)
        raise ValueError('No matching line found in this sample. Try a shorter line or another theme.')

    def online(self,data):
        if 'token' not in data:
            theme,difficulty=data.get('theme'),data.get('difficulty')
            if theme not in THEMES or difficulty not in DIFFICULTIES:
                raise ValueError('Choose a listed Lichess theme and difficulty.')
            job=self.fetch.launch(lambda:dict(raw=self.puzzles.online(theme,difficulty)))
            self.selection=theme,difficulty
            return job
        result=self.fetch.poll(data['token'])
        if 'pending' in result:return result
        theme,difficulty=self.selection
        try:
            practice,p=self.build(result['raw'],theme)
            self.study.remember(result['raw'],theme,difficulty)
            credit='Live Lichess'
        except (KeyError,ValueError,TypeError,IndexError,AttributeError,OverflowError):
            options=[raw for raw,t,d in self.study.downloads.values() if (t,d)==(theme,difficulty)]
            if not options:
                raise ValueError('Lichess unavailable. Choose a saved puzzle or Stockfish practice.')
            fresh=[r for r in options if r['puzzle']['id'] not in self.recent]
            practice,p=self.build(random.choice(fresh or options),theme)
            credit='Lichess unavailable · cached this session'
        self.recent.append(p['id'])
        saved=any(item['id']==p['id'] for item in self.study.store.saved_puzzles())
        return enrich(practice,THEMES[theme],GUIDES[theme],credit+' · Rating '+str(p['rating']),
                      downloadable=True,saved=saved)

    def build(self,raw,theme):
        g,moves,p=puzzle_line(self.study.engine,raw,theme)
        if not all(isinstance(m,str) for m in moves):raise ValueError('Invalid solution.')
        return Practice.from_line(g,moves,p['id']),p

    def reopen(self,pid,source):
        if source=='session':
            if pid not in self.study.downloads:raise ValueError('Puzzle session expired.')
            raw,theme,_=self.study.downloads[pid]
            practice,p=self.build(raw,theme)
            saved=any(x['id']==pid for x in self.study.store.saved_puzzles())
            return enrich(practice,THEMES[theme],GUIDES[theme],'This session · Rating '+str(p['rating']),
                          downloadable=True,saved=saved)
        raw=self.study.store.saved_puzzles(pid)
        theme=next((t for t in raw['puzzle']['themes'] if t in THEMES),None)
        if not theme:raise ValueError('Unknown puzzle theme.')
        practice,p=self.build(raw,theme)
        return enrich(practice,THEMES[theme],GUIDES[theme],'Saved Lichess · Rating '+str(p['rating']),saved=True)

    def explain(self,data):
        practice=getattr(self.study,'practice',None)
        if not practice or practice.token!=data.get('token'):
            raise ValueError('Reopen your position first.')
        name=data.get('provider')
        if name not in providers.PROVIDERS or not isinstance(data.get('model',''),str):raise ValueError('Select an AI provider and model.')
        model=(data.get('model') or providers.PROVIDERS[name][3]).strip()
        if not model or len(model)>160:raise ValueError('Select a model.')
        g,i=practice.g,practice.start
        payload=dict(fen=g.history[i]['fen'],reference=g.labels[i:],
            candidates=practice.data.get('choices') or comparison(g.engine,g.moves[:i]),
            focus=practice.data.get('lesson',{}).get('title','Explain this exercise'),
            patterns=self.study.read('skills',[])[:3])
        cache=hashlib.sha256(json.dumps([name,model,payload]).encode()).hexdigest()
        saved=self.notes.get(cache) if practice.data.get('downloadable') else self.study.read('academy:note:'+cache,None)
        if saved:return dict(answer=saved,cached=True)
        key=providers.configured_keys()[providers.PROVIDERS[name][2]]
        if not key and name!='LM Studio':raise ValueError('Configure the provider key in .env first.')
        def run():
            reply=providers.request(name,model,key,payload,max_tokens=1500,prompt=(
                'Teach this chess position in under 180 words. Explain the idea, the hardest defense, '
                'why a plausible alternative differs, then give one visualization exercise. Use the supplied '
                'Stockfish candidates only for concrete evaluations. They are from the starting side. '
                'The reference line is illustrative and can differ. Never invent moves. Adapt the advice '
                'to the supplied recurring patterns when relevant.'))
            if reply.get('answer'):
                if practice.data.get('downloadable'):self.notes[cache]=reply['answer'][:12000]
                else:save_cache(self.study.store,'note',cache,reply['answer'][:12000],24)
            return reply
        return self.study.ai.launch(run)
