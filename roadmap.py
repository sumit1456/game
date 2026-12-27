"""Training recommendations from the player's own decisions, newest game first."""
from collections import Counter, defaultdict
import opening_courses
import hashlib
import json
import zlib

# Title, explanation, board exercise, transfer test.
LESSONS = {
 'convert': ('Convert a winning position',
 'A winning evaluation assumes you find the continuation. Name your advantage first. Extra material usually favors exchanging active enemy pieces while keeping enough pawns to win. An exposed king calls for forcing play before the opponent can regroup.',
 'Compare a simplifying move with an active move. After each, give your opponent their strongest check or threat. Count material again at the end of the exchanges and check for stalemate or a pawn race.',
 'In your next five games, record every lead of two pawns or more and the first move that puts it at risk.'),
 'defend': ('Spot the opponent’s threat',
 'Treat their last move as a change to the board. Which line opened, which square lost a defender, and what would they play with a second turn? A pinned defender may be unable to recapture.',
 'List their checks first. If in check, test taking the attacker, blocking the line and moving the king. For a loose piece, compare retreat, adding a defender and a counterattack with tempo. Test your choice against their strongest reply.',
 'Before every move for five games, name one dangerous reply. Review any new immediate mates or material losses.'),
 'resist': ('Defend an inferior position',
 'When behind, preserve drawing chances. A rook behind a passed pawn can both attack and defend. Active checks may buy time. Trading every piece can leave a lost pawn ending, while trading their last pawns can save a draw.',
 'Identify the opponent’s easiest winning plan. Calculate a blockade, an active check and a threat against a weak pawn. Pick the line that makes progress hardest. A best defense can still be losing.',
 'In each worse position write down one drawing idea before checking the engine. Look for fewer further losses of evaluation.'),
 'force': ('Calculate forcing moves',
 'A forcing move limits useful replies. Checks narrow the legal choices, captures can demand recapture, and direct threats can tie down a defender. A check that helps their king escape may be worse than a quiet threat.',
 'Choose two candidates. For each, visualize your move, their toughest reply and your continuation without moving the pieces. Include intermediate checks before automatic recaptures. At the first quiet position compare material, king safety and activity.',
 'Predict three plies before touching the board. Repeat on different days until you can explain both the reply and the follow-up.'),
 'mate': ('Build a mating net',
 'Count escape squares before looking for checks. A queen beside the king needs protection. A rook controls a rank or file, a bishop cuts a diagonal, and a knight can cover squares behind a wall of pawns.',
 'For each check, test king escapes, captures of the checker and blocks. If one escape survives, find a way to cover it. In double check only a king move works. Calculate to the finish when possible.',
 'Solve each line twice without hints and explain why the king cannot escape. A short engine preview may end before mate.'),
 'pawn': ('Decide when to push a pawn',
 'A pawn cannot retreat. A white pawn on e4 controls d5 and f5. After e5 it controls d6 and f6 instead. If a knight can now settle on d5, the push has a cost. It may still be strong if it drives a defender away or creates a protected passer.',
 'Name the purpose of the push. Mark the two squares abandoned and the two gained. Calculate captures on the new square, a push past it and an opponent check that ignores it. Compare with improving a piece first.',
 'For every pawn push near your king or in the centre, say what becomes undefended. Check whether the engine prefers waiting or a different break.'),
 'tactic': ('Find loose pieces and tactics',
 'Look for undefended pieces and aligned kings, queens and rooks. Two loose targets suggest a fork. A piece protecting two targets may be overloaded. A geometric fork is useful only when you can collect material safely.',
 'Trace long lines through blockers. Test a check, a deflection and an intermediate capture. Count the full exchange, including a possible recapture after the apparent win.',
 'Reconstruct each position from memory the next day. Name both targets or the overloaded defender before moving.'),
 'opening': ('React to changes in the opening',
 'Development is a plan, not a fixed sequence. After a central pawn move or an exchange of a knight, recount defenders of e4, e5, d4 and d5. A central pawn can become available, but a queen check or pin can make it poisoned.',
 'Compare your usual developing move with a central capture or break. Calculate the opponent’s strongest reply and check whether your king can still castle safely.',
 'Replay the first ten moves from each side. Pause at the first departure from your usual setup and explain what changed.'),
}


def scores(m):
    sign = -1 if m['i'] % 2 else 1
    return sign*m['before'], sign*m['after']


def tags(m):
    if not m['error']:
        return set()
    before, after = scores(m)
    result = set()
    if before >= 200 and after < 60:
        result.add('convert')
    if before <= -100 and (m['loss'] >= 10 or m['grade']=='Allows mate'):
        result.add('resist')
    if m['allowed'] or m['context']=='In check' or m['reply'].endswith(('+','#')):
        result.add('defend')
    if m['grade']=='Missed mate':
        result.add('mate')
    if m['best'].endswith(('+','#')) or 'x' in m['best']:
        result.add('force')
    if m['context']=='Pawn move':
        result.add('pawn')
    if set(m['missed']) - {'Mate'} or m['theme']=='Material loss':
        result.add('tactic')
    if m['phase']=='Opening':
        result.add('opening')
    return result


def evidence(key, rows, entries):
    counts = Counter((m['phase'], 'Black' if m['i'] % 2 else 'White') for m in rows)
    (phase, side), count = counts.most_common(1)[0]
    summary = f'{count} of {len(rows)} positions came in the {phase.lower()} as {side}.'
    if key == 'opening':
        by_line = Counter((entries[m['game']]['opening'], m['i'] % 2) for m in rows)
        summary = ' · '.join(f"{name} as {'Black' if parity else 'White'} ({n})"
                             for (name, parity), n in by_line.most_common(3))
    elif key == 'defend':
        replies = Counter(tag for m in rows for tag in m['allowed'])
        if replies:
            summary += ' Possible replies included ' + ', '.join(
                f'{tag.lower()} ({n})' for tag, n in replies.most_common()) + '.'
    elif key == 'force':
        checks = sum(m['best'].endswith(('+', '#')) for m in rows)
        summary += f' Stockfish preferred a check in {checks} and a non-checking capture in {len(rows)-checks}.'
    return summary


def allocate_minutes(modules):
    # Round the existing two-hour budget while preserving the exact total.
    if not modules:
        return
    total = sum(m['impact'] for m in modules)
    for m in modules:
        fraction = m['impact']/total if total else 1/len(modules)
        share = 1 + (120-len(modules))*fraction
        m['minutes'] = int(share)
        m['fraction'] = share - int(share)
    remaining = 120 - sum(m['minutes'] for m in modules)
    for m in sorted(modules, key=lambda m:-m['fraction'])[:remaining]:
        m['minutes'] += 1
    for m in modules:
        del m['fraction']


def build(entries, moves):
    window = min(len(entries), 10)
    recent = [m for m in moves if m['game'] < window]
    groups = defaultdict(list)
    habits = defaultdict(list)
    sides = {}
    for m in moves:
        if m['game'] >= 20:
            continue
        for topic in tags(m):
            groups[topic].append(m)
        if m['game'] >= window:
            continue
        if m['error'] and m['phase']=='Opening':
            habits[entries[m['game']]['opening'],m['i']%2,m['best'].rstrip('+#')].append(m)
    for side, parity in [('White',0), ('Black',1)]:
        own = [m for m in recent if m['i']%2==parity]
        if not own:
            continue
        first = {}
        for m in own:
            if m['phase']!='Opening':
                first.setdefault(m['game'], scores(m)[0])
        sides[side] = dict(games=len({m['game'] for m in own}), moves=len(own),
                           errors=sum(m['error'] for m in own), transitions=len(first),
                           ahead=sum(v>=100 for v in first.values()),
                           leads=len({m['game'] for m in own if scores(m)[0]>=200}),
                           slips=sum('convert' in tags(m) for m in own))
    modules, resting = [], []
    for key,(title,theory,exercise,goal) in LESSONS.items():
        events = groups[key]
        now = [m for m in events if m['game']<window]
        games = len({m['game'] for m in now})
        previous = len({m['game'] for m in events if m['game']>=window})
        # One severe incident stays in practice for five games. Otherwise require repetition.
        fresh = any(m['game']<5 for m in now)
        serious = any(m['game']<5 and (m['loss']>=20 or 'mate' in m['grade']) for m in now)
        # A large decline over comparable windows also retires a low-frequency topic.
        improving = previous>=5 and games<=2 and not serious
        if improving or not fresh or (games<2 and not serious):
            if events:
                resting.append(dict(title=title,games=games,previous=previous))
            continue
        examples = []
        for m in sorted(now,key=lambda m:-m['loss']):
            examples.append(dict(game=m['game'],i=m['i'],phase=m['phase'],played=m['played'],
                                 best=m['best'],reply=m['reply'],scores=scores(m),
                                 opening=entries[m['game']]['opening'],loss=m['loss'],
                                 allowed=m['allowed'],missed=m['missed'],context=m['context']))
        # Each game contributes only its worst swing to a topic.
        worst = defaultdict(float)
        for m in now:
            worst[m['game']] = max(worst[m['game']], m['loss'])
        modules.append(dict(key=key,title=title,theory=theory,exercise=exercise,goal=goal,
                            games=games,count=len(now),previous=previous,examples=examples,
                            evidence=evidence(key,now,entries),peak=max(worst.values()),
                            impact=round(sum(worst.values()),1)))
    modules.sort(key=lambda x:(-x['impact'],-x['games'],x['key']))
    allocate_minutes(modules)
    openings=opening_courses.recommendations(entries,recent)
    repeated=[dict(opening=k[0],side='Black' if k[1] else 'White',best=k[2],
                   examples=[dict(game=m['game'],i=m['i'],played=m['played']) for m in rows])
              for k,rows in habits.items() if len({m['game'] for m in rows})>=2]
    return dict(window=window,previous=min(10,len(entries)-window),sides=sides,
                modules=modules,resting=resting,repeated=repeated,openings=openings,
                catalog=[opening_courses.course(name) for name in sorted(opening_courses.BOOK)])


def cache_game(series, session, index, save=False):
    """Bounded local analysis cache. No duplicate PGNs, independent of source or game order."""
    entry = series.entries[index]
    identity = [session.engine.version,series.deep,entry['pgn'],entry['mine']]
    key = 'roadmap:1:' + hashlib.sha256(json.dumps(identity).encode()).hexdigest()
    with session.store.connect() as db:
        if save:
            rows = [m for m in series.moves if m['game']==index]
            lines = {i:v for (j,i),v in series.lines.items() if j==index}
            value = zlib.compress(json.dumps([rows,lines]).encode())
            db.execute('INSERT OR REPLACE INTO roadmap_cache VALUES (?,?)',(key,value))
            db.execute("DELETE FROM roadmap_cache WHERE rowid IN (SELECT rowid FROM roadmap_cache WHERE id LIKE 'roadmap:%' ORDER BY rowid DESC LIMIT -1 OFFSET 48)")
            return
        record = db.execute('SELECT value FROM roadmap_cache WHERE id=?',(key,)).fetchone()
        if not record:
            return False
        rows,lines = json.loads(zlib.decompress(record[0]))
        series.moves.extend(dict(m,game=index) for m in rows)
        series.lines.update({(index,int(i)):v for i,v in lines.items()})
        return True
