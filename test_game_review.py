"""Single-game review uses the active scan, without altering other training sessions."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json

import game_review
from tempo import Engine
from test_review_coach import seed
import web


def review_fixture(session):
    first=session.action(dict(op='analyze',pgn='1.e4 e5 2.Qh5 Nc6 3.Bc4 Nf6 4.Qxf7#'))
    rid=first['id']
    params=dict(op='gameReview',id=rid)
    assert 'error' in session.action(params)
    session.action(dict(op='scan',id=rid,index=5))
    report=session.action(params)
    assert report['result']=='White wins by checkmate' and 'percentage points' in report['summary']
    assert report['keys']==sorted(set(report['keys'])) and 5 in report['keys']
    assert report['moves'][5]['category']=='Blunder' and 'mate' in report['moves'][5]['coach']
    assert report['moves'][0]['category']=='Book'
    assert report['sides'][0]['phases']['Endgame'] is None
    assert report['sides'][1]['rating'] is None
    for n,side in enumerate(report['sides']):
        assert sum(side['counts'].values())==len(report['moves'][n::2])
    assert report['opening']['record']['losses']==6
    assert 'error' in session.action(dict(params,retry=-1))
    puzzle=session.action(dict(params,retry=5))
    assert puzzle['black'] and puzzle['board']==first['game']['moves'][4]['board']
    def play(p,move):
        return session.action(dict(params,branch=p['branch'],move=move))
    assert 'error' in play(puzzle,'reply')
    bad=play(puzzle,'g8f6')
    assert bad['replyDue']
    assert play(bad,'reply')['result']=='White wins by checkmate'
    best=play(puzzle,puzzle['steps'][0]['move'])
    assert best['grade']=='Best' and best['replyDue']
    assert play(best,'reply')['steps']
    detail=session.action(dict(op='detail',id=rid,index=5,previewOnly=True))
    assert detail['best'][0]['move']==puzzle['steps'][0]['move']
    assert session.action(params)==report
    other=session.action(dict(op='analyze',pgn='d4 d5 0-1'))
    assert session.action(dict(params,id=other['id']))['result']=='Black wins'
    assert 'error' in session.action(params)
    return dict(report=report,game=first['game'],detail=detail,puzzle=puzzle)


def review_data():
    engine=Engine()
    try:
        with TemporaryDirectory() as d,patch.object(web,'FILE',Path(d)/'s.json'):
            session=web.Session(engine)
            seed(session)
            session.game.play('d2d4')
            live=session.game.pos['fen']
            fixture=review_fixture(session)
            assert session.game.pos['fen']==live
            m=dict(grade='Best',loss=0,error=False,forced=False)
            assert game_review.classify(m,False,True,False,False)=='Brilliant'
            assert game_review.classify(m,False,False,True,False)=='Great'
            assert game_review.classify(m,False,False,False,True)=='Tricky'
            assert game_review.classify(dict(m,forced=True),False,True,True,False)=='Best'
            assert game_review.player_stats([dict(m,accuracy=90,phase='Opening',category='Best')]*8)['rating']==2200
            return fixture
    finally:engine.close()


def test_game_review():
    review_data()


if __name__=='__main__':
    test_game_review()
    print('Single-game report, book history, retry branches and session isolation passed')
