"""Opening chapters use verified local move prefixes, never client-supplied moves."""
from collections import defaultdict
from coach import PATTERNS, ranked, variation
from analyzer import load_game

# Each line ends on White's move. Black practices here, White one ply earlier.
LINES = {
    'King’s Indian Defense': [
        ('Classical', 'Nf3 O-O Be2 e5 d5',
         'White gains space by closing the centre. Prepare c5 on the queenside and watch the e4 pawn.',
         'The centre is closed. Find a route for the f6 knight before preparing …f5.'),
        ('Sämisch', 'f3 O-O Be3',
         'The f3 pawn supports e4 but takes the natural square of your knight. Decide how to develop it before pushing more pawns.',
         'Challenge the pawn centre with …e5 or …c5 while White still needs time to develop.'),
        ('Four Pawns Attack', 'f4 O-O Nf3',
         'Your pawn centre needs support. Develop before opening lines to your own king.',
         'White has committed four pawns. Attack the base of the centre and look for a timely …c5.')],
    'Ruy López': [
        ('Exchange', 'a6 Bxc6 dxc6 O-O',
         'After the exchange, check whether …Qd4 would recover a pawn after Nxe5.',
         'Use the bishop pair and defend e5 before chasing the knight.'),
        ('Berlin', 'Nf6 O-O Nxe4 d4',
         'Look for a way to open the e-file while the black king is still in the centre.',
         'The centre is opening. Calculate what happens to the knight on e4 if White plays Re1.'),
        ('Closed centre', 'a6 Ba4 Nf6 O-O Be7 Re1',
         'Keep the bishop and secure e4 before preparing c3 and d4.',
         'Check how …b5 affects the bishop and whether e5 is defended.')],
    'Caro-Kann': [
        ('Advance', 'd4 d5 e5 Bf5 Nf3',
         'Support d4 and develop before pushing more kingside pawns.',
         'Your light bishop is outside the pawn chain. Challenge d4 with …c5 when ready.'),
        ('Exchange', 'd4 d5 exd5 cxd5 Bd3',
         'Develop with an eye on h7. Check the open c-file before committing the queen.',
         'Develop the queenside knight and decide where the light bishop belongs before …e6.'),
        ('Classical', 'd4 d5 Nc3 dxe4 Nxe4 Bf5 Ng3',
         'Gain time against the bishop while keeping d4 protected.',
         'Save the bishop without blocking development. Anticipate a possible h4 advance.')],
    'King’s Gambit Accepted': [
        ('Classical', 'Nf3 g5 h4', 'Challenge the pawns protecting f4 and watch the knight on f3.',
         'Compare driving the knight away with keeping the pawn chain intact. Check your king first.'),
        ('Modern', 'Nf3 d5 exd5', 'Decide how to meet the central counterattack while developing.',
         'Use the open centre to develop with tempo. Avoid defending f4 at all costs.'),
        ('Bishop’s Gambit', 'Bc4 Qh4+ Kf1', 'Calculate the queen check before choosing a king square.',
         'White lost castling rights. Bring another piece into play instead of chasing checks.')]
}
BOOK = {name:(prefix,theory,warning) for prefix,name,theory,warning in PATTERNS}


def course(name):
    _,theory,warning=BOOK[name]
    lines=LINES.get(name)
    return dict(key='book:'+name,title=name,opening=name,theory=theory,exercise=warning,
                goal='Play three accurate moves from each position. Switch sides to learn the counterplay.',
                variations=[x[0] for x in lines] if lines else ['Main continuation','Alternative continuation'],
                examples=[],games=0,count=0,side='White')


def recommendations(entries,moves):
    groups=defaultdict(list)
    for m in moves:
        if m['game']>=10 or not m['error'] or m['phase']!='Opening':
            continue
        name=entries[m['game']]['opening']
        if name in BOOK:
            groups[name,m['i']%2].append(m)
    result=[]
    for (name,parity),events in groups.items():
        recent=[m for m in events if m['game']<5]
        if not recent or (len({m['game'] for m in events})<2 and not any(
                m['loss']>=20 or 'mate' in m['grade'] for m in recent)):
            continue
        lesson=course(name)
        events.sort(key=lambda m:-m['loss'])
        lesson.update(count=len(events),games=len({m['game'] for m in events}),
                      side='Black' if parity else 'White')
        for m in events:
            sign=-1 if m['i']%2 else 1
            lesson['examples'].append(dict(game=m['game'],i=m['i'],phase=m['phase'],played=m['played'],
                                           best=m['best'],reply=m['reply'],scores=[sign*m['before'],sign*m['after']]))
        result.append(lesson)
    return sorted(result,key=lambda c:(-c['games'],-c['count']))


def start(engine,name,index,side,deep):
    if (not isinstance(name,str) or name not in BOOK or side not in ('White','Black')
            or type(index)!=int or not 0<=index<len(course(name)['variations'])):
        raise ValueError('Choose a listed opening, variation and side.')
    prefix,theory,warning=BOOK[name]
    black=side=='Black'
    if name in LINES:
        _,suffix,white_tip,black_tip=LINES[name][index]
        moves=(prefix+' '+suffix).split()
        g,_=load_game(engine,' '.join(moves if black else moves[:-1]),None)
        focus=black_tip if black else white_tip
    else:
        g,_=load_game(engine,prefix,None)
        choices=ranked(engine,g.moves,2,48000)
        if len(choices)<=index:
            raise ValueError('Could not calculate two variations. Try again.')
        g.play(choices[index][1][0])
        if len(g.moves)%2!=black:
            g.play(ranked(engine,g.moves,1,48000)[0][1][0])
        focus=theory+' '+warning
    score,pv=ranked(engine,g.moves,1,120000 if deep else 30000)[0]
    return g,score*(-1 if black else 1),pv,dict(board=g.pos['board'],legal=g.pos['legal'],
        black=black,steps=variation(g,pv,12),focus=focus,openingMoves=g.labels)
