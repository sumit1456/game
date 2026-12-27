"""Bounded searches for a tempting capture, plus separate illustrative positions."""
from copy import copy
from coach import ranked, variation
from patterns import find_bait
from practice import PositionEngine
from strategy import game_phase
from tempo import Game


def example(engine, phase, side, labels=()):
    dark=side=='b'
    if phase=='Opening':
        demo=Game(engine)
        if not dark and list(labels[:2])==['e4','c6']:
            setup='e2e4 c7c6 d2d4 d7d5 b1c3 d5e4 c3e4 b8d7'
            line='d1e2 g8f6 e4d6'
            defense='d1e2 d7f6 g1f3'
            name='Caro-Kann · smothered mate'
            text='Put the queen opposite the king. If the wrong knight develops, the other knight blocks the king’s escape. The pinned pawn cannot take your knight. Moving the blocking knight first avoids mate.'
        elif dark and list(labels[:2])==['e4','e5']:
            setup='e2e4 e7e5 f2f4'
            line='d7d5 f4e5 d8h4 g2g3 h4e4 d1e2 e4h1'
            defense='d7d5 e4d5 e5e4'
            name='King’s Gambit · Falkbeer counterattack'
            text='Challenge the center. Taking the wrong pawn exposes a diagonal to the king. Two queen checks can lead to a rook capture. White can avoid this by taking the central pawn instead.'
        elif dark:
            setup='d2d4 d7d5 c2c4 e7e6 b1c3 g8f6 c1g5 b8d7 c4d5'
            line='e6d5 c3d5 f6d5 g5d8 f8b4 d1d2 b4d2 e1d2 e8d8'
            defense='e6d5 e2e3 f8e7'
            name='Elephant trap'
            text='White thinks the knight is pinned to the queen. After the pawn grab, move the knight anyway. A bishop check forces White to give the queen back. White can develop instead.'
        else:
            setup='e2e4 e7e5 g1f3 d7d6 f1c4 c8g4 b1c3 g7g6'
            line='f3e5 g4d1 c4f7 e8e7 c3d5'
            defense='f3e5 d6e5 d1g4'
            name='Légal’s trap'
            text='The knight leaves the queen exposed. If the bishop takes the queen, the other three pieces deliver mate. Capturing the knight instead avoids mate.'
        for move in setup.split():
            demo.play(move)
        index=len(demo.moves)
    else:
        if phase=='Middlegame':
            layout='1r4k1/5ppp/8/3Q4/7q/8/5PPP/4R1K1'
            line='d5b7 b8b7 e1e8'
            defense='d5b7 h4d8 b7c6'
            name='Deflect the back-rank defender'
            text='Offer the queen to draw the rook off the back rank. The trapped king has no escape from your rook. The opponent can use the queen to reinforce the back rank instead.'
        else:
            layout='8/8/8/8/8/6q1/5k2/4R2K'
            line='e1f1 f2f1'
            defense='e1f1 f2e3 f1c1'
            name='Stalemate escape'
            text='A last chance in a difficult ending. Offer the rook with check. If the king captures it, your king has no legal move and the game is drawn. Stepping away keeps the winning chances.'
        if dark:
            layout='/'.join(layout.swapcase().split('/')[::-1])
            flip=str.maketrans('12345678','87654321')
            line,defense=line.translate(flip),defense.translate(flip)
        demo=Game(PositionEngine(engine,layout+' w - - 0 1',black_example=dark))
        index=int(dark)
    return dict(example=True,kind=name,text=text,board=demo.pos['board'],index=index,
                steps=variation(demo,line.split(),12),defense=variation(demo,defense.split(),12))


def scan(g):
    """Look now, then after one or two pairs of moves from competitive lines."""
    rows=ranked(g.engine,g.moves,min(4,len(g.pos['legal'])),65000)
    paths=[pv for score,pv in rows if rows[0][0]-score<=50][:2]
    for depth in (0,2,4):
        for pv in (paths[:1] if not depth else paths):
            if len(pv)<depth:
                continue
            prefix=pv[:depth]
            view=copy(g)
            view.moves,view.labels,view.history=g.moves.copy(),g.labels.copy(),g.history.copy()
            for move in prefix:
                if view.result() or move not in view.pos['legal']:
                    break
                view.play(move)
            if view.result() or len(view.moves)!=len(g.moves)+depth:
                continue
            choices=ranked(g.engine,view.moves,min(3,len(view.pos['legal'])),32000) if depth else rows
            bait=find_bait(view,choices)
            if not bait:
                continue
            intro=variation(g,prefix)
            bait['steps']=intro+variation(view,bait.pop('line'),10)
            bait['defense']=intro+bait['defense']
            bait['setup']=1+depth//2
            if intro:
                route=' '.join(item['label'] for item in intro)
                bait['text']=f'Only if the game follows {route}. '+bait['text']
            return bait
    labels=getattr(g,'practice',{}).get('labels',[])+g.labels
    return example(g.engine,game_phase(g),g.side,labels)
