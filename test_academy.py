"""Exercise each offline study line using the same API as the board."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import academy
import tempo
import web


def test_academy():
    engine=tempo.Engine()
    try:
        with TemporaryDirectory() as tmp, patch.object(web,'FILE',Path(tmp)/'test.json'):
            s=web.Session(engine)
            def call(task,**data):
                return s.action(dict(op='study',task=task,**data))
            s.game.play('e2e4')
            fen=s.game.pos['fen']
            lessons=call('curriculum')['lessons']
            assert lessons[0]['group']=='Calculation'
            assert not call('curriculum')['recommendations']
            assert 'error' in call('lesson',key='no-such-lesson')
            for lesson in lessons:
                key=lesson['key']
                p=call('lesson',key=key)
                frames=p['frames']
                assert len(frames)>=2
                for f,n in zip(frames,frames[1:]):
                    assert n['last'] in f['legal'] and n['turn']!=f['turn']
                if key=='forced':
                    assert len(frames[1]['legal'])==1
                if key in ('forced','smother','deflect','depth'):
                    assert 'checkmate' in p['result']
                if not p['result']:
                    params=dict(token=p['token'],offset=len(frames)-2,moves=[frames[-1]['last']])
                    continuation=call('continueLesson',**params)
                    assert continuation['played']['board']==frames[-1]['board']
                    assert continuation['final']['turn']==frames[0]['turn'] or continuation['result']
                    assert s.game.pos['fen']==fen
            for key,side in [('italian','w'),('caro','b')]:
                p=call('lesson',key=key)
                frames=p['frames']
                def play(**kw):
                    return call('playLesson',token=p['token'],**kw)
                start=play(offset=0)
                assert not start['replied'] and start['final']['turn']==side
                reply=play(game=start['game'],move=frames[1]['last'])
                assert reply['replied'] and reply['played']['turn']!=side
                assert reply['final']['turn']==side
                assert 'error' in play(game=start['game'],move=frames[1]['last'])
                again=play(game=reply['game'],move=reply['final']['legal'][0])
                assert again['replied'] and again['final']['turn']==side
                first=play(offset=0,auto=False,move=frames[1]['last'])
                assert not first['replied'] and first['final']['turn']!=side
                alternative=next(m for m in first['final']['legal'] if m!=frames[2]['last'])
                second=play(game=first['game'],move=alternative,auto=False)
                assert second['final']['turn']==side and second['final']['last']==alternative and not second['replied']
                undo=play(game=second['game'],undo=True,auto=False)
                assert undo['final']['board']==frames[1]['board']
                resume=play(game=undo['game'],resume=True,auto=True)
                assert resume['replied'] and resume['final']['turn']==side
                assert 'error' in play(game=undo['game'],move=alternative,auto=False)
                assert s.game.pos['fen']==fen
                for offset in (1,2,3):
                    position=play(offset=offset)
                    assert position['played']['board']==frames[offset]['board']
                    assert position['replied']==bool(offset%2)
                    assert position['final']['turn']==side
                assert s.game.pos['fen']==fen
            assert 'error' in call('continueLesson',token='stale',offset=0,moves=['a1a2'])
            assert 'error' in call('continueLesson',token=p['token'],offset=0,moves=['e1e1'])
            events=[dict(row=dict(game=i,context='Pawn move',phase='Opening'),opening='Caro-Kann') for i in [0,0,1]]
            assert not academy.catalog(events[:2])['recommendations']
            assert {x['key']:x['games'] for x in academy.catalog(events)['recommendations']}=={'push':2,'caro':2}
    finally:
        engine.close()


if __name__=='__main__':
    test_academy()
    print('Study curriculum, legal lines, personal recommendations and play-on passed')
