import re
import tempo
from coach import lesson
from patterns import advice


def test_patterns():
    engine=tempo.Engine()
    try:
        def game(line):
            g=tempo.Game(engine)
            for m in line.split():
                g.play(m)
            return g
        assert not lesson(game(''))['signals']
        for seq,kind in [
            ('e2e4 e7e5 b1c3 f8c5 a2a3 d8h4','Mate threat'),
            ('e2e4 e7e5 d1h5 b8c6 f1c4 g8f6','Forced mate'),
            ('e2e4 e7e5 g1f3 d7d6 f1c4 c8g4 b1c3 g7g6','Brilliant candidate'),
            ('e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 f3g5 d7d5 e4d5 f6d5','Fork'),
        ]:
            g=game(seq)
            snapshot=g.moves.copy()
            info=lesson(g)
            assert g.moves==snapshot
            assert kind in [s['kind'] for s in info['signals']],(kind,info['signals'],info['choices'])
            for item in info['signals']:
                replay=game(seq)
                for step in item['steps']:
                    replay.play(step['move'])
                    assert replay.pos['board']==step['board']
            brief=info['training']
            assert brief['white'] and brief['black']
            assert not re.search(r'\b[a-h][1-8]\b',brief['plan']+brief['cue'])
        g=game('e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 e1g1 h7h5 d2d3 h5h4')
        advice_text=advice(g,'Middlegame',[(0,[])])
        assert 'kingside' in advice_text['cue']
    finally:
        engine.close()


if __name__=='__main__':
    test_patterns()
    print('Training checks passed')
