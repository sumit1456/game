"""Exercise actual engine responses without touching the user's saves."""
from pathlib import Path
from tempfile import TemporaryDirectory

import tempo
import web
from coach import lesson
from analyzer import load_game


def test_sides():
    engine=tempo.Engine()
    original=web.FILE
    try:
        with TemporaryDirectory() as folder:
            web.FILE=Path(folder)/'game.json'
            s=web.Session(engine)
            def act(op,value=None):
                return s.action(dict(op=op,value=value,fen=s.game.pos['fen']))
            def manual(op,value=None):
                return s.action(dict(op=op,manual=True,value=value,fen=s.game.pos['fen']))
            manual('move','e2e4')
            assert manual('move','e7e5')['moves']==['e2e4','e7e5']
            assert s.owners==[True,True]
            assert manual('undo')['moves']==['e2e4']
            assert manual('lesson')['lesson'] and s.game.side=='w'
            assert len(act('reply')['moves'])==2 and s.owners==[True,False]
            manual('undo')
            manual('undo')
            act('side','b')
            assert act('new')['side']=='b'
            first=act('reply')['fen']
            assert act('undo')['fen']==first
            act('move',s.game.pos['legal'][0])
            act('reply')
            assert load_game(engine,'',s.game)[1]==['Opponent','You']
            assert act('review')['index']==1
            assert act('undo')['fen']==first
            s=web.Session(engine)
            assert s.game.side=='b'
            assert act('side','w')['fen']==first
            assert act('side','b')['fen']==first
            assert act('generate','Endgame')['side']=='b'
            act('reply')
            if not s.game.result():
                assert act('lesson')['lesson']['phase']=='Endgame'
            act('side','w')
            assert act('regular')['side']=='b'
            assert act('resume','Endgame')['side']=='w'

        def game(seq):
            g=tempo.Game(engine)
            for move in seq.split():
                g.play(move)
            g.side='b' if len(g.moves)%2 else 'w'
            return g
        g=game('e2e4 c7c6 d2d4 d7d5 e4e5')
        info=lesson(g)
        assert 'd4' in info['opening']['plan']
        assert info['playbook'][0]['done'] and not info['playbook'][1]['done']
        assert info['intent']['recent']=='e4 · d4 · e5'
        g.play('c8f5')
        g.play('g1f3')
        assert lesson(g)['playbook'][1]['done']
        for seq,move,bait in [
            ('d2d4 d7d5 c2c4 e7e6 b1c3 g8f6 c1g5 b8d7 c4d5','e6d5','c3d5'),
            ('e2e4 e7e5 g1f3 d7d6 f1c4 c8g4 b1c3 g7g6','f3e5','g4d1')]:
            g=game(seq)
            signal=next(x for x in lesson(g)['signals'] if 'defense' in x)
            assert signal['steps'][1]['move']==bait
            assert signal['defense'][1]['move']!=bait
            for line in (signal['steps'],signal['defense']):
                assert line[0]['move']==move
                replay=game(seq)
                for step in line:
                    replay.play(step['move'])
                    assert replay.pos['board']==step['board']
                assert g.moves==seq.split()
    finally:
        web.FILE=original
        engine.close()


if __name__=='__main__':
    test_sides()
    print('Color, playbook and bait tests passed')
