"""Local study curriculum. Positions come only from the bundled pack and fixed setups."""
from collections import defaultdict
from copy import copy
import secrets

from analyzer import load_game
from coach import describe, ranked
from practice import ENDINGS, PositionEngine
from puzzles import PACK
from tempo import Game

# Each exercise has a starting position and a line to reconstruct. Opening lines
# illustrate plans, so a different legal move is never labelled a blunder.
LESSONS = {}


def add(key, group, title, theory, goal, takeaway, setup, line=''):
    LESSONS[key] = dict(key=key, group=group, title=title, theory=theory, goal=goal,
                        takeaway=takeaway, setup=setup, line=line)


CALC='Calculation'
add('candidates',CALC,'Build a candidate list',
    'Start with two checks and a capture. For each candidate, look for a reply that spoils your idea before choosing a move.',
    'Find a check that attacks a second target. Visualize the capture after the king moves.',
    'Qxe5+ opens the diagonal to h8. The king must deal with check before the rook can escape.', 'IWl3w')
add('forced',CALC,'Find the only legal reply',
    'A forcing move limits replies. A forced move is the only legal choice. After a check, test king moves, captures and blocks separately.',
    'Calculate mate in two as Black. Predict the only legal defense before moving.',
    'Qa1+ leaves just Nb1. That block cuts off the king and allows Bxb2#.', 'ldM8y')
add('defense',CALC,'Calculate the best defense',
    'Switch sides mentally after every move. A king move may save a more valuable piece by moving toward it. Check all legal escapes.',
    'Find the knight check that attacks the queen. Calculate through the capture.',
    'Nd3+ forks the king and queen. Black can take on b2 after Ke2. This is one defense among several legal replies.', 'QMaH6')
add('depth',CALC,'See five half-moves ahead',
    'A half-move is one turn by either player. Track the squares vacated by each piece. Stop calculating only after the last defensive resource.',
    'Find mate in three. Count how many pieces can block each check.',
    'The two blocks do not create an escape square. The rook captures each blocker with check until the back rank is clear.', 'xAYTg')
add('zwischenzug',CALC,'Calculate an intermediate check',
    'Before recapturing, check whether a stronger threat changes the order of moves. A forcing move can buy time to recover material later.',
    'Your queen is attacked. Calculate a knight check, the king reply and the capture of the enemy queen.',
    'After Nc7+ Kf7, Nxd5 gives up a knight for the queen if the c6 pawn takes. Immediate Qxd5 cxd5 would only trade queens.',
    '4k3/8/2p5/1N1q4/8/8/8/3Q2K1','b5c7 e8f7 c7d5')
SAC='Find sacrifices'
add('knight',SAC,'Offer a knight for the queen',
    'Count the material at the end of the sequence. A piece sacrificed with check can force a valuable defender onto a vulnerable square.',
    'Find the knight check near the white king. Calculate what happens if the queen takes.',
    'Nf2+ tempts Qxf2. The black queen can then take on f2, trading a knight for a queen.', 'OdfAm')
add('deflect',SAC,'Sacrifice the queen to deflect a rook',
    'A defender may be forced onto a square where it can be captured with tempo. Look for two heavy pieces on the same file.',
    'Force mate in two. Which piece should enter the back rank first?',
    'Qe8+ forces the a8 rook to capture. The rook on e1 then has a clear path to mate.',
    'r5k1/4Qppp/8/8/8/8/8/4R1K1','e7e8 a8e8 e1e8')
add('smother',SAC,'Calculate a smothered mate',
    'A double check forces the king to move. Look for a way to fill its final escape square with one of its own pieces.',
    'Calculate four White moves. Start with the knight and look for a double check on the second turn.',
    'Nh6+ uncovers the queen’s diagonal. After Kh8, Qg8+ forces the rook onto g8. The knight returns to f7 for mate.',
    '5r1k/6pp/8/3Q2N1/8/8/8/6K1','g5f7 h8g8 f7h6 g8h8 d5g8 f8g8 h6f7')
PAWN='Pawn play'
add('break',PAWN,'Sacrifice pawns for a breakthrough',
    'Three pawns against three can still create a passer. Pull a defender away from each neighboring file. Recalculate if the other pawn captures first.',
    'Push the middle pawn. After the c-pawn takes, offer a second pawn on the opposite wing.',
    'After b6 cxb6 a6 bxa6, c6 creates a passed pawn. If Black starts with axb6 instead, try c6.',
    '7k/ppp5/8/PPP5/8/8/8/7K','b5b6 c7b6 a5a6 b7a6 c5c6')
add('push',PAWN,'Push or keep the tension?',
    'An advance trades control of two squares for two new ones. Ask which enemy piece loses a natural square and which pawn becomes a target.',
    'Gain space against the French Defense. Predict Black’s c-pawn break, then support the base with a pawn.',
    'e5 takes f6 away from the knight. Black attacks d4 with c5, so c3 reinforces the base of the chain.',
    'e4 e6 d4 d5','e5 c5 c3')
add('chain',PAWN,'Attack the base of a pawn chain',
    'Attack the least mobile part of the chain. Bring a second attacker before exchanging, so recapturing costs the opponent time.',
    'As Black, pressure d4 with a knight. After White develops the kingside knight, attack d4 and b2 with the queen.',
    'Nc6 and Qb6 add pressure to d4. Count the defenders again if White develops the c1 bishop.',
    'e4 e6 d4 d5 e5 c5 c3','Nc6 Nf3 Qb6')
add('tension',PAWN,'Maintain central tension',
    'Capturing can free an opponent’s cramped pieces. Develop while keeping both a capture and a central advance available.',
    'In the Queen’s Gambit, develop the queenside knight. After Black develops a knight, pin it with the bishop.',
    'Nc3 increases pressure on d5. Bg5 pins the f6 knight to the queen while the c4 pawn keeps its options.',
    'd4 d5 c4 e6','Nc3 Nf6 Bg5')
for key,title,setup,line,goal,why in [
 ('italian','Italian Game','e4 e5 Nf3 Nc6','Bc4 Bc5 c3','Develop toward f7. Meet the symmetrical bishop move by preparing d4.','The c3 pawn supports d4. Check whether Black can hit e4 with Nf6 before you advance.'),
 ('ruy','Ruy López','e4 e5 Nf3 Nc6','Bb5 a6 Ba4 Nf6 O-O','Challenge the defender of e5, preserve the bishop after a6 and castle after Nf6.','Pressure on c6 can outlast the opening. Taking on c6 and e5 immediately can allow a queen attack on e4.'),
 ('caro','Caro-Kann','e4 c6 d4 d5 e5','Bf5 Nf3 e6','As Black, develop the light-squared bishop before closing the pawn chain. Meet Nf3 by supporting d5.','Bf5 puts the bishop outside the e6–d5 chain. Prepare a timely c5 break against d4.'),
 ('sicilian','Open Sicilian','e4 c5 Nf3 d6','d4 cxd4 Nxd4','Open the centre and recapture with a knight.','White gets active pieces. Black gets a half-open c-file and two central pawns against one.'),
 ('gambit','King’s Gambit Accepted','e4 e5 f4 exf4','Nf3 g5 h4','Prevent a queen check on h4. Challenge the pawn defending f4 after g5.','Nf3 controls h4. The h-pawn advance undermines g5 but can expose the king.'),
 ('indian','King’s Indian Defense','d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3','O-O Be2 e5','As Black, secure the king and challenge the centre after Be2.','After d5 the centre may close. Decide where to move the f6 knight before preparing f5.'),
 ('london','London System','d4 d5','Bf4 Nf6 e3','Develop the dark-squared bishop before supporting d4 with e3.','The bishop stays active outside the chain. Watch b2 if the black queen comes to b6.'),
 ('scotch','Scotch Game','e4 e5 Nf3 Nc6','d4 exd4 Nxd4','Open the centre before moving your king bishop. Recapture with the knight.','Nxd4 develops central pressure. Check attacks on d4 before spending another tempo.')]:
    add(key,'Openings',title,'Reconstruct one model line. Compare the purpose of each move with another legal choice. Other opening lines may also be sound.',goal,why,setup,line)
add('pin','Positional play','Pin a defender',
    'A relative pin makes moving expensive. An absolute pin makes a move illegal if it exposes the king.',
    'Pin the f6 knight to the queen. After Black develops the king bishop, support d4 with e3.',
    'Be7 breaks the pin. The knight can move again, so recount its attacks before pushing a pawn.',
    'd4 d5 c4 e6 Nc3 Nf6','Bg5 Be7 e3')
add('file','Positional play','Occupy a half-open file',
    'A rook works best when its own pawn is out of the way. First move the minor pieces blocking access to the file.',
    'As Black, develop the queenside knight. After White develops the bishop to e3, put the a8 rook on the c-file.',
    'The c-pawn has been exchanged. The rook now supports pressure on c3 and c2 as soon as the knight moves.',
    'e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 g6 Be2 Bg7 O-O O-O a4 Bd7 h3','Nc6 Be3 Rc8')
for key,title,puzzle,idea in [
 ('arabian','Rook and knight coordination','W1M9h','Find a rook capture defended by a knight. Check which flight square the knight also controls.'),
 ('king','Remove a king defender','AQFjh','Find the queen capture that checks the king and cannot be answered by a recapture.'),
 ('net','Seal the escape squares','Qqe0y','Check whether your queen can deliver mate next to the king with support.'),
 ('rank','Exploit the back rank','6w5zg','Find the rook check that leaves no time to create an escape square.')]:
    add(key,'Mating patterns',title,'Before checking, count the king’s legal destinations and the pieces that can block or capture.',idea,'Replay the final board and name the piece or pawn denying each escape square.',puzzle)
for key,title in [('opposition','Opposition'),('race','Pawn race'),('passer','Outside passer'),('rook','Rook activity'),('stop','Rook versus passer'),('bishop','Bishop ending'),('ending','Rook checkmate')]:
    fen,idea=ENDINGS[title]
    add(key,'Endgames',title,idea,'Predict a three-turn Stockfish line. Compare the king positions and pawn threats at the end.',
        'Try playing on from the final position. This is a sample engine line and other moves can have the same evaluation.',fen)

add('escape','Defense','Make an escape square',
    'Before committing a rook, imagine the opponent checking on the back rank. A small pawn move can let your king step out of the line.',
    'Create a flight square on h2. Meet the rook check by using that square.',
    'h3 vacates h2. The rook on e1 no longer gives mate. Always check whether an enemy bishop covers the new square.',
    '4r1k1/5ppp/8/8/8/8/R4PPP/6K1','h2h3 e8e1 g1h2')
add('block','Defense','Block a check with tempo',
    'An interposition can defend the king and attack another piece. Trace the checking line, then inspect attacks from each potential blocking square.',
    'Block with the bishop and attack the queen on c7. After the queen retreats to b8, move the king off the e-file.',
    'The d4 pawn protects Be5, which blocks the rook and attacks c7. Once the king leaves the file, the bishop can move again.',
    '4r1k1/2q2ppp/8/8/3P1B2/8/5PPP/4K3','f4e5 c7b8 e1f1')
add('skewer','Tactics','Skewer the king and queen',
    'When the more valuable piece stands in front of a second target, attack along their shared line. Check whether the rear piece is protected.',
    'Check along the fifth rank. After the king steps to e6, take the queen.',
    'Ra5+ drives the king off the rank, exposing h5. Check that the king cannot step next to the rook or protect the queen.',
    '8/8/8/4k2q/8/8/8/R5K1','a1a5 e5e6 a5h5')
add('outpost','Positional play','Build a knight outpost',
    'An outpost is a square protected by a pawn where enemy pawns cannot easily drive a piece away. A trade there can create a strong central pawn.',
    'Place a knight on e5. After the other knight captures, recapture with the d-pawn.',
    'The pawn on d4 supports e5. The black d- and f-pawns have advanced beyond the point where they could attack e5.',
    '6k1/6pp/2n5/3p1p2/3P4/5N2/5PPP/6K1','f3e5 c6e5 d4e5')

# Reconstruct the actual game. The engine comparison is separate from the played line.
def example(key,title,collection,index,start,length,tags,theory,goal,takeaway):
    from study import library
    game=library()[collection][index]
    add(key,'Material and compensation',title,theory,goal,takeaway,(collection,index,start,length))
    LESSONS[key].update(keywords=tags+' '+' '.join(game['players']),
                        credit=' vs '.join(game['players'])+' · '+game['date'].replace('.??','')+
                        ' · Move '+str(start//2+1)+' · '+game['source'])


example('open-b','Pawn sacrifice for an open file','Sindarov',9,50,7,
    'positional compensation activity initiative pawn push pawn break down material',
    'A pawn can be worth less than a file for a rook. Look for an enemy queen that will lose time after taking it.',
    'Offer the b-pawn. Reconstruct how White clears the queen from danger, brings a rook to the b-file and advances in the center.',
    'After b4 Qxb4, Qc2 saves the queen. Rb1 gains time against the queen on b6. White is still a pawn down after d6, but the passed pawn ties down Black’s pieces.')
example('runner','Push a passed pawn to free a square','Sindarov',9,56,7,
    'pawn push advanced pawn breakthrough clearance passed pawn sacrifice activity',
    'A passed pawn can improve a knight even if the pawn never promotes. Look for the square the pawn will leave behind.',
    'Advance the d-pawn. After the queen blocks its path from c6, reroute the knight via c3 and invade on the b-file.',
    'The push frees d5 for the knight. When the queen takes on d6, the rook reaches b7. Compare the activity of the white pieces before and after the push.')
example('rook-lift','Pawn sacrifice for rook activity','Sindarov',3,56,7,
    'positional compensation pawn push rook lift down material defense',
    'A blocked rook can be worth more on another file. Compare the cost of opening that file with the risk of an enemy passed pawn.',
    'Push the f-pawn, then shift the rook toward the pawn that captures it. Follow the game through White’s two kingside pawn moves.',
    'After f4 gxf4, Rf3 puts pressure on f4. White uses h3 and g3 to challenge the extra pawn. Check whether the activity is enough for equality.')
example('central-bishop','Bishop sacrifice for the initiative','Tal',3,28,7,
    'piece sacrifice positional compensation down material attack activity exposed king',
    'When the king is still in the center, count how many moves it needs to get safe. A check may buy time to bring in another attacker.',
    'Remove the e5 pawn with the bishop. Recapture with check, then route the knight through d4 toward the king.',
    'Tal opens a path for the queen to check on e5. Even after losing the g2 bishop, the knight reaches f5 and threatens g7. Compare king safety with the material count.')
example('invasion','Piece sacrifice for rook access','Sindarov',24,51,7,
    'bishop sacrifice compensation activity down material kingside attack exposed king open file',
    'An exposed king and an open file can be worth more than a bishop. Find the entry square for the first rook before offering material.',
    'As Black, destroy the pawn shield on g2. Check with the queen, invade the second rank and double rooks.',
    'Bxg2 draws the king out. After Qg5+ and Kh3, Rd2 attacks the queen on e2. Rbd8 supports the invasion while Black is still down material.')
example('rip-shield','Knight sacrifice to expose the king','Carlsen',17,43,5,
    'piece sacrifice compensation activity down material kingside attack pawn shield',
    'A pawn shield is useful only while the pawns stay in front of the king. Look for a check that opens the h-file.',
    'As Black, sacrifice a knight on g3. Bring the queen into the attack and find the bishop move that targets the rook on f1.',
    'After Nxg3+ hxg3 Qxg3 the white king has lost its shelter. Bh3 attacks f1. Play on to test whether White can defend the king and the rook.')


PUZZLES={r['puzzle']['id']:r for rows in PACK.values() for r in rows}


def catalog(items):
    evidence=defaultdict(set)
    for item in items:
        m=item['row']
        def flag(key):
            evidence[key].add(m['game'])
        if m.get('context')=='Pawn move':
            flag('push')
        if m.get('allowed') or m.get('reply','').endswith(('+','#')):
            flag('escape' if m.get('grade')=='Allows mate' else 'defense')
        if m.get('grade')=='Missed mate':
            flag('depth')
        elif 'x' in m.get('best','') or m.get('best','').endswith('+'):
            flag('candidates')
        if 'Pin' in m.get('missed',[]):
            flag('pin')
        if m.get('phase')=='Opening':
            for key,l in LESSONS.items():
                if l['group']=='Openings' and l['title'] in item.get('opening',''):
                    flag(key)
        if m.get('phase')=='Endgame':
            flag('Endgames')
    reasons={'push':'Pawn move errors','defense':'Checks or tactics allowed',
             'escape':'Mate allowed','depth':'Missed mates','candidates':'Missed checks or captures',
             'pin':'Missed pins','Endgames':'Endgame errors'}
    return dict(lessons=[{k:v for k,v in l.items() if k not in ('setup','line')} for l in LESSONS.values()],
                recommendations=[dict(key=k,games=len(v),reason=reasons.get(k,'Opening errors')) for k,v in sorted(evidence.items(),key=lambda x:-len(x[1]))
                                 if len(v)>=2][:4])


def prepare(engine,key):
    if not isinstance(key,str) or key not in LESSONS:
        raise ValueError('Choose a lesson from the curriculum.')
    lesson=LESSONS[key]
    setup,line=lesson['setup'],lesson['line']
    source=''
    if isinstance(setup,tuple):
        from study import library
        name,n,start,length=setup
        g=Game(engine)
        for move in library()[name][n]['moves'][:start+length]:g.play(move)
        return g,start,''
    if setup in PUZZLES:
        data=PUZZLES[setup]
        g,_=load_game(engine,data['game']['pgn'],None)
        source=setup
        moves=data['puzzle']['solution']
    elif '/' in setup:
        g=Game(PositionEngine(engine,setup+' w - - 0 1'))
        moves=line.split() if line else ranked(g.engine,[],1,45000)[0][1][:3]
    else:
        g,_=load_game(engine,setup,None)
        full,_=load_game(engine,setup+' '+line,None)
        moves=full.moves[len(g.moves):]
    start=len(g.moves)
    for move in moves:
        g.play(move)
    return g,start,source


def frame(g,i):
    p=g.history[i]
    return dict(board=p['board'],legal=p['legal'],check=p['check'],turn=p['fen'].split()[1],
                last=g.moves[i-1] if i else '',label=g.labels[i-1] if i else '',
                why=describe(g.history[i-1],p,g.moves[i-1]) if i else '')


class Practice:
    def __init__(self,engine,key):
        self.initialize(*prepare(engine,key))
        if 'credit' in LESSONS[key]:
            from calculation import comparison
            self.data.update(credit=LESSONS[key]['credit'],choices=comparison(engine,self.g.moves[:self.start]))
            self.balance()

    def balance(self):
        from patterns import material
        from study import evaluation
        sign=1 if self.start%2==0 else -1
        for frame in self.data['frames']:
            frame['balance']=sign*material(frame['board'])
        if not self.data['result']:
            lines=ranked(self.g.engine,self.g.moves,1,120000)
            if lines:
                self.data['finalEval']=evaluation(lines[0][0]*(-1 if (len(self.g.moves)-self.start)%2 else 1))

    @classmethod
    def from_line(cls,g,moves,source=''):
        practice=cls.__new__(cls)
        start=len(g.moves)
        for move in moves:g.play(move)
        practice.initialize(g,start,source)
        return practice

    def initialize(self,g,start,source):
        self.g,self.start=g,start
        self.token=secrets.token_hex(12)
        self.data=dict(token=self.token,source=source,setup=self.g.labels[:self.start],
                       frames=[frame(self.g,i) for i in range(self.start,len(self.g.moves)+1)],
                       result=self.g.result())

    def play(self,data):
        """Branch from a lesson or continue a private variation, optionally playing both colors."""
        if data.get('token')!=self.token:
            raise ValueError('Reopen this lesson to restore its board.')
        player=self.data['frames'][0]['turn']
        auto=data.get('auto',True)
        if type(auto)!=bool:raise ValueError('Invalid reply setting.')
        if 'offset' in data:
            offset=data['offset']
            if type(offset)!=int or not 0<=offset<len(self.data['frames']) or 'undo' in data:
                raise ValueError('Choose a lesson position.')
            source=self.g
            i=self.start+offset
            base=i
        else:
            if not getattr(self,'game_id',None) or data.get('game')!=self.game_id:
                raise ValueError('This practice turn has expired.')
            source=self.game
            i=len(source.moves)
            base=self.branch_start
            if data.get('undo'):
                if i<=base or 'move' in data:raise ValueError('No earlier position.')
                i-=1
        g=copy(source)
        g.moves,g.labels,g.history=source.moves[:i],source.labels[:i],source.history[:i+1]
        if g.result():
            raise ValueError('This game has ended.')
        if 'move' in data:
            move=data['move']
            if (auto and g.pos['fen'].split()[1]!=player) or move not in g.pos['legal']:
                raise ValueError('Choose a legal move for the side to move.')
            g.play(move)
        elif 'offset' not in data and not data.get('undo') and not data.get('resume'):
            raise ValueError('Choose a move.')
        self.branch_start=base
        played=frame(g,len(g.moves))
        replied=auto and not g.result() and played['turn']!=player
        if replied:
            g.play(ranked(g.engine,g.moves,1,30000)[0][1][0])
        self.game,self.game_id=g,secrets.token_hex(12)
        return dict(game=self.game_id,played=played,line=g.labels[base:],final=frame(g,len(g.moves)),
                    replied=replied,result=g.result())

    def branch(self,data):
        # Try moves only on a copy of the lesson. No writes to the user's active game.
        if data.get('token')!=self.token:
            raise ValueError('Reopen this lesson to restore its board.')
        offset=data.get('offset')
        moves=data.get('moves')
        if (type(offset)!=int or not 0<=offset<len(self.data['frames']) or
                not isinstance(moves,list) or not 1<=len(moves)<=300):
            raise ValueError('Choose a valid lesson position.')
        i=self.start+offset
        g=copy(self.g)
        g.moves,g.labels,g.history=g.moves[:i],g.labels[:i],g.history[:i+1]
        for move in moves:
            if not isinstance(move,str) or move not in g.pos['legal']:
                raise ValueError('Illegal move in practice line.')
            g.play(move)
        played=frame(g,len(g.moves))
        if not g.result():
            g.play(ranked(g.engine,g.moves,1,30000)[0][1][0])
        return dict(played=played,final=frame(g,len(g.moves)),result=g.result(),moves=g.moves[i:])
