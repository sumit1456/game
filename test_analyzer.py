"""Regression checks using short chess positions, independent of the saved game."""
from analyzer import Analysis, load_game
from tempo import Engine, Game
from web import Session


def test_analysis():
    engine=Engine()
    try:
        g=Game(engine)
        g.play('e2e4')
        pgn='''[White "Player 1"]
[Black "Player 2"]

1.e4 {comment} e5 2.Qh5 (2.Nf3 Nc6 (2...d6)) Nc6 3.Bc4 $1 Nf6?? 4.Qxf7# 1-0'''
        a=Analysis(engine,pgn,g)
        assert a.players==['Player 1','Player 2']
        assert a.batch(0)['total']==7
        a.batch(5)
        assert a.rows[5]['grade']=='Allows mate'
        assert a.rows[6]['best']=='Qxf7#'
        assert a.rows[6]['after']==100000
        assert a.detail(5)['response'][1]['label']=='Qxf7#'
        assert a.detail(5)['best'][0]['label']==a.rows[5]['best']
        assert a.detail(6)['best'][0]['why'].startswith('Checkmate')
        assert a.batch(0)['rows']==a.rows[:5]
        assert g.moves==['e2e4']
        for bad in ('1. e5','[FEN "invalid"]\n1. e4','1.e4 (1.d4'):
            try:
                load_game(engine,bad,g)
                raise AssertionError(bad)
            except ValueError:
                pass
        session=object.__new__(Session)
        session.engine=engine
        session.game=g
        result=session.action({'op':'analyze'})
        assert result['total']==1
        assert result['game']['moves'][0]['board']==g.pos['board']
        assert result['game']['start']==g.history[0]['board']
        assert 'error' in session.action({'op':'detail','id':'bad','index':0})
        assert session.action({'op':'detail','id':result['id'],'index':0})['played'][0]['move']=='e2e4'
        # White misses the mate. The real d3 must remain independent of Qxf7#.
        data=session.action(dict(op='analyze',pgn='1.e4 e5 2.Qh5 Nc6 3.Bc4 Nf6 4.d3 g6 5.Qe2 Bg7'))
        game=data['game']
        assert len(game['moves'])==10 and len(data['rows'])==5
        assert game['moves'][6]['move']=='d2d3'
        session.action(dict(op='scan',index=5,id=data['id']))
        branch=session.action(dict(op='detail',index=5,id=data['id'],previewOnly=True))
        assert branch['board']==game['moves'][4]['board']
        assert branch['best'][0]['move']!='g8f6'
        assert branch['response'][0]['board']==game['moves'][5]['board']
        assert branch['response'][1]['label']=='Qxf7#'
        following=session.action(dict(op='detail',index=6,id=data['id'],previewOnly=True))
        assert following['best'][0]['label']=='Qxf7#'
        assert following['response'][0]['board']==game['moves'][6]['board']
        assert game['moves'][6]['board']['d3']=='P'
        assert g.moves==['e2e4']
    finally:
        engine.close()


if __name__=='__main__':
    test_analysis()
    print('Analysis tests passed')
