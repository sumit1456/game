"""Check exports against Stockfish and the local analyzer with isolated saves."""
from pathlib import Path
from tempfile import TemporaryDirectory

import web
from analyzer import load_game
from tempo import Engine, Game
from game_pgn import export_pgn


def test_pgn():
    original=web.FILE
    engine=Engine()
    try:
        with TemporaryDirectory() as folder:
            web.FILE=Path(folder)/'test.json'
            s=web.Session(engine)
            def act(op,value=None):
                return s.action(dict(op=op,value=value,fen=s.game.pos['fen']))
            for side,result in [('w','0-1'),('b','1-0')]:
                act('new')
                act('side',side)
                s.game.play('e2e4')
                assert s.state()['pgn'].endswith('1. e4 *\n')
                saved=act('resign')
                assert saved['pgn'].endswith(result+'\n')
                assert f'[Result "{result}"]' in saved['pgn']
                assert saved['result'].endswith('by resignation')
                assert saved['moves']==['e2e4']
                s=web.Session(engine)
                assert s.state()['pgn']==saved['pgn']
                try:
                    act('reply' if side=='w' else 'move','e7e5')
                    raise AssertionError('Game continued')
                except ValueError:
                    pass
                restored,players=load_game(engine,saved['pgn'],s.game)
                assert players[int(side=='b')]=='You'
                assert restored.moves==s.game.moves and not restored.result()
                assert act('analyze')['total']==1
                assert not act('undo')['result'] and s.game.moves==['e2e4']
            for phase in ('Opening','Middlegame','Endgame'):
                act('generate',phase)
                s.game.play(s.game.pos['legal'][0])
                pgn=act('resign')['pgn']
                s=web.Session(engine)
                assert s.state()['pgn']==pgn
                root=s.game.history[0]['fen']
                final=s.game.pos['fen']
                act('regular')
                game,_=load_game(engine,pgn,s.game)
                assert game.history[0]['fen']==root and game.pos['fen']==final
            for moves,ending in [('f2f3 e7e5 g2g4 d8h4','Qh4# 0-1'),
                                 ('g1f3 g8f6 f3g1 f6g8 '*2,'Ng8 1/2-1/2')]:
                game=Game(engine)
                for move in moves.split():
                    game.play(move)
                pgn=export_pgn(game,'700')
                assert pgn.strip().endswith(ending)
                assert load_game(engine,pgn,s.game)[0].moves==game.moves
    finally:
        web.FILE=original
        engine.close()


if __name__=='__main__':
    test_pgn()
    print('Resignation and PGN round trips passed')
