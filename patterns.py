"""Training cues. Live alerts use legal continuations, book notes are examples only."""
from tempo import names, notation
from coach import variation, threats, ranked
from strategy import passed

# Opening prefix, White idea, Black counterplay, plain-language cue.
BOOK = """
e4 e5 f4 exf4|Develop Nf3 to cover h4. If …g5 and …g4 chase the knight, test Ne5 before giving up material.|An early …Qh4+ exploits the open diagonal to your king. …d5 can break your center even if Black returns the pawn.|Black can check along your exposed diagonal. Cover your king before expanding.
e4 e5 f4 d5|After exd5, look for pressure on the open central files.|…e4 can drive away a knight on f3. Check where it will retreat.|Black is counterattacking in the center. Secure a retreat for your knight.
e4 e5 f4|Offering the f-pawn can draw the e-pawn away and let you build a center with d4.|If you ignore development, …Qh4+ or …d5 can turn the attack around.|Black can open the center while your king is exposed. Develop with king safety in mind.
e4 e5 Nf3 Nc6 Bc4 Nf6|After Ng5 d5 exd5, the careless …Nxd5 allows Nxf7, forking queen and rook.|Black can sidestep that sacrifice with …Na5 attacking the bishop. Prepare to save it.|Black is challenging your center. Keep your attacking bishop safe and support the center.
e4 e5 Nf3 Nc6 Bc4|The bishop aims at f7. A knight or queen joining it can create a double attack.|If you take e5 too soon, …Nxe5 can gain time on your bishop. Count recaptures first.|Black can challenge your center while your bishop is exposed. Finish development.
e4 e5 Nf3 Nc6 Bb5|Removing the c6 knight can weaken e5, but first secure your own e-pawn.|After …a6 Bxc6 dxc6 Nxe5, …Qd4 hits the knight and e4.|Black can counterattack your center. Protect your central pawn before grabbing material.
e4 e5 Nf3 Nf6|If Black mirrors Nxe5 with …Nxe4, Qe2 can set up a discovered check.|…d6 first drives your knight away and avoids the trick.|Black is attacking your center instead of defending. Check both central pawns.
e4 e5 Nf3 d6|Develop quickly. A pinned knight may be able to move with a mating threat.|An early …Bg4 ties your knight to the queen. Check forcing moves before breaking the pin.|Black is defending a central pawn. Use your development lead before the center closes.
e4 e5 Qh5|After …Nc6 Bc4, …Nf6 can allow Qxf7 mate.|…g6 attacks your queen and covers the diagonal. Do not waste more time chasing mate.|Black can chase your queen. Develop your minor pieces instead of relying on a quick mate.
e4 e5|A bishop on c4 can combine with the queen against f7 if Black neglects it.|Watch the same pattern against f2. A knight on d4 can fork c2 and attack a queen on f3.|Black contests the center. Guard your weak king-side pawn while developing.
e4 c5|After the c-pawn trades on d4, a knight on b5 can threaten a fork on c7 if that square is weak.|…Qa5 can pin a knight on c3 to the king. Check that it really defends e4.|Black wants counterplay on the queenside. Secure the center and watch the half-open file.
e4 c6|If Black develops the light bishop early, a queen on b3 can hit b7 and d5.|…c5 can undermine d4. A second attack on the base of your pawn chain can win a pawn.|Black is preparing central pressure. Reinforce the base of your pawn chain.
e4 e6|Against a careless …f6, look for a check on h5 when the diagonal is clear.|…c5, …Nc6 and …Qb6 can overload d4 while also hitting b2.|Black can undermine your pawn chain. Guard the center and your queenside together.
e4 d5|After exd5 Qxd5, Nc3 develops while attacking the queen.|A queen on a5 may pin your knight to the king. Check before relying on it.|Black is opening the center. Develop with tempo and get your king safe.
e4 d6|If Black castles short, a bishop exchange on h6 can weaken the dark squares.|The bishop on g7 can target c3 if the long diagonal opens.|Black may pressure the long diagonal. Reinforce your center before attacking.
d4 d5 c4|After …dxc4 e3 b5 a4 c6 axb5 cxb5, Qf3 can attack the rook on a8.|If you rush to regain the pawn, …e5 can challenge your center with tempo.|Black can hold the extra pawn or strike centrally. Develop before chasing material.
d4 d5 Bf4|A bishop on d3 and a knight on e5 can combine against h7.|…Qb6 may attack b2 now that your bishop has left c1.|Black can target your exposed queenside. Check your back rank before pushing.
d4 Nf6|Build a broad center, then look for a pawn break against a pinned defender.|Watch for …Bb4 pinning your knight and …c5 or …e5 challenging the center.|Black may attack your center from the side. Support it before expanding.
d4 d5|The c4 break can deflect the defender of e4 and open the bishop’s diagonal.|…Qa5+ may pick up an exposed piece on the same diagonal.|Black is holding the center. Increase pressure with pieces before committing pawns.
"""
GUIDES=sorted((r.split('|') for r in BOOK.strip().splitlines()),key=lambda x:-len(x[0]))
VALUE=dict(p=1,n=3,b=3,r=5,q=9,k=0)
def material(b):
    return sum((1 if p.isupper() else -1)*VALUE[p.lower()] for p in b.values() if p!='.')


def advice(g,phase,rows):
    b=g.pos['board']
    seq=' '.join(getattr(g,'practice',{}).get('labels',[])+g.labels).replace('+','').replace('#','')+' '
    book=next((r for r in GUIDES if seq.startswith(r[0]+' ')),None)
    dark=g.side=='b'
    mine=str.lower if dark else str.upper
    enemy=str.upper if dark else str.lower
    if phase!='Opening':
        book=None
    wk,bk=[next(s for s,v in b.items() if v==king) for king in ('kK' if dark else 'Kk')]
    def wing(s):
        return 'kingside' if s[0] in 'fgh' else 'queenside' if s[0] in 'abc' else ''
    ours,theirs=wing(wk),wing(bk)
    zone={s for s in b if abs(ord(s[0])-ord(wk[0]))<=1 and abs(int(s[1])-int(wk[1]))<=1}
    attackers=[]
    for sq,p in b.items():
        if p=='.' or p.islower()==dark: continue
        # Treat empty flight squares as targets when measuring king pressure.
        if any(t in threats({**b,t:mine('K')},sq)[0] for t in zone if t!=sq and (b[t].islower()==dark or b[t]=='.')):
            attackers.append(sq)
    pushes=sum(1 for i in range(max(int(not dark),len(g.moves)-7),len(g.moves),2)
               if g.history[i]['board'][g.moves[i][:2]]==enemy('p') and wing(g.moves[i][2:4])==ours
               and g.moves[i][3] in ('456' if dark else '345'))
    if phase=='Endgame':
        if not any(p.lower()=='p' for p in b.values()):
            if not any(p in mine('QRBN') for p in b.values()):
                plan='Keep the king mobile. Look for stalemate or a chance to capture an unguarded piece.'
                cue='Black wants to drive your king toward the edge. Keep escape squares open.'
            elif not any(p in enemy('QRBN') for p in b.values()):
                plan='Restrict the enemy king and bring your own king closer to support mate.'
                cue='Black can escape through stalemate. Leave a legal move until you give mate.'
            else:
                plan='Coordinate your pieces with your king. Check for forks and skewers before trading.'
                cue='Black can try to trade into a draw. Count what would remain after an exchange.'
        elif passed(b,'w' if dark else 'b'):
            plan='Block the enemy passed pawn first. Activate your king behind the blockade.'
            cue='Black can race to promote. Count the remaining tempos before trading.'
        elif passed(b,'b' if dark else 'w'):
            plan='Support your passed pawn with your king before advancing.'
            cue='Black may blockade your passer. Keep a second weakness on the other wing.'
        else:
            plan='Activate your king and create a passed pawn on the stronger wing.'
            cue='Black can target isolated pawns. Keep your pieces active.'
    elif ours and (len(attackers)>=2 or pushes>=2):
        plan=f'Regroup your pieces on the {ours} and keep your pawn shield intact.'
        cue=f'Black is building pressure on your {ours}. Bring a defender back before attacking.'
    elif ours and theirs and ours!=theirs:
        plan=f'Keep the center stable and build pressure on the {theirs} with a rook behind your pawns.'
        cue=f'Black can race on the {ours}. Compare how quickly each side can open a file.'
    elif phase=='Opening':
        plan='Secure your king and bring out the remaining minor pieces before launching an attack.'
        cue=book[3] if book and not dark else 'Black can challenge the center. Protect your central pawns as you develop.'
    elif not theirs and mine('q') in b.values() and mine('r') in b.values():
        plan='Open a central file toward the exposed king and bring a rook into play.'
        cue='Black may seek shelter. Use your lead in activity before the king escapes.'
    elif material(b)*(-1 if dark else 1)>=3:
        plan='Trade attacking pieces while keeping enough pawns to convert your material lead.'
        cue='Black needs counterplay. Watch for checks before simplifying.'
    elif sum(p==mine('r') for p in b.values())<2 or len({s[0] for s,p in b.items() if p.lower()=='p'})==8:
        plan='Improve your least active piece. Look for a pawn exchange that opens a line toward an enemy weakness.'
        cue='Black may try to open a line first. Check which side benefits from the exchange.'
    else:
        plan='Reroute your least active piece toward a weakness and double up on an open file.'
        cue='Black may be preparing a central break. Keep your pieces connected.'
    if rows[0][0]>90000:
        plan='Keep the attack forcing and close the king’s escape routes.'
    if g.pos['check']:
        cue='Your king is in check. Compare escaping, blocking and capturing.'
    elif rows[0][0]>90000:
        cue='Look for a forced finish. Calculate checks before improving your position.'
    elif g.moves and phase!='Endgame':
        piece=g.moves[-1][2:4]
        hits,_=threats(b,piece)
        if any(b[s] in mine('QR') for s in hits):
            cue='Black attacks a major piece. Look for a forcing counterattack or protect it.'
    if phase=="Opening" and not g.moves and not hasattr(g,"practice"):
        cue='Watch how Black challenges your center before choosing a wing.'
    elif phase!='Endgame' and not g.pos['check'] and rows[0][0]<90000:
        last=g.moves[-1][2:4] if g.moves else None
        if last and b[last]==enemy('q') and ours and wing(last)==ours and (int(last[1])>=4 if dark else int(last[1])<=5):
            cue=f'Black’s queen is near your {ours}. Bring defenders back and guard the entry squares.'
        elif not dark and book and phase=='Opening' and book[0].startswith('e4 e5 f4'):
            plan='Build a broad center, develop with tempo and secure your exposed king.'
        elif not dark and book and phase=='Opening' and book[0]=='e4 e6':
            plan='Keep your pawn chain intact and prepare play on the kingside.'
    if dark:
        cue=cue.replace('Black','White')
    return dict(plan=plan,cue=cue,white=book[1] if book else '',black=book[2] if book else '')


def signals(g,rows):
    """Flag concrete motifs in competitive lines, not just an opening name."""
    b=g.pos['board']
    top=rows[0][0]
    dark=g.side=='b'
    sign=-1 if dark else 1
    def balance(board):
        return sign*material(board)
    found=[]
    def add(kind,description,line):
        if not any(item['kind']==kind for item in found):
            found.append(dict(kind=kind,text=description,move=line[0],line=line[:6]))
    for score,line in rows:
        if top-score>45 or score<-150: continue
        m=line[0]
        after=g.engine.inspect(g.moves+[m])
        label=notation(g.pos,m)
        hits,pins=threats(after['board'],m[2:4])
        targets=[s for s in hits if after['board'][s].lower() in 'kqrbn']
        if score>90000:
            add('Forced mate',f'{label} starts a mating line in {100000-score}.',line)
            if not after['legal']:
                continue
        if len(targets)>=2:
            add('Fork',f'{label} attacks {" and ".join(targets)}. Check the reply before counting material.',line)
        if pins and pins[0][0] not in threats(b,m[:2])[0]:
            add('Pin',f'{label} pins the piece on {pins[0][0]} to the king.',line)
        if len(m)==5:
            add('Promotion',f'{label} promotes a pawn.',line)
        if len(line)>1:
            answer=g.engine.inspect(g.moves+line[:2])
            gain=balance(answer['board'])-balance(b)
            if gain>=3:
                add('Material gain',f'{label} leaves you ahead by {gain} more material points after the calculated reply.',line)
            if gain<=-2 and score>=-40 and line[1][2:4]==m[2:4] and b[m[:2]].upper() in 'NBRQ':
                # Require independent compensation after acceptance, not a simple trade.
                confirm,rest=ranked(g.engine,g.moves+line[:2],1,50000)[0]
                if confirm>=-40 and rest:
                    position=g.engine.inspect(g.moves+line[:2]+[rest[0]])
                    if balance(position['board'])<balance(b) or confirm>90000:
                        brilliant=confirm>90000 or (score>100 and len(rows)>1 and score-rows[1][0]>100)
                        add('Brilliant candidate' if brilliant else 'Sacrifice candidate',
                            f'{label} offers the {names[b[m[:2]].lower()]}. After {notation(after,line[1])}, Stockfish finds compensation. Check the continuation.',
                            line[:2]+rest)
    # Look for a concrete refutation of a plausible alternative. Only show a
    # mate warning when the continuation is legal and White can avoid it.
    if -90000<top<90000:
        for score,line in rows[1:]:
            if score < -90000 and len(line)>=2:
                label=notation(g.pos,line[0])
                add('Mate threat',f'{label} lets Black force mate. Compare the defense in the main line.',line)
                break
    bait=find_bait(g,rows)
    if bait:
        found.append(bait)
    # Test tempting captures against a strong defense. A book idea alone is no alert.
    if -90000<top<90000:
        captures=[m for m in g.pos['legal'] if b[m[2:4]]!='.' and b[m[2:4]].islower()!=dark and m not in [pv[0] for _,pv in rows]]
        captures.sort(key=lambda m:VALUE[b[m[2:4]].lower()],reverse=True)
        for m in captures[:2]:
            after=g.engine.inspect(g.moves+[m])
            if not after['legal']: continue
            score,line=ranked(g.engine,g.moves+[m],1,12000)[0]
            if score+top<180 or score<80: continue
            answer=g.engine.inspect(g.moves+[m,line[0]])
            if score>90000 or answer['check'] or (line[0][2:4]!=m[2:4] and balance(answer['board'])<balance(b)-1):
                add('Capture trap',f'Beware {notation(g.pos,m)}. Black can answer with {notation(after,line[0])}. Compare the safer line.',[m]+line)
                break
    if -90000<top<90000 and len(g.moves)>=4 and not any(x['kind']=='Mate threat' for x in found):
        # A quiet developing move or pawn push can overlook an immediate mate.
        dark_queen=next((s for s,p in b.items() if p==('Q' if dark else 'q')),None)
        king=next(s for s,p in b.items() if p==('k' if dark else 'K'))
        if dark_queen and (dark_queen[1] in ('45678' if dark else '12345') or b['f7' if dark else 'f2']!=('p' if dark else 'P') and king==('e8' if dark else 'e1')):
            for m in ('g1f3','b1c3','f1c4','a2a3','h2h3','g2g4'):
                if dark:
                    m=m.translate(str.maketrans('12345678','87654321'))
                if m not in g.pos['legal'] or b[m[2:4]]!='.': continue
                after=g.engine.inspect(g.moves+[m])
                if not after['legal']: continue
                lines=g.engine.ask(g.engine.position(g.moves+[m])+'\ngo depth 2','bestmove')
                if not any('score mate 1 ' in line for line in lines): continue
                answer=lines[-1].split()[1]
                if answer not in after['legal']: continue
                end=g.engine.inspect(g.moves+[m,answer])
                if end['check'] and not end['legal']:
                    add('Mate threat',f'For example, {notation(g.pos,m)} allows {notation(after,answer)}#. Cover the mating square first.',[m,answer])
                    break
    for item in found:
        if dark:
            item['text']=item['text'].replace('Black','White')
        item['steps']=variation(g,item.pop('line'),10 if 'defense' in item else 6)
    return found


def find_bait(g,rows):
    b=g.pos['board']
    dark=g.side=='b'
    top=rows[0][0]
    def balance(board):
        return (-1 if dark else 1)*material(board)
    # Only consider credible moves and newly exposed material. Compare accepting
    # with a fresh search from the offer, so a normal exchange isn't a trap.
    if -70<=top<90000:
        candidates=[pv[0] for score,pv in rows if top-score<=50 and score>=-70]
        named={}
        if not dark and b['d1']=='Q' and b['g4']=='b' and b['c4']=='B' and b['c3']=='N' and b['e5']=='p':
            named['f3e5','g4d1']='Légal’s trap'
        if dark and b['d8']=='q' and b['g5']=='B' and b['c3']=='N' and b['f6']=='n' and b['d7']=='n' and b['d5']=='P':
            named['e6d5','c3d5']='Elephant trap'
        for move,_ in named:
            if move in g.pos['legal'] and move not in candidates:
                candidates.append(move)
        candidates.sort(key=lambda m: not any(m==pair[0] for pair in named))
        for chosen in candidates:
            offer=g.engine.inspect(g.moves+[chosen])
            ob=offer['board']
            options=[x for x in offer['legal'] if ob[x[2:4]]!='.'
                     and (x[2:4]==chosen[2:4] or x[2:4] not in threats(b,x[:2])[0])]
            if not options:
                continue
            options.sort(key=lambda x:((chosen,x) in named,VALUE[ob[x[2:4]].lower()]),reverse=True)
            reply_score,defense=ranked(g.engine,g.moves+[chosen],1,55000)[0]
            if -reply_score < -75 or top+reply_score>90 or not defense:
                continue
            for take in options[:2]:
                if take==defense[0]:
                    continue
                accepted=g.engine.inspect(g.moves+[chosen,take])
                if not accepted['legal'] or balance(accepted['board'])>balance(b):
                    continue
                score,finish=ranked(g.engine,g.moves+[chosen,take],1,36000)[0]
                if not finish or score<120 or score+reply_score<150:
                    continue
                if (chosen,take) not in named and score<90000 and finish[0][2:4]==take[2:4]:
                    continue
                name=names[ob[take[2:4]].lower()]
                label=notation(g.pos,chosen)
                bait=notation(offer,take)
                safer=notation(offer,defense[0])
                punish=notation(accepted,finish[0])
                outcome='a mating attack' if score>90000 else 'a clear advantage'
                title=named.get((chosen,take),'Capture bait')
                if score>90000 and name!='pawn':
                    kind='Brilliant candidate'
                else:
                    kind=title
                text=f'{label} offers the {name} on {take[2:4]}. If they play {bait}, {punish} starts {outcome}. A stronger reply is {safer}.'
                if title=='Elephant trap':
                    text+=' The knight can leave the pin. Taking your queen allows a bishop check that forces the queen back.'
                elif title=='Légal’s trap':
                    text='Légal’s trap. '+text+' The two knights and bishop can mate without the queen.'
                return dict(kind=kind,text=text,move=chosen,line=[chosen,take]+finish,
                                  defense=variation(g,[chosen]+defense,7))
