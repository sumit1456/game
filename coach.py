"""Opening patterns and position-specific Stockfish lessons for Tempo."""
import random
from tempo import names, notation, files, explain

# Name, recurring plan, and a pattern to watch. Prefixes are in SAN.
BOOK = """
e4|King’s Pawn|Develop toward the center and prepare to castle.|Watch f2 and f7. Only the king guards each pawn at the start.
d4|Queen’s Pawn|Use c4 to challenge a pawn on d5 or Nf3 to protect d4.|Playing Nc3 first can block the c-pawn break.
c4|English|Use the c-pawn to control d5 and develop the bishop on g2.|If Black plays e5, watch for a central break with d5.
Nf3|Réti setup|Keep the d- and c-pawns flexible until Black commits.|After …d5, c4 can undermine Black’s center.
e4 e5 f4|King’s Gambit|The f-pawn tempts Black’s e5 pawn away from d4. Nf3 develops, guards h4 and supports d4. Pawns on e4 and d4 then control c5, d5, e5 and f5.|The f-pawn also shielded your king. If Black declines with …d5, meet the central counterattack before chasing a kingside attack.
e4 e5 f4 exf4|King’s Gambit Accepted|After …exf4, Black’s e-pawn no longer controls d4. Nf3 covers h4, d4 opens the c1 bishop and Bc4 eyes f7. Develop before trying to recover the pawn.|3.Bc4 allows …Qh4+ because f2 is empty. With 3.Nf3 the knight covers h4. If …g5 protects f4, compare h4 and central development.
e4 e5 f4 exf4 Nf3 g5|King’s Gambit · Classical|Black spent time protecting f4. The typical 4.h4 attacks the pawn chain. After …g4 the knight is attacked, so calculate Ne5 before pushing again.|An early sacrifice on f7 only works if your next checks are forcing. Against accurate defense, finish development and secure your king.
e4 e5 f4 d5|Falkbeer Countergambit|Black challenges e4 before you can build the d4 center. Compare exd5 with the engine line. Keep an eye on the e-file.|After exd5 e4, the advanced pawn controls f3. Avoid placing a knight there without checking …exf3.
e4 e5|Open Game|Develop a knight with tempo against e5. Prepare d4 once you can recapture.|If a bishop and queen point at f7, count defenders before sacrificing.
e4 e5 Nf3 Nc6 Bc4|Italian Game|The bishop points at f7. Use c3 to support d4 or d3 to hold e4.|After …Nf6, Ng5 adds a second attacker to f7. Check …d5 before taking.
e4 e5 Nf3 Nc6 Bc4 Nf6|Two Knights Defense|Black attacks e4. Compare a quiet d3 with the sharper Ng5.|After Ng5 d5 exd5, …Nxd5 can allow the Fried Liver sacrifice Nxf7, forking queen and rook.
e4 e5 Nf3 Nc6 Bb5|Ruy López|Your bishop pressures the knight defending e5. Castle before opening the center.|After …a6 Bxc6 dxc6 Nxe5, …Qd4 hits both e5 and e4.
e4 e5 Nf3 Nc6 d4|Scotch Game|Open the center while Black’s king is still on e8.|After …exd4 Nxd4, watch …Bc5 adding pressure to d4.
e4 e5 Nf3 Nf6|Petrov Defense|Black mirrors your attack on e5. Track both central pawns.|After Nxe5 Nxe4, Qe2 sets up a discovered attack on the e-file.
e4 e5 Nc3|Vienna Game|The c3 knight defends e4 and leaves the f-pawn free.|Before f4, check if Black can strike back with …d5.
e4 e5 Bc4|Bishop’s Opening|Develop Nf3 and watch the f7 diagonal.|An early queen raid on h5 can lose time to …g6 and …Nf6.
e4 e5 Qh5|Wayward Queen|Your queen attacks e5. Develop the bishop before trying to mate.|After …Nc6 Bc4, careless …Nf6 allows Qxf7 mate. …g6 instead attacks your queen.
e4 c5|Sicilian Defense|Black controls d4 from the flank. Nf3 supports a d4 break and a knight recapture.|After the c-pawn trades on d4, watch the open c-file before castling long.
e4 c5 Nf3 d6 d4 cxd4 Nxd4|Open Sicilian|Develop Nc3 to support e4. Consider Be3 and Qd2 if you plan to castle long.|Watch …Nxe4 if your c3 knight is pinned or overloaded.
e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 g6|Sicilian Dragon|Be3 and Qd2 can prepare long castling and Bh6 to trade the g7 bishop.|The g7 bishop looks toward c3. Count defenders before pushing the h-pawn.
e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6|Sicilian Najdorf|Black prepares …b5. Develop your dark bishop before choosing a wing.|If you castle long, …b5 and …b4 can drive away the defender of e4.
e4 c5 c3|Alapin Sicilian|Use the c-pawn to support d4 and build a pawn center.|Against …Nf6, account for the attack on e4 before playing d4.
e4 e6|French Defense|After d4 and …d5, e5 gains space. Support the base of your chain on d4.|Black often piles up on d4 with …c5, …Nc6 and …Qb6. Check b2 too.
e4 c6|Caro-Kann|Black prepares …d5. Occupy the center with d4.|When the light bishop leaves c8, check whether Qb3 pressures b7.
e4 d5|Scandinavian Defense|After exd5 Qxd5, Nc3 develops with tempo.|Avoid chasing the queen so far that you forget to castle.
e4 d6|Pirc setup|Build a center with d4 and Nc3.|If Black plays …g6, look along the long diagonal before moving the c3 knight.
e4 g6|Modern Defense|Claim space with d4 while Black develops on the flank.|Watch for …c5 or …e5 undermining your pawn center.
d4 d5|Closed Game|Pressure d5 with c4 and develop Nf3.|If Black takes c4, look for a bishop recapture after e3.
d4 d5 c4|Queen’s Gambit|Use the c-pawn to draw Black’s d-pawn away from the center.|In the accepted line, …b5 to hold c4 can be challenged with a4.
d4 d5 c4 e6|Queen’s Gambit Declined|Develop Nc3 and consider Bg5 to pressure the knight on f6.|Watch …Qa5 pinning the knight on c3 while your king is on e1.
d4 d5 c4 c6|Slav Defense|Black supports d5 with c6. Develop both knights.|After …dxc4, …b5 may hold the extra pawn. Check a4.
d4 d5 Bf4|London System|Build with e3, Nf3 and c3. Look for a knight outpost on e5.|The bishop left c1, so …Qb6 may attack an undefended b2.
d4 Nf6|Indian Defense|Choose c4 to claim space or Nf3 to support d4.|Find Black’s pawn break before expanding further.
d4 Nf6 c4 g6 Nc3 Bg7 e4 d6|King’s Indian Defense|If the center closes after …e5 and d5, look for space with c5.|Watch Black’s …f5 break toward your king.
d4 Nf6 c4 e6 Nc3 Bb4|Nimzo-Indian|Black pins the c3 knight. Decide how to recapture on c3.|A pinned knight cannot defend e4 while moving exposes your king.
"""
PATTERNS = sorted((row.split('|') for row in BOOK.strip().splitlines()),
                  key=lambda row: len(row[0].split()), reverse=True)


def ranked(engine, moves, count=4, nodes=48000):
    """Use a complete depth so all alternatives share a search horizon."""
    lines = engine.ask(f'setoption name Skill Level value 20\nsetoption name MultiPV value {count}\n'
                       + engine.position(moves) + f'\ngo nodes {nodes}', 'bestmove')
    engine.ask('setoption name MultiPV value 1\nisready', 'readyok')
    depths = {}
    for line in lines:
        if ' pv ' not in line or ' multipv ' not in line or 'bound' in line:
            continue
        fields = line.split()
        i = fields.index('score')
        score = int(fields[i+2])
        if fields[i+1] == 'mate':
            score = (100000 - abs(score)) * (1 if score > 0 else -1)
        depth = int(fields[fields.index('depth')+1])
        rank = int(fields[fields.index('multipv')+1])
        depths.setdefault(depth, {})[rank] = (score, fields[fields.index('pv')+1:])
    for depth in sorted(depths, reverse=True):
        rows = depths[depth]
        if len(rows) == count and len({pv[0] for _, pv in rows.values()}) == count:
            return sorted(rows.values(), key=lambda x: -x[0])
    return [(0, [lines[-1].split()[1]])]


def opponent(game, level, style='normal'):
    rating = int(level)
    n = min(len(game.pos['legal']), max(2, 8-rating//400))
    rows = ranked(game.engine, game.moves, n, 16000 + int(145000*(rating/3190)**2))
    top = rows[0][0]
    # Keep forced wins and the only defense. Higher levels tolerate less loss.
    margin = max(3, round(100*((3190-rating)/2890)**2))
    pool = [(score, pv) for score, pv in rows if top-score <= margin
            and (top < 90000 or score == top)]
    weights = [1/(1+(top-score)/max(1,margin/2)) for score,pv in pool]
    if style!='normal' and len(pool)>1:
        from study import style_weights
        weights=style_weights(game,style,pool,weights)
    return random.choices(pool, weights)[0][1][0]


def opening(g):
    setup=getattr(g,'practice',{})
    if setup.get('phase')=='Endgame':
        return dict(title=setup['title'],plan=setup['goal'],trap='Check for stalemate before trading or promoting.')
    labels = ' '.join(getattr(g,'practice',{}).get('labels',[])+g.labels).replace('+','').replace('#','')+' '
    for seq, title, plan, trap in PATTERNS:
        if labels.startswith(seq+' '):
            return dict(title=title, plan=plan, trap=trap)
    return dict(title='Opening principles', plan='Fight for d4, e4, d5 and e5. Develop your knights and bishops so your king can castle.',
                trap='Before taking a pawn, check whether the opponent gains a check or a fork.')


def wings(g):
    b = g.pos['board']
    if 'q' not in b.values() and 'Q' not in b.values():
        return 'With queens off, check for passed pawns and active rooks before starting a pawn storm.'
    dark=g.side=='b'
    wk, bk = [next(s for s in b if b[s]==k) for k in ('kK' if dark else 'Kk')]
    def wing(s):
        return -1 if s[0] in 'abc' else 1 if s[0] in 'fgh' else 0
    if not wing(wk):
        return 'Your king is central. Get it safe before advancing flank pawns. An open center can let Black check you first.'
    if not wing(bk):
        return 'Black’s king is central. Look for a central pawn break that opens a file for a rook before attacking a wing.'
    if wing(wk)==wing(bk):
        return 'Both kings are on the same wing. A pawn push there may expose your own king. Improve your pieces or open the center first.'
    flank = 'gh' if wing(bk)==1 else 'ab'
    shield = 'abc' if wing(wk)==-1 else 'fgh'
    pushes = [notation(g.pos,m) for m in g.pos['legal'] if m[0] in flank and b[m[:2]]==('p' if dark else 'P') and m[0]==m[2]]
    lead = 'Opposite wings. '
    if g.pos['check']:
        return lead+'Answer the check before racing pawns.'
    if any(b[m[:2]]==('p' if dark else 'P') and m[0] in 'de' and m[0]!=m[2] for m in g.pos['legal']):
        lead+='Resolve central captures first. '
    if not pushes:
        return lead+'No direct pawn push on the '+flank[0]+'- or '+flank[1]+'-file. Look for a rook lift or a piece attack.'
    return lead+'If the center holds, test '+', '.join(pushes)+' to open a file near '+bk+'. Keep the '+shield[0]+'–'+shield[-1]+' pawns near '+wk+' and compare how many moves each attack needs.'


def threats(board, sq):
    """Geometric attacks and slider pins from the piece on sq."""
    p = board[sq]
    white = p.isupper()
    kind = p.lower()
    x,y = files.index(sq[0]),int(sq[1])
    straight = [(1,0),(-1,0),(0,1),(0,-1)]
    diagonal = [(i,j) for i in (-1,1) for j in (-1,1)]
    directions = {'p':[(1,1 if white else -1),(-1,1 if white else -1)],
                  'n':[(i,j) for i in (-2,-1,1,2) for j in (-2,-1,1,2) if abs(i*j)==2],
                  'r':straight,'b':diagonal,'k':straight+diagonal,'q':straight+diagonal}
    hits, pins = [], []
    for dx,dy in directions[kind]:
        first = None
        for step in range(1,9 if kind in 'brq' else 2):
            a,r = x+step*dx,y+step*dy
            if not (0<=a<8 and 1<=r<=8): break
            s = files[a]+str(r)
            v = board[s]
            if v=='.': continue
            if v.isupper()==white: break
            if first:
                if v.lower()=='k': pins.append((first,s))
                break
            hits.append(s)
            first=s
    return hits,pins


def describe(before, after, m):
    src,dst=m[:2],m[2:4]
    b=after['board']
    piece=names[b[dst].lower()]
    def target(s): return names[b[s].lower()]+' on '+s
    if not after['legal']:
        return 'Checkmate. The king has no legal escape.' if after['check'] else 'Stalemate. There is no legal move and the king is safe.'
    hits,pins=threats(b,dst)
    valuable=[s for s in hits if b[s].lower()!='p']
    if len(valuable)>=2:
        return f'Fork pattern. The {piece} on {dst} attacks the '+ ' and the '.join(map(target,valuable))+'. Check whether it can be captured.'
    if pins:
        a,k=pins[0]
        return f'Pin. The {piece} on {dst} pins the {target(a)} to the king on {k}.'
    if after['check']: return 'Check. The opponent must move the king, capture the attacker or block the check.'
    if valuable: return f'The {piece} on {dst} attacks the {target(valuable[0])}. Look for a counterattack before retreating.'
    if before['board'][dst]!='.': return 'Captures the '+names[before['board'][dst].lower()]+' on '+dst+'. Count the remaining attackers and defenders.'
    if hits: return f'The {piece} on {dst} puts pressure on the {target(hits[0])}.'
    if piece in ('bishop','knight') and src[1] in '18':
        return f'The {piece} moves to {dst}. Check which squares it now controls.'
    return explain(before,m).split('. ',1)[-1]


def variation(g, pv, limit=5):
    pos=g.pos
    steps=[]
    played=g.moves.copy()
    for m in pv[:limit]:
        if m not in pos['legal']: break
        played.append(m)
        after=g.engine.inspect(played)
        label=notation(pos,m)+(('+' if after['legal'] else '#') if after['check'] else '')
        steps.append(dict(move=m,label=label,board=after['board'],why=describe(pos,after,m)))
        pos=after
    return steps


def lesson(g, trial=None):
    if trial and trial not in g.pos['legal']: raise ValueError('Illegal preview')
    rows=ranked(g.engine,g.moves,min(3,len(g.pos['legal'])))
    top,pv=rows[0]
    best=notation(g.pos,pv[0])
    enemy='White' if g.side=='b' else 'Black'
    from strategy import game_phase
    phase=game_phase(g)
    strategy=wings(g).replace('Black',enemy) if phase!='Endgame' else ''
    if top==99999:
        best+='#'
        strategy=f'You have mate in one with {best}. A forcing finish comes before a pawn push.'
    elif top>90000:
        strategy='Stockfish sees a forced mate. Calculate checks before starting a new attack.'
    elif g.pos['check']:
        strategy='Your king is in check. Compare capturing the attacker, blocking the line and moving the king.'
    last=''
    if g.moves:
        m=g.moves[-1]
        hits,pins=threats(g.pos['board'],m[2:4])
        if hits or pins or g.pos['check']:
            last=enemy+' played '+g.labels[-1]+'. '+describe(g.history[-2],g.pos,m)

    verdict=''
    if trial and trial!=pv[0]:
        found=next(((s,line) for s,line in rows if line[0]==trial),None)
        if found:
            score,pv=found
        else:
            after=g.engine.inspect(g.moves+[trial])
            if after['legal']:
                score,line=ranked(g.engine,g.moves+[trial],1,24000)[0]
                score,pv=-score,[trial]+line
            else:
                score,pv=(99999 if after['check'] else 0),[trial]
        verdict=('Consider '+best+' instead. Look at the reply.' if top-score>85 else 'A playable alternative to '+best+'.')
    elif trial: verdict='This matches the engine’s first choice.'
    from strategy import strategy as guidance, opponent_plan
    steps=variation(g,pv,8)
    phase,focus=guidance(g,steps)
    from patterns import advice, signals
    alerts=signals(g,rows)
    training=advice(g,phase,rows)
    if any(a['kind']=='Mate threat' for a in alerts):
        training['cue']=enemy+' has a mating idea. Keep an escape square open and defend the mating target.'
    from playbook import goals
    info=opening(g) if phase=='Opening' else None
    checklist=goals(g,phase,rows,training,info) if info else []
    if phase=='Endgame' and not strategy:
        strategy=training['cue']
    return dict(playbook=checklist,training=training,signals=alerts,intent=opponent_plan(g,rows),phase=phase,focus=focus,opening=info,wings=strategy,last=last,steps=steps,verdict=verdict,
                choices=[dict(move=v[0],label=notation(g.pos,v[0])) for s,v in rows])
