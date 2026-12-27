"""Position prompts and read-only comparison of a player's recent decisions."""

from coach import ranked, threats, variation
from tempo import names


def passed(board, color):
    pawn, enemy, direction = ('P','p',1) if color=='w' else ('p','P',-1)
    result=[]
    for sq,p in board.items():
        if p!=pawn:
            continue
        if not any(v==enemy and abs(ord(sq[0])-ord(t[0]))<=1 and
                   (int(t[1])-int(sq[1]))*direction>0 for t,v in board.items()):
            result.append(sq)
    return sorted(result,key=lambda s: -direction*int(s[1]))


def game_phase(g):
    """Use remaining material first, then development and elapsed play."""
    setup=getattr(g,'practice',{})
    board=g.pos['board']
    pieces=''.join(board.values()).lower()
    count=sum(pieces.count(p) for p in 'qrbn')
    if setup.get('phase')=='Endgame' or count<=4 or ('q' not in pieces and count<=6):
        return 'Endgame'
    ply=len(g.moves)+len(setup.get('labels',[]))
    if setup.get('phase')=='Middlegame' or ply>=18:
        return 'Middlegame'
    if setup.get('phase')=='Opening' and not g.moves:
        return 'Opening'
    home=sum(board[f+r]==p for r,row in [('1','NBBN'),('8','nbbn')]
             for f,p in zip('bcfg',row))
    if ply>=12 and (home<=2 or count<=10):
        return 'Middlegame'
    return 'Opening'


def strategy(g, line):
    b=g.pos['board']
    dark=getattr(g,'side','w')=='b'
    ours_piece=str.lower if dark else str.upper
    enemy='White' if dark else 'Black'
    first=line[0]
    pieces=''.join(b.values()).lower()
    heavy=pieces.count('q')*4+pieces.count('r')*2+sum(pieces.count(p) for p in 'bn')
    stage=game_phase(g)
    if first['label'].endswith('#'):
        return stage, 'Finish the game. Check which piece protects the mating square and which escape squares are covered.'
    if g.pos['check']:
        return stage,'First answer the check. Compare a king move, a capture and a block. Which leaves the fewest follow-up checks?'
    if stage=='Endgame':
        if 'p' not in pieces:
            if not any(p in ours_piece('QRBN') for p in b.values()):
                return stage,'Keep your king near the center if possible. Look for a loose piece or a stalemate escape.'
            if any(p.lower() in 'qrbn' and p.isupper()==dark for p in b.values()):
                return stage,'Check for a fork or skewer before trading. If only one bishop or knight remains against a bare king, the game is drawn.'
            return stage,'Use your pieces to cut off escape squares. Bring the king closer, leaving a legal move until you can give checkmate.'
        ours,theirs=passed(b,'b' if dark else 'w'),passed(b,'w' if dark else 'b')
        if theirs:
            sq=theirs[0]
            return stage, f'{enemy} has a passed pawn on {sq}. Count the {8-int(sq[1]) if dark else int(sq[1])-1} ranks to promotion and look for a blockade. '+(
                f'Compare that with your passer on {ours[0]}. Include whose turn it is.' if ours else
                'A rook behind the pawn can keep attacking it as it advances.' if ours_piece('R') in b.values() else 'Can your king reach its path before it promotes?')
        if ours:
            sq=ours[0]
            return stage,f'Your pawn on {sq} is passed. It has {int(sq[1])-1 if dark else 8-int(sq[1])} ranks to go. '+(
                'Try a rook behind it. Check whether advancing exposes it to capture.' if ours_piece('R') in b.values() else
                'Try to get your king in front to clear the path before pushing.')
        if not heavy:
            return stage,'King and pawn ending. Try to get your king ahead of your pawn. When the kings face each other with one square between them, the side to move usually gives up the opposition.'
        if ours_piece('R') in b.values():
            return stage,'Check your rook’s activity before trading. Can you cut off the enemy king along a rank or file? Count the pawns left on each wing before simplifying.'
        return stage,'Find the weakest pawn. Bring your king toward it and check whether a pawn exchange creates a passed pawn for either side.'
    for sq,p in b.items():
        if p==('N' if dark else 'n'):
            hits,_=threats(b,sq)
            high=[x for x in hits if b[x] in ours_piece('KQR')]
            if len(high)>1:
                return stage,f'{enemy}’s knight on {sq} forks {" and ".join(high)}. Check if you can capture it or move one target with check.'
    if stage=='Middlegame':
        loose=[]
        for sq,p in b.items():
            if p not in ours_piece('QRBN'): continue
            if any(v!='.' and v.islower()!=dark and sq in threats(b,t)[0] for t,v in b.items()):
                loose.append(names[p.lower()]+' on '+sq)
        if loose:
            return stage,'Under attack — '+', '.join(loose)+'. Compare moving, defending and counterattacking with check. A defended piece can still be lost to a cheaper attacker.'
        open_files=[f for f in 'abcdefgh' if not any(s[0]==f and p.lower()=='p' for s,p in b.items())]
        if open_files and ours_piece('R') in b.values():
            file=next((f for f in open_files if any(s[0]==f and p==ours_piece('R') for s,p in b.items())),open_files[0])
            rank='2' if dark else '7'
            return stage,f'The {file}-file has no pawns. Can a rook use it to reach {file}{rank}? Check who controls the entry square before committing.'
        if ours_piece('R') in b.values() and 'q' not in pieces:
            return stage,'With queens traded, look for a pawn exchange that opens a file for your rook. Check who would control it first.'
        return stage,'Before sacrificing, calculate their strongest capture and your next forcing move. If the attack stops, bring your least active piece into play.'
    return stage,'Which piece is still at home? Look for a developing move that also attacks or defends a central square.'


def comparison(g, start=None):
    """Use the same starting position for the actual line and the engine line."""
    offset=int(g.side=='b')
    if len(g.moves)<=offset:
        raise ValueError('No moves')
    last=(len(g.moves)-1-offset)//2*2+offset
    if start is not None and (type(start)!=int or start<0 or start>last or start%2!=offset):
        raise ValueError('Choose one of your moves')
    indexes=[start] if start is not None else range(max(offset,last-4),last+1,2)
    def evaluate(i):
        pos=g.history[i]
        if not pos['legal']:
            return (-100000 if pos['check'] else 0),[]
        return ranked(g.engine,g.moves[:i],1,26000)[0]
    candidates=[]
    for i in indexes:
        score,pv=evaluate(i)
        loss=0 if pv[0]==g.moves[i] else score+evaluate(i+1)[0]
        candidates.append((loss,i,pv))
    _,idx,pv=max(candidates)
    from types import SimpleNamespace
    view=SimpleNamespace(engine=g.engine,pos=g.history[idx],moves=g.moves[:idx])
    best,pv=ranked(g.engine,view.moves,1,75000)[0]
    actual=g.moves[idx]
    if actual==pv[0]:
        delta=0
    elif g.history[idx+1]['legal']:
        delta=best+ranked(g.engine,g.moves[:idx+1],1,65000)[0][0]
    else:
        delta=best+evaluate(idx+1)[0]
    label=g.labels[idx]
    improved=variation(view,pv,8)
    original=variation(view,g.moves[idx:idx+8],8)
    move=improved[0]['label']
    if actual==pv[0]:
        message=f'{label} matched Stockfish. Compare how your opponent answered with the defense in the engine line.'
    elif delta<=35:
        message=f'{label} and {move} scored similarly in this search. Compare their plans.'
    elif best>90000:
        message=f'After {label} you missed a faster forced mate. Start with {move}.'
    else:
        message=f'Instead of {label}, try {move}. '+improved[0]['why']
    return dict(index=idx, board=view.pos['board'], original=original, improved=improved,
                message=message,stage=strategy(view,improved)[0])


def opponent_plan(g, rows):
    """Distinguish what happened from motifs shared by alternative engine lines."""
    phase=game_phase(g)
    dark=g.side=='b'
    if len(g.moves)<(1 if dark else 2):
        return None
    b=g.pos['board']
    history=[]
    for i in range(max(int(not dark),len(g.moves)-7),len(g.moves),2):
        m=g.moves[i]
        history.append((g.labels[i],g.history[i]['board'][m[:2]],m))
    recent=' · '.join(t[0] for t in history)
    king=next(s for s,p in b.items() if p==('k' if dark else 'K'))
    flank='abc' if king[0] in 'abc' else 'fgh' if king[0] in 'fgh' else ''
    # Only look at attacks newly created by Black's last turn.
    def attacks(board):
        return {(sq,t) for sq,p in board.items() if p!='.' and p.islower()!=dark
                for t in threats(board,sq)[0]}
    new_hits=attacks(b)-attacks(g.history[-2]['board'])
    order='KQRBNP'
    danger=sorted(new_hits,key=lambda hit:(order.index(b[hit[1]].upper()),hit))
    if g.pos['check']:
        now='Check. Deal with it before considering a longer plan.'
    elif danger:
        src,t=danger[0]
        now=f'The {names[b[src].lower()]} on {src} attacks your {names[b[t].lower()]} on {t}. Check its defenders.'
    else:
        now='No new direct attack on your pieces from the last move.'
    # Compare Black's next two turns after different candidate White moves.
    themes={}
    for _,line in rows:
        board=b.copy()
        def record(key,move):
            themes.setdefault(key,{})[line[0]]=move
        for j,m in enumerate(line[:4]):
            a,t=m[:2],m[2:4]
            p=board[a]
            empty=board[t]=="."
            if j%2:
                role=p.lower()
                if phase=='Endgame' and role in 'kp':
                    record('king' if role=='k' else 'advance',m)
                elif role=='k' and abs(ord(a[0])-ord(t[0]))==2:
                    record('castle',m)
                elif role=='p' and t in ('c5','d5','e5','c4','d4','e4'):
                    record('center',m)
                elif role=='p' and t[0] in flank:
                    record('wing',m)
                elif phase=='Opening' and role in 'bn' and a[1]==('1' if dark else '8'):
                    record('develop',m)
                elif role=='r':
                    record('rook',m)
                if board[t].isupper()!=dark and not empty:
                    record('capture '+t,m)
            board[a],board[t]='.',p
            if len(m)==5:
                board[t]=m[4].upper() if p=='P' else m[4]
            if p.lower()=='k' and abs(ord(a[0])-ord(t[0]))==2:
                src,dest=('h','f') if t[0]=='g' else ('a','d')
                board[dest+a[1]],board[src+a[1]]=board[src+a[1]],'.'
            if p.lower()=='p' and a[0]!=t[0] and empty:
                board[t[0]+a[1]]='.'
    ideas={
        'king':'Black may bring the king closer. Check which entry squares you can deny.',
        'advance':'Black may advance a pawn. Count the moves to promotion before committing your king.',
        'castle':'Black may castle soon. Check whether the center can open before the king gets safe.',
        'center':'Black may challenge your center. Count the defenders of your central pawns before pushing on the flank.',
        'wing':f'Black may push pawns toward your king on {king}. Look for a central break or a way to keep the files closed.',
        'develop':'Black may bring more minor pieces out. Use the time to finish development and protect your center.',
        'rook':'Black may reposition a rook. Check which file it could enter and whether you can contest it.'
    }
    key=max(themes,key=lambda k:(len(themes[k]),k.startswith('capture')),default=None)
    samples=themes.get(key,{})
    if rows and rows[0][0]==99999:
        plan='You have mate in one. Black has no time to carry out a plan.'
        evidence='Check the winning move below.'
    elif len(samples)>=2:
        plan=ideas.get(key,f'Black considers captures on {key[-2:]} in the calculated lines. Can you defend that square or make a stronger threat?')
        paths=', '.join(m[:2]+'–'+m[2:4] for m in dict.fromkeys(samples.values()))
        evidence=f'After {len(samples)} of {len(rows)} candidate moves, Stockfish shows {paths} within two Black turns.'
    elif phase!='Endgame' and len([1 for _,p,m in history if p.lower()=='p' and m[2] in flank])>=2:
        plan=f'Black has moved pawns on your king’s wing twice or more. Watch for a file opening toward {king}.'
        evidence='Based on recent moves. The calculated replies vary.'
    else:
        plan='No single plan stands out. Compare how Black responds to different candidate moves.'
        evidence='The next moves depend on your choice.'
    if dark:
        plan=plan.replace('Black','White')
        evidence=evidence.replace('Black','White')
    return dict(recent=recent,now=now,plan=plan,evidence=evidence)
