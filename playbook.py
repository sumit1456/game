"""Human opening themes. Only the engine shortlist marks a move worth trying now."""
from tempo import notation

# Each entry pairs a strategic aim with milestones in that side's move history.
PLANS = {
    'e4 c6': (
        ('Claim space and protect the base of your center against a flank attack.',
         'd4:Build a pawn center with d4', 'Nf3/Nc3/Nd2:Develop a knight to support the center'),
        ('Challenge the center and free your light bishop before closing its diagonal.',
         'd5:Challenge e4 with …d5', 'Bf5/Bg4:Develop the c8 bishop before …e6')),
    'e4 e6': (
        ('Support your pawn chain and use your extra space to develop.',
         'd4:Occupy d4', 'Nc3/Nd2/e5:Support or advance the e-pawn'),
        ('Attack the base of the pawn chain and increase pressure with a knight.',
         'd5:Contest e4 with …d5', 'c5:Challenge d4 with …c5', 'Nc6:Increase pressure on d4')),
    'e4 e5 f4': (
        ('Use the time spent taking your pawn to build a center and secure your king.',
         'Nf3:Cover h4 with Nf3', 'd4:Open the diagonal for your c1 bishop', 'Bc4/Bb5/Be2:Free the way to castle'),
        ('Challenge the center before White finishes developing. Return the extra pawn if needed.',
         'd5/d6:Strike with …d5 or prepare development with …d6', 'Nf6/Nc6:Develop a knight toward the center')),
    'e4 c5': (
        ('Open the center and develop quickly before the queenside counterattack.',
         'Nf3:Support d4 with Nf3','d4:Offer the central trade with d4','Nxd4:Centralize the knight after …cxd4'),
        ('Trade a flank pawn for a central pawn and use the half-open file for counterplay.',
         'cxd4:Exchange on d4 in the Open Sicilian','Nf6:Pressure e4 with …Nf6','Nc6/Nd7:Develop the queenside knight')),
    'e4 e5 Nf3 Nc6 Bc4': (
        ('Keep the bishop aimed at the weak pawn near the king. Prepare a central break.',
         'Bc4:Point the bishop at f7','c3/d3/d4:Prepare or play d4'),
        ('Contest the center and watch for two attackers near your king.',
         'Nf6:Challenge e4','Bc5/Be7/Bb4:Clear f8 for castling')),
    'e4 e5 Nf3 Nc6 Bb5': (
        ('Protect your center before removing the knight that guards theirs.',
         'Bb5:Pressure the c6 knight','Re1/d3:Reinforce e4'),
        ('Keep your center defended while gaining time against the bishop.',
         'a6/Nf6:Question the bishop or attack e4','Be7/Bc5:Develop the kingside bishop')),
    'd4 d5 c4': (
        ('Draw a defender away from the center and prepare to expand.',
         'Nc3:Increase pressure on d5','Nf3:Reinforce d4','e3/e4:Free your light bishop'),
        ('Contest the center and develop before trying to hold an extra pawn.',
         'e6/c6/dxc4:Support d5 or exchange on c4','Nf6:Control e4 with …Nf6','c5/e5:Challenge the center when ready')),
    'd4 d5 Bf4': (
        ('Support your central pawn and build pressure toward the kingside.',
         'Bf4:Develop outside the pawn chain','e3:Support d4','Bd3:Point the bishop toward h7'),
        ('Challenge the center and look for pressure on the exposed queenside.',
         'c5:Attack d4','Nc6:Increase pressure on d4','Qb6:Test whether b2 needs defense')),
    'e4 e5': (
        ('Develop with threats against the center and get your king safe.',
         'Nf3/Nc3:Develop a knight toward the center','Bc4/Bb5/Be2:Clear f1 for castling'),
        ('Keep central control while developing and protecting the weak pawn beside your king.',
         'Nc6/Nf6:Develop a knight toward the center','Bc5/Be7/Bb4:Clear f8 for castling')),
}


def goals(g,phase,rows,training,info):
    dark=g.side=='b'
    if dark:
        # The older opening examples address White directly.
        info.update(plan=training['plan'],trap='Check for forcing replies before accepting material.')
        training.update(white='',black='')
    if phase!='Opening':
        return []
    labels=[s.rstrip('+#') for s in getattr(g,'practice',{}).get('labels',[])+g.labels]
    prefix=max((key for key in PLANS if labels[:len(key.split())]==key.split()),key=len,default=None)
    played=labels[int(dark)::2]
    b=g.pos['board']
    if prefix:
        aim,*tasks=PLANS[prefix][int(dark)]
        other=PLANS[prefix][int(not dark)][0]
        if dark:
            training.update(white=other,black=aim)
        if training['plan'].startswith('Secure your king'):
            training['plan']=aim
        if dark and training['cue'].startswith('White can challenge'):
            training['cue']='White’s idea is to '+other[0].lower()+other[1:]
        if dark:
            info['plan']=aim
    else:
        tasks=['Nf6/Nc6:Develop a knight toward the center' if dark else 'Nf3/Nc3:Develop a knight toward the center']
    if prefix=='e4 c6' and dark:
        if b['c8']=='b' and b['e6']=='p':
            tasks.pop()
            info['plan']='The e6 pawn blocks the bishop. Look for a route via d7 or prepare a central exchange.'
        if b['e5']=='P' and b['d4']=='P':
            info['plan']='The e5 pawn gains space, but d4 supports it. Attack d4 first. Once the c-pawn moves, …Nc6 and …Qb6 can add pressure. Check b7 when your bishop leaves.'
            tasks+=['c5:Undermine d4 with …c5','Nc6:Bring the b8 knight to c6 after the pawn moves']
            if not g.pos['check'] and rows[0][0]<90000 and training['plan']==aim:
                training['plan']='Develop the light bishop if possible, then attack the base of the advanced pawn chain.' if b['c8']=='b' and b['e6']!='p' else 'Attack the base of the advanced pawn chain. Add pressure before exchanging.'
        elif 'exd5' in labels and 'cxd5' in played:
            info['plan']='The center has changed. Develop with …Nc6 and …Nf6. Watch for a white bishop on d3 aiming at h7.'
            tasks+=['Nc6:Pressure d4','Nf6:Control e4']
        elif b['e4'] in 'NB' and 'dxe4' in played:
            info['plan']='Look for …Bf5 to challenge the piece on e4. If it moves, check whether your bishop needs a retreat square.'
    rights=g.pos['fen'].split()[2]
    if any(c in rights for c in ('kq' if dark else 'KQ')) or any(m.startswith('O-O') for m in played):
        tasks.append('O-O/O-O-O:Castle once the route is safe')
    active={notation(g.pos,pv[0]):score for score,pv in rows if rows[0][0]-score<=45}
    result=[]
    for item in tasks:
        moves,text=item.split(':')
        options=moves.split('/')
        done=any(m in played for m in options)
        match=next((m for m in options if m in active),None)
        if match and not done:
            text+=f' · Stockfish candidate {match}'
        result.append(dict(text=text,done=done))
    return result
