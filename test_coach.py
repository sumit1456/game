from unittest.mock import patch
import coach
import tempo


def test_coach():
    e=tempo.Engine()
    try:
        g=tempo.Game(e)
        for m in 'e2e4 e7e5 d1h5 b8c6 f1c4 g8f6'.split():
            g.play(m)
        old=g.pos['fen']
        info=coach.lesson(g)
        assert info['steps'][0]['label']=='Qxf7#'
        assert 'mate in one' in info['wings']
        assert 'Queen' in info['opening']['title']
        trial=coach.lesson(g,'h5e2')
        assert trial['steps'][0]['move']=='h5e2'
        assert 'Qxf7#' in trial['verdict']
        assert g.pos['fen']==old and len(g.moves)==6
        for step in trial['steps']:
            g.play(step['move'])
            assert step['board']==g.pos['board']
        g=tempo.Game(e)
        for m in 'e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 g7g6 c1e3 f8g7 d1d2 e8g8 e1c1 b8c6'.split():
            g.play(m)
        assert 'Dragon' in coach.opening(g)['title']
        assert 'Opposite wings' in coach.wings(g)
        assert 'h4' in coach.wings(g)
        from strategy import comparison,passed,opponent_plan
        assert opponent_plan(g,[])['recent']=='g6 · Bg7 · O-O · Nc6'
        attack=tempo.Game(e)
        for m in 'e2e4 e7e5 g1f3 g8f6'.split(): attack.play(m)
        info=opponent_plan(attack,[(0,['b1c3','f8c5']),(0,['d2d3','f8c5'])])
        assert info['recent']=='e5 · Nf6' and 'e4' in info['now']
        assert '2 of 2' in info['evidence']
        assert 'No single plan' in opponent_plan(attack,[])['plan']
        original=g.moves.copy()
        review=comparison(g)
        assert original==g.moves
        for key in ['original','improved']:
            replay=tempo.Game(e)
            for move in original[:review['index']]:
                replay.play(move)
            assert replay.pos['board']==review['board']
            for item in review[key]:
                replay.play(item['move'])
                assert replay.pos['board']==item['board']
        assert passed({'a5':'P','b4':'p','c5':'P','d6':'p'},'w')==['a5']
        gambit=tempo.Game(e)
        for m in 'e2e4 e7e5 f2f4 e5f4'.split():gambit.play(m)
        assert coach.lesson(gambit)['opening']['title']=='King’s Gambit Accepted'
        with patch('coach.ranked',return_value=[(100,['e4e5']),(-120,['h2h4'])]):
            assert coach.opponent(g,'300')=='e4e5'
        board=dict.fromkeys(tempo.squares,'.')
        board.update(d5='N',c7='q',f6='r')
        assert set(coach.threats(board,'d5')[0])=={'c7','f6'}
        board.update(b5='B',c6='n',e8='k')
        assert coach.threats(board,'b5')[1]==[('c6','e8')]
    finally:
        e.close()


if __name__=='__main__':
    test_coach()
    print('Coach tests passed')
