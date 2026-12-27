"""Export the played main line, independent of previews and coach variations."""
import textwrap


def export_pgn(game, level):
    outcome = game.result()
    result = ('1-0' if outcome.startswith('White wins') else
              '0-1' if outcome.startswith('Black wins') else
              '1/2-1/2' if outcome else '*')
    side, level = game.finished_as or (game.side, level)
    opponent = 'ChatGPT' if level == 'chat' else 'Stockfish'
    white, black = ('You', opponent) if side == 'w' else (opponent, 'You')
    setup = getattr(game, 'practice', None)
    tags = dict(Event='Tempo practice' if setup else 'Tempo game', Site='Local',
                Date=game.started, Round='-', White=white, Black=black, Result=result)
    if level != 'chat':
        tags['TempoLevel'] = level
    if setup:
        tags.update(SetUp='1', FEN=game.history[0]['fen'])
        if 'seed_moves' in setup:
            tags['TempoSeed'] = ' '.join(setup['seed_moves'])
            if setup.get('layout'):
                tags['TempoLayout'] = setup['layout']
    headers = '\n'.join(f'[{key} "{value}"]' for key, value in tags.items())
    first = int(game.history[0]['fen'].split()[-1])
    tokens = []
    for i, label in enumerate(game.labels):
        if i % 2 == 0:
            tokens.append(f'{first+i//2}.')
        tokens.append(label)
    if game.resigned:
        tokens.append('{'+('White' if game.resigned=='w' else 'Black')+' resigned.}')
    tokens.append(result)
    return headers+'\n\n'+textwrap.fill(' '.join(tokens), width=78, break_on_hyphens=False)+'\n'
