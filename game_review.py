"""Guided single-game review. The original analysis rows stay unchanged."""
from collections import Counter
from copy import copy
from functools import lru_cache
from statistics import mean

from analyzer import chance
from coach import PATTERNS, opening, ranked, describe, variation
from history_review import move_evidence, PHASES, TIPS
from patterns import material
from review_coach import TrainingBranches


GRADES = ('Brilliant','Great','Tricky','Best','Excellent','Good','Book',
          'Inaccuracy','Mistake','Miss','Blunder')
LESSONS = {
    'Ruy López':'ruy','Caro-Kann':'caro','Italian Game':'italian','Scotch Game':'scotch',
    'King’s Gambit Accepted':'gambit','King’s Indian Defense':'indian','Open Sicilian':'sicilian',
    'London System':'london','French Defense':'push','Queen’s Gambit Declined':'tension',
}


def opening_stats(store,name):
    if name=='Opening principles':
        return None
    with store.connect() as db:
        rows=db.execute("SELECT color,result FROM game_history WHERE opening=? AND color IN ('White','Black')",(name,))
        counts=Counter()
        for color,result in rows:
            if result.startswith('Draw') or result=='1/2-1/2':
                counts['draws']+=1
            elif result.startswith(('White wins','Black wins')) or result in ('1-0','0-1'):
                white=result=='1-0' or result.startswith('White')
                counts['wins' if white==(color=='White') else 'losses']+=1
    return dict(total=sum(counts.values()),wins=counts['wins'],losses=counts['losses'],draws=counts['draws'])


def player_stats(moves):
    def accuracy(items):
        return round(mean(m['accuracy'] for m in items),1) if items else None
    decisions=[m for m in moves if not m['forced'] and m['category']!='Book']
    # A transparent single-game quality scale. No assumption about an Elo pool.
    rating=50*round(60*(accuracy(decisions)/100)**3) if len(decisions)>=8 else None
    return dict(counts=Counter(m['category'] for m in moves),accuracy=accuracy(moves),
                rating=rating,decisions=len(decisions),
                phases={p:accuracy([m for m in moves if m['phase']==p]) for p in PHASES})


def classify(m,book,sacrifice,unique,tricky):
    if m['grade']=='Missed mate':return 'Miss'
    if m['grade']=='Allows mate':return 'Blunder'
    if m['error']:
        sign=1 if m['i']%2==0 else -1
        if m['before']*sign>=150 and m['after']*sign<=50 and m['loss']>=10:
            return 'Miss'
        return m['grade']
    if book:return 'Book'
    if not m['forced'] and m['grade']=='Best':
        if sacrifice:return 'Brilliant'
        if unique:return 'Great'
    if tricky and m['loss']<2:return 'Tricky'
    if m['grade']=='Best':return 'Best'
    return 'Excellent' if m['loss']<2 else 'Good'


def advice(m,played,book):
    grade=m['category']
    if grade=='Book':return book['plan']
    if grade=='Brilliant':
        return 'The moved piece can be taken. Stockfish still favors the sacrifice after the recapture. Follow the line to see the compensation.'
    if grade=='Great':
        return 'This was the engine’s top choice. The next candidate scored at least 15 percentage points worse in estimated winning chances.'
    if grade=='Tricky':
        return 'This leaves a narrow defense. The engine’s second reply gives up at least 15 percentage points of estimated winning chances.'
    if m['forced']:return 'This was the only legal move. Look one move earlier for a chance to change the outcome.'
    if not m['error']:return played
    reply=m['reply']
    if m['grade']=='Missed mate':return 'A forced mate was available. Check the king’s escape squares before choosing a move.'
    if m['grade']=='Allows mate':
        return (reply+' delivers checkmate.' if reply.endswith('#') else
                'Stockfish finds a forced mate beginning with '+reply+'.')
    if grade=='Miss':return 'A clear advantage slipped away. Calculate the forcing moves before settling for this continuation.'
    tip=TIPS.get(m['theme'],TIPS['Piece move'])
    if reply:
        return 'After '+m['played']+', the opponent could play '+reply+'. '+tip
    return tip


class GameReview(TrainingBranches):
    def __init__(self,analysis,store):
        super().__init__(analysis.nodes>30000)
        self.analysis=analysis
        g=analysis.g
        if len(analysis.rows)!=len(g.moves) or not g.moves:
            raise ValueError('Finish analyzing the game before starting Game Review.')
        book=opening(g)
        prefix=' '.join(g.labels).replace('+','').replace('#','')+' '
        length=next((len(seq.split()) for seq,*_ in PATTERNS if prefix.startswith(seq+' ')),0)
        if g.history[0]['fen'].split()[0]!='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR':
            length=0
            book=dict(title='Practice position',plan='Review the position from the supplied setup.')
        book.update(plies=length,lesson=LESSONS.get(book['title']),
                    record=opening_stats(store,book['title']) if length else None)

        @lru_cache(maxsize=None)
        def narrow(i):
            if len(g.history[i]['legal'])<2:return False
            lines=ranked(g.engine,g.moves[:i],2,min(analysis.nodes,24000))
            return (len(lines)==2 and lines[0][1][0]==analysis.evaluate(i)[1][0]
                    and chance(lines[0][0])-chance(lines[1][0])>=15)

        moves=[]
        for row in analysis.rows:
            m=move_evidence(analysis,row)
            i=m['i']
            pos,after=g.history[i:i+2]
            m['forced']=len(pos['legal'])==1
            move=g.moves[i]
            sign=1 if i%2==0 else -1
            sacrifice=unique=tricky=False
            if not m['error'] and i>=length and not m['forced']:
                if m['grade']=='Best':
                    reply=analysis.evaluate(i+1)[1]
                    if reply and reply[0][2:4]==move[2:4] and m['after']*sign>=0:
                        taken=g.engine.inspect(g.moves[:i+1]+reply[:1])
                        sacrifice=sign*(material(taken['board'])-material(pos['board']))<=-2
                    unique=not sacrifice and narrow(i)
                if not (unique or sacrifice) and i+1<len(g.moves) and m['loss']<2:
                    tricky=narrow(i+1)
            m['category']=classify(m,i<length,sacrifice,unique,tricky)
            m['coach']=advice(m,describe(pos,after,move),book)
            m['lesson']=('depth' if 'mate' in m['grade'].lower() else
                         'knight' if m['category']=='Brilliant' else
                         'defense' if m['allowed'] else 'push' if m['context']=='Pawn move' else
                         book['lesson'] if m['category']=='Book' else 'candidates')
            moves.append(m)
        key={len(moves)-1}
        if length:key.add(length-1)
        key.update(m['i'] for m in moves if m['category'] in
                   ('Brilliant','Great','Tricky','Blunder','Mistake','Miss'))
        biggest=max((m for m in moves if m['error']),key=lambda m:m['loss'],default=None)
        start=int(g.history[0]['fen'].split()[-1])
        summary='Neither side made a move graded as an error.'
        if biggest:
            i=biggest['i']
            summary=(f"{'Black' if i%2 else 'White'} played {start+i//2}{'…' if i%2 else '.'} "
                     f"{biggest['played']}. "+biggest['coach'])
            if biggest['loss']:
                summary+=f" Estimated winning chances fell by {biggest['loss']:.1f} percentage points."
            key.add(i)
        self.report=dict(result=g.review_result,opening=book,moves=moves,grades=GRADES,keys=sorted(key),
                         sides=[player_stats(moves[::2]),player_stats(moves[1::2])],
                         summary=summary,engine=g.engine.version)

    def retry(self,i):
        a=self.analysis
        if type(i)!=int or not 0<=i<len(a.rows):
            raise ValueError('Choose a reviewed move.')
        g=copy(a.g)
        g.moves,g.labels,g.history=g.moves[:i],g.labels[:i],g.history[:i+1]
        g.resigned=g.finished_as=None
        pv=a.evaluate(i)[1]
        score=a.rows[i]['before']
        return dict(board=g.pos['board'],legal=g.pos['legal'],check=g.pos['check'],
                    black=bool(i%2),blackTurn=bool(i%2),score=score,steps=variation(g,pv,10),
                    branch=self._remember(g,score,pv,i%2))
