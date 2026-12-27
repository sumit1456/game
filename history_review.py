"""Local PGN snapshots and move-by-move evidence for multi-game review."""
from collections import Counter, defaultdict
from types import SimpleNamespace

from coach import opening, threats
from game_pgn import export_pgn
from patterns import material
from strategy import game_phase
import roadmap
from tempo import notation

PHASES=('Opening','Middlegame','Endgame')
TIPS={
    'Allowed mate':'Before moving, check every opponent check and count your king’s escape squares.',
    'Missed mate':'Look for forcing checks before capturing material. Calculate every legal reply.',
    'Material loss':'After choosing a move, look for the strongest capture and count recaptures.',
    'Fork':'Look for a square from which one piece attacks two valuable targets.',
    'Pin':'Trace bishop, rook and queen lines to the king before counting defenders.',
    'Promotion':'Count the moves to promotion and check for a blockade or a forcing check.',
    'Material gain':'Count the pieces left after the recapture, including any intermediate checks.',
    'Missed tactic':'Compare checks, captures and double attacks before choosing a quiet move.',
    'In check':'Compare all three defenses to check. Capture, block or move the king.',
    'King move':'Check enemy attacks on the destination and the remaining escape squares.',
    'Pawn move':'Check what your pawn stops defending and whether it opens a line toward your king.',
    'Capture':'Count recaptures and check for an intermediate check before taking.',
    'Piece move':'Check which pieces your move leaves undefended and what your opponent can attack.',
}


def snapshot(game,level,owners):
    side,level=game.finished_as or (game.side,level)
    mine=[i for i in range(len(game.moves))
          if (owners[i] if i<len(owners) else i%2==(side=='b'))]
    if not game.moves:
        return None
    colors={i%2 for i in mine} or {int(side=='b')}
    return dict(pgn=export_pgn(game,level),mine=mine,date=game.started,
                color='Both' if len(colors)>1 else 'Black' if 1 in colors else 'White',
                opening=opening(game)['title'],result=game.result() or 'Unfinished',
                level=level,plies=len(game.moves))


def motifs(before,after,move):
    """Geometric patterns only. A fork or pin need not win material."""
    b=after['board']
    dst=move[2:4]
    hits,pins=threats(b,dst)
    result=set()
    if not after['legal'] and after['check']:
        result.add('Mate')
    if len(move)==5:
        result.add('Promotion')
    if sum(b[t].lower() in 'kqrbn' for t in hits)>=2:
        result.add('Fork')
    if pins and any(pin not in threats(before['board'],move[:2])[1] for pin in pins):
        result.add('Pin')
    return result


def move_evidence(a,row):
    g=a.g
    i=row['i']
    pos,after=g.history[i:i+2]
    move=g.moves[i]
    phase=game_phase(SimpleNamespace(pos=pos,moves=g.moves[:i]))
    actual=motifs(pos,after,move)
    error=row['grade'] not in ('Best','Good')
    missed=set()
    allowed=set()
    response=""
    if error:
        _,pv=a.evaluate(i)
        better=g.engine.inspect(g.moves[:i]+pv[:1])
        missed=motifs(pos,better,pv[0])-actual
        if row['grade']=='Missed mate':
            missed.add('Mate')
        _,reply=a.evaluate(i+1)
        if reply:
            counter=g.engine.inspect(g.moves[:i+1]+reply[:1])
            allowed=motifs(after,counter,reply[0])
            response=notation(after,reply[0])
            if counter['check']:
                response+='+' if counter['legal'] else '#'
        if row['grade']=='Allows mate':
            allowed.add('Mate')
    # Compare material after the engine's recapture, not the initial grab.
    sign=1 if i%2==0 else -1
    def gain(start,line,turn):
        if not line:
            return 0
        end=g.engine.inspect(g.moves[:start]+line[:2])
        return turn*(material(end['board'])-material(g.history[start]['board']))
    if 'x' in row['played'] and gain(i,[move]+a.evaluate(i+1)[1],sign)>=3:
        actual.add('Material gain')
    if error:
        if 'x' in row['best'] and gain(i,pv,sign)>=3 and 'Material gain' not in actual:
            missed.add('Material gain')
        if reply and after['board'][reply[0][2:4]]!='.':
            cost=sign*(material(pos['board'])-material(after['board']))
            if cost+gain(i+1,reply,-sign)>=3:
                allowed.add('Material gain')
    piece=pos['board'][move[:2]].lower()
    context=('In check' if pos['check'] else 'Capture' if 'x' in row['played'] else
             'Pawn move' if piece=='p' else 'King move' if piece=='k' else 'Piece move')
    cause=('Allowed mate' if 'Mate' in allowed else 'Missed mate' if 'Mate' in missed else
           'Material loss' if 'Material gain' in allowed else
           'Missed tactic' if missed else context)
    return dict(**row,reply=response,phase=phase,error=error,playedMotifs=sorted(actual),
                missed=sorted(missed),allowed=sorted(allowed),context=context,theme=cause)


def metrics(moves):
    n=len(moves)
    return dict(moves=n,accuracy=round(sum(m['accuracy'] for m in moves)/n,1) if n else None,
                errors=sum(m['error'] for m in moves),
                blunders=sum(m['grade']=='Blunder' for m in moves),
                mistakes=sum(m['grade']=='Mistake' for m in moves),
                inaccuracies=sum(m['grade']=='Inaccuracy' for m in moves),
                mates=sum(m['grade'] in ('Missed mate','Allows mate') for m in moves),
                used=sum(bool(m['playedMotifs']) for m in moves),
                missed=sum(bool(m['missed']) for m in moves))


def report(entries,moves):
    groups=defaultdict(list)
    for m in moves:
        if m['error']:
            groups[m['theme']].append(m)
        for motif in m['missed']:
            if motif!='Mate':
                groups['Missed '+motif.lower()].append(m)
        for motif in m['allowed']:
            if motif not in ('Mate','Material gain'):
                groups['Allowed '+motif.lower()].append(m)
    patterns=[]
    for theme,events in groups.items():
        games=len({m['game'] for m in events})
        if games<2:
            continue
        tip=TIPS.get(theme) or TIPS.get(theme.split(' ',1)[1].capitalize(),TIPS['Missed tactic'])
        patterns.append(dict(theme=theme,games=games,count=len(events),tip=tip,
                             example=max(events,key=lambda m:m['loss'])))
    patterns.sort(key=lambda x:(-x['games'],-x['count'],-x['example']['loss']))
    phases={phase:metrics([m for m in moves if m['phase']==phase]) for phase in PHASES}
    by_game=defaultdict(list)
    for move in moves:
        by_game[move['game']].append(move)
    games=[]
    for j in range(len(entries)):
        own=by_game[j]
        split={phase:metrics([m for m in own if m['phase']==phase]) for phase in PHASES}
        games.append(dict(**metrics(own),phases=split))
    tactics={k:dict(Counter(tag for m in moves for tag in m[k]))
             for k in ('playedMotifs','missed','allowed')}
    return dict(phases=phases,games=games,overall=metrics(moves),patterns=patterns,
                tactics=tactics,events=sorted([m for m in moves if m['error'] or m['playedMotifs']],
                                            key=lambda m:(not m['error'],-m['loss'])))


class Series:
    """Advance one short Stockfish batch at a time so the UI can cancel."""
    def __init__(self,entries,deep,training=False):
        self.training=training
        self.entries=entries
        self.deep=deep
        self.game=0
        self.offset=0
        self.moves=[]
        self.lines={}
        self.done=0
        self.total=sum(e['plies'] for e in entries)

    def advance(self,session):
        j=self.game
        entry=self.entries[j]
        if self.training and not self.offset and roadmap.cache_game(self,session,j):
            self.offset=entry['plies']
            self.done+=self.offset
        else:
            a=session.saved_analysis(entry,self.deep)
            batch=a.batch(self.offset)
            for row in batch['rows']:
                if row['i'] in entry['mine']:
                    self.moves.append(dict(game=j,**move_evidence(a,row)))
                    if self.moves[-1]['error']:
                        i=row['i']
                        self.lines[j,i]=(a.g.history[i]['fen'],a.evaluate(i)[1][:15])
            self.offset+=len(batch['rows'])
            self.done+=len(batch['rows'])
            if self.training and self.offset==entry['plies']:
                roadmap.cache_game(self,session,j,save=True)
        if self.offset==entry['plies']:
            self.game+=1
            self.offset=0
        result=dict(done=self.done,total=self.total,game=j+1,count=len(self.entries))
        if self.game==len(self.entries):
            result['report']=report(self.entries,self.moves)
            result['report']['roadmap']=roadmap.build(self.entries,self.moves)
            result['report']['engine']=session.engine.version
        return result
