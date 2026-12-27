"""Read-only main-line review, independent of the live Tempo session."""
import re
import math
from types import SimpleNamespace

from tempo import Game, notation
from coach import ranked, variation


def practice_root(engine,tags,live):
    """Verify the seed from legal moves. Never send arbitrary PGN FEN text to UCI."""
    from practice import ENDINGS, PositionEngine
    fen=tags.get('FEN')
    if hasattr(live,'practice') and live.history[0]['fen']==fen:
        return Game(live.engine)
    layout=tags.get('TempoLayout')
    if layout:
        known={value[0] for value in ENDINGS.values()}
        mirrored={'/'.join(rank[::-1] for rank in item.split('/')) for item in known}
        if layout not in known|mirrored:
            raise ValueError('Unknown endgame setup.')
        seed=Game(PositionEngine(engine,layout+' w - - 0 1'))
    else:
        seed=Game(engine)
    moves=tags.get('TempoSeed','').split()
    if len(moves)>64:
        raise ValueError('Invalid practice setup.')
    for move in moves:
        seed.play(move)
    if not fen or seed.pos['fen']!=fen or len(moves)%2:
        raise ValueError('Use a standard PGN or a practice PGN exported by Tempo.')
    return Game(PositionEngine(engine,seed.pos['fen']))


def load_game(engine, pgn, live):
    if not isinstance(pgn, str):
        raise ValueError('Paste one PGN.')
    if not pgn.strip():
        # Snapshot immutable position records without replaying every engine move.
        from copy import copy
        g=copy(live)
        g.moves,g.labels,g.history=live.moves.copy(),live.labels.copy(),live.history.copy()
        g.review_result=live.result() or 'In progress'
        g.resigned=None
        side=live.finished_as[0] if live.finished_as else live.side
        players = ['Opponent','You'] if side=='b' else ['You','Opponent']
    else:
        g=Game(engine)
        headers = re.findall(r'^\s*\[(\w+)\s+"(.*?)"\s*\]',pgn,re.M)
        if sum(tag=='Event' for tag,_ in headers)>1:
            raise ValueError('Load one game at a time.')
        tags = dict(headers)
        if 'FEN' in tags or tags.get('SetUp')=='1':
            g=practice_root(engine,tags,live)
        players = [tags.get(k,k)[:55] for k in ('White','Black')]
        text = re.sub(r'\[[^\]]*\]|\{[^}]*\}|;[^\n]*|\$\d+', ' ', pgn)
        # Skip nested analysis variations and retain the played main line.
        depth=0
        main=[]
        for c in text:
            if c=='(':
                depth+=1
            elif c==')':
                depth-=1
                main.append(' ')
            elif not depth:
                main.append(c)
            if depth<0:
                raise ValueError('Unexpected closing parenthesis.')
        if depth:
            raise ValueError('Incomplete PGN variation.')
        text=re.sub(r'\d+\.(?:\.\.)?', ' ', ''.join(main))
        outcome=tags.get('Result')
        for raw in text.split():
            if raw in ['1-0','0-1','1/2-1/2','*','½-½']:
                outcome=raw
                break
            if raw in ('...','e.p.'):
                continue
            token=raw.rstrip('!?+#').replace('0','O').replace('=','')
            moves=[m for m in g.pos['legal'] if m==token or notation(g.pos,m).replace('=','')==token]
            if len(moves)!=1 or g.result():
                raise ValueError(f'Cannot read {raw[:20]} on move {len(g.moves)//2+1}. Check the notation.')
            if len(g.moves)>=600:
                raise ValueError('Maximum game length is 300 full moves.')
            g.play(moves[0])
        g.review_result=g.result() or {'1-0':'White wins','0-1':'Black wins','1/2-1/2':'Draw',
                                       '½-½':'Draw','*':'Unfinished'}.get(outcome,'Result unknown')
    if not g.moves:
        raise ValueError('Play a move or paste a game to analyze.')
    return g,players


def chance(score):
    return 100/(1+math.exp(-.00368208*max(-1600,min(1600,score))))


def grade_move(before, following, match):
    loss=0 if match else max(0,chance(before)-chance(-following))
    if match:
        grade='Best'
    elif before>90000 and -following<90000:
        grade='Missed mate'
    elif following>90000 and before>-90000:
        grade='Allows mate'
    else:
        grade=('Blunder' if loss>=20 else 'Mistake' if loss>=10 else
               'Inaccuracy' if loss>=5 else 'Good')
    return grade, loss


class Analysis:
    def __init__(self, engine, pgn, live, deep=False):
        self.g,self.players=load_game(engine,pgn,live)
        self.nodes=120000 if deep else 30000
        self.scores={}
        self.preview_scores={}
        self.rows=[]

    def timeline(self):
        """All actual positions are ready before the engine finishes grading."""
        g=self.g
        return dict(start=g.history[0]['board'],
                    first=int(g.history[0]['fen'].split()[-1]),
                    moves=[dict(move=m,label=g.labels[i],board=g.history[i+1]['board'])
                           for i,m in enumerate(g.moves)])

    def evaluate(self,i):
        if i not in self.scores:
            pos=self.g.history[i]
            if i==len(self.g.moves) and self.g.result():
                value=(-100000 if not pos['legal'] and pos['check'] else 0,[])
            else:
                value=ranked(self.g.engine,self.g.moves[:i],1,self.nodes)[0]
            self.scores[i]=value
        return self.scores[i]

    def batch(self, start):
        if type(start)!=int or not 0<=start<=len(self.rows):
            raise ValueError('Invalid offset.')
        g=self.g
        end=min(len(g.moves),start+(2 if self.nodes>30000 else 5))
        for i in range(len(self.rows),end):
            before,pv=self.evaluate(i)
            following,_=self.evaluate(i+1)
            sign=1 if i%2==0 else -1
            match=g.moves[i]==pv[0]
            grade,loss=grade_move(before,following,match)
            best=notation(g.history[i],pv[0])
            if before==99999:
                best+='#'
            elif (g.history[i+1] if match else g.engine.inspect(g.moves[:i]+[pv[0]]))['check']:
                best+='+'
            self.rows.append(dict(i=i,played=g.labels[i],best=best,grade=grade,
                                  before=before*sign,after=-following*sign,loss=round(loss,1),
                                  accuracy=round(max(0,103.1668*math.exp(-.04354*loss)-3.1668),1)))
        return dict(total=len(g.moves),players=self.players,rows=self.rows[start:end])

    def detail(self,i,preview_only=False):
        if type(i)!=int or not 0<=i<len(self.rows):
            raise ValueError('This move has not been analyzed yet.')
        g=self.g
        view=SimpleNamespace(engine=g.engine,pos=g.history[i],moves=g.moves[:i])
        _,best=self.evaluate(i)
        _,reply=self.evaluate(i+1)
        if preview_only:
            # The optional evaluation bar stays on the game, so only render
            # these branches. The actual moves have already been sent.
            return dict(board=view.pos['board'],best=variation(view,best,8),
                        response=variation(view,[g.moves[i]]+reply,9))
        def steps(line):
            result=variation(view,line,8)
            prefix=g.moves[:i]
            for step in result:
                prefix=prefix+[step['move']]
                key=tuple(prefix)
                if prefix==g.moves[:len(prefix)]:
                    value=self.evaluate(len(prefix))[0]
                elif key in self.preview_scores:
                    value=self.preview_scores[key]
                elif step['label'].endswith('#'):
                    value=-100000
                elif step['why'].startswith('Stalemate'):
                    value=0
                else:
                    value=ranked(g.engine,prefix,1,5500)[0][0]
                    self.preview_scores[key]=value
                step['eval']=value*(-1 if len(prefix)%2 else 1)
            return result
        return dict(board=view.pos['board'],played=steps(g.moves[i:i+8]),
                    response=steps([g.moves[i]]+reply),best=steps(best))
