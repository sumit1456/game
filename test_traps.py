"""Check phase transitions, live lines, conditional setups and example boards."""
from unittest.mock import patch
from tempo import Game, Engine
from coach import lesson, ranked
from strategy import game_phase
from practice import PositionEngine
from traps import scan, example


def test_traps():
    engine=Engine()
    def game(moves):
        g=Game(engine)
        for m in moves.split():
            g.play(m)
        g.side='b' if len(g.moves)%2 else 'w'
        return g
    try:
        mid=game('e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 g7g6 c1e3 f8g7 d1d2 e8g8 e1c1 b8c6')
        end=Game(PositionEngine(engine,'8/8/3k4/8/8/5K2/8/R7 w - - 0 1'))
        end.practice=dict(phase='Opening',labels=['e4','e5','f4'])
        for g,phase in [(mid,'Middlegame'),(end,'Endgame')]:
            info=lesson(g)
            assert info['phase']==phase and not info['opening'] and not info['playbook']
            assert not info['training']['white'] and not info['training']['black']
            if g is end:
                assert 'pawn' not in str(info['training']).lower()
        for side in 'wb':
            for phase in ['Opening','Middlegame','Endgame']:
                item=example(engine,phase,side)
                assert item['example'] and item['steps'][0]['move']==item['defense'][0]['move']
                assert item['steps'][1]['move']!=item['defense'][1]['move']
                if phase=='Middlegame':
                    assert item['steps'][-1]['label'].endswith('#')
                if phase=='Endgame':
                    assert item['steps'][-1]['why'].startswith('Stalemate')
        assert example(engine,'Opening','w',['e4','c6'])['steps'][-1]['label']=='Nd6#'
        assert example(engine,'Opening','b',['e4','e5'])['steps'][-1]['label']=='Qxh1'
        # Fix only the approach path to avoid relying on engine move ordering.
        # Stockfish still verifies the bait, refutation and better reply.
        for skip in (0,2,4):
            line='e2e4 e7e5 g1f3 d7d6 f1c4 c8g4 b1c3 g7g6'.split()
            start=' '.join(line[:8-skip])
            g=game(start)
            snapshot=g.moves.copy()
            def candidates(e,moves,count,nodes):
                if len(moves)<8:
                    return [(0,line[len(moves):]+['f3e5'])]
                return ranked(e,moves,count,nodes)
            with patch('traps.ranked',candidates):
                item=scan(g)
            assert item['setup']==skip//2+1 and not item.get('example')
            for branch in ('steps','defense'):
                replay=game(start)
                for step in item[branch]:
                    replay.play(step['move'])
                    assert replay.pos['board']==step['board']
            assert item['steps'][skip+1]['move']=='g4d1'
            assert item['steps'][-1]['label']=='Nd5#'
            assert g.moves==snapshot and game_phase(g)=='Opening'
        g=game('')
        assert scan(g)['example'] and not g.moves
    finally:
        engine.close()


if __name__=='__main__':
    test_traps()
    print('Phase and trap checks passed')
