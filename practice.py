"""Generate standalone, White-to-move training positions using local Stockfish."""
import random
import re

from tempo import Game, Engine
from coach import ranked

PHASES = ('Opening', 'Middlegame', 'Endgame')

# Only use legal opening prefixes. Continue with varied engine lines for the middle game.
OPENINGS = {
    'Italian Game': 'e2e4 e7e5 g1f3 b8c6 f1c4 f8c5',
    'Two Knights Defense': 'e2e4 e7e5 g1f3 b8c6 f1c4 g8f6',
    'King’s Gambit Accepted': 'e2e4 e7e5 f2f4 e5f4',
    'Falkbeer Countergambit': 'e2e4 e7e5 f2f4 d7d5',
    'Ruy López': 'e2e4 e7e5 g1f3 b8c6 f1b5 a7a6',
    'Scotch Game': 'e2e4 e7e5 g1f3 b8c6 d2d4 e5d4',
    'Sicilian Defense': 'e2e4 c7c5 g1f3 d7d6',
    'Open Sicilian': 'e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6',
    'Sicilian Dragon': 'e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 g7g6',
    'Caro-Kann Defense': 'e2e4 c7c6 d2d4 d7d5',
    'French Defense': 'e2e4 e7e6 d2d4 d7d5',
    'Scandinavian Defense': 'e2e4 d7d5 e4d5 d8d5',
    'Queen’s Gambit Declined': 'd2d4 d7d5 c2c4 e7e6',
    'Slav Defense': 'd2d4 d7d5 c2c4 c7c6',
    'London System': 'd2d4 d7d5 c1f4 g8f6',
    'King’s Indian Defense': 'd2d4 g8f6 c2c4 g7g6 b1c3 f8g7 e2e4 d7d6',
    'English Opening': 'c2c4 e7e5 b1c3 g8f6',
    'Vienna Game': 'e2e4 e7e5 b1c3 g8f6',
}

# Hand-built legal training setups, with no castling or en passant rights.
ENDINGS = {
    'Pawn race': ('8/5k2/1p6/4p3/4P3/6P1/2K5/8',
                  'Compare the promotion races before committing your king.'),
    'Opposition': ('8/4k3/8/4K3/4P3/8/8/8',
                   'Use your king to clear a path for the pawn.'),
    'Rook activity': ('8/4kpp1/8/1r6/8/6P1/4KP2/3R4',
                      'Activate your rook and cut off the enemy king.'),
    'Outside passer': ('8/5k2/5pp1/8/P7/5P2/5KP1/8',
                       'Use the distant passed pawn to draw the enemy king away.'),
    'Knight ending': ('8/5k2/2n3p1/3p4/3P4/2N3P1/5K2/8',
                      'Look for forks while protecting your pawns.'),
    'Bishop ending': ('8/4k3/1p3p2/3b4/8/2B2P2/1P2K3/8',
                      'Activate the king and attack pawns on your bishop’s color.'),
    'Rook versus passer': ('8/8/8/8/2k5/2p5/6K1/7R',
                            'Stop the pawn while keeping your rook safe.'),
    'Rook checkmate': ('8/8/3k4/8/8/5K2/8/R7',
                       'Use the rook to shrink the king’s space and bring your king closer.'),
    'Queen checkmate': ('8/4k3/8/8/8/2K5/8/6Q1',
                        'Drive the king to the edge without causing stalemate.'),
}


class PositionEngine(Engine):
    """Share a single UCI process, but change the root for this game only."""
    def __init__(self, engine, fen, *, black_example=False):
        if not re.fullmatch(r'[prnbqkPRNBQK1-8/]+ w [KQkq-]+ (?:-|[a-h]6) [0-9]+ [0-9]+',fen):
            raise ValueError('Invalid training position')
        self.ask = engine.ask
        self.version = engine.version
        self.fen = fen.replace(' w ',' b ') if black_example else fen

    def position(self, moves):
        return 'position fen '+self.fen+' moves '+' '.join(moves)

    def close(self):
        pass


def restore(engine, setup):
    game=Game(PositionEngine(engine,setup['fen']))
    game.practice=setup
    game.note=setup['goal']
    return game


def advance(game, pairs, max_loss=65):
    for _ in range(pairs*2):
        if game.result():
            return False
        rows=ranked(game.engine,game.moves,min(4,len(game.pos['legal'])),2800)
        choices=[pv[0] for score,pv in rows if rows[0][0]-score<=max_loss]
        game.play(random.choice(choices))
    return not game.result()


def generate(engine, phase, previous=None, topic=None):
    if phase not in PHASES:
        raise ValueError('Unknown phase')
    options=list(ENDINGS if phase=='Endgame' else OPENINGS)
    random.shuffle(options)
    if topic:
        if topic not in options:
            raise ValueError('Choose a topic for this phase.')
        options=[topic]*12
    elif previous and previous['title'] in options:
        options.remove(previous['title'])
    for attempt,title in enumerate(options):
        layout=None
        labels=[]
        if phase=='Endgame':
            layout,goal=ENDINGS[title]
            if (attempt%2 if topic else random.choice([True,False])):
                layout='/'.join(rank[::-1] for rank in layout.split('/'))
            seed=Game(PositionEngine(engine,layout+' w - - 0 1'))
            if not advance(seed,0 if topic and attempt<2 else random.randrange(3),35):
                continue
        else:
            seed=Game(engine)
            for move in OPENINGS[title].split():
                seed.play(move)
            if phase=='Opening':
                if not advance(seed,0 if topic and attempt==0 else random.randrange(2)):
                    continue
                goal='Complete development, secure your king and contest the center.'
            else:
                if not advance(seed,random.randint(11,16)-len(seed.moves)//2):
                    continue
                goal='Identify the opponent’s threat and improve your least active piece.'
                if sum(p.lower() in 'qrbn' for p in seed.pos['board'].values())<7:
                    continue
            labels=seed.labels.copy()
        if seed.result() or seed.pos['check'] or len(seed.pos['legal'])<2:
            continue
        fen=seed.pos['fen']
        if previous and fen.split()[0]==previous['fen'].split()[0]:
            continue
        score=ranked(seed.engine,seed.moves,1,12500)[0][0]
        if phase!='Endgame' and abs(score)>155:
            continue
        if phase=='Endgame' and (score < -200 or score>=99998):
            continue
        return restore(engine,dict(phase=phase,title=title,goal=goal,fen=fen,labels=labels,seed_moves=seed.moves.copy(),layout=layout))
    raise ValueError('No suitable position. Try generating again.')
