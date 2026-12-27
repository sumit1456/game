"""Five-game history, ownership, report evidence and local replay."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import web
from tempo import Engine


def test_history():
    engine=Engine()
    old=web.FILE
    try:
        with TemporaryDirectory() as folder:
            web.FILE=Path(folder)/'game.json'
            s=web.Session(engine)
            def act(op,value=None):
                return s.action(dict(op=op,value=value,fen=s.game.pos['fen']))
            assert not act('history')['games']
            assert 'error' in act('patterns')
            act('move','e2e4')
            act('side','b')
            act('move','e7e5')
            assert s.recent()[0]['mine']==[0,1]
            act('undo')
            assert s.recent()[0]['mine']==[0]
            act('new')
            for i in range(6):
                act('side','b' if i%2==0 else 'w')
                act('level',str(300+i*100))
                for m in 'e2e4 e7e5 d1h5 b8c6 f1c4 g8f6 h5f7'.split():
                    s.game.play(m)
                act('level',s.level)
                if i<5:
                    act('new')
            s=web.Session(engine)
            entries=s.recent()
            assert len(entries)==5 and [e['level'] for e in entries]==['800','700','600','500','400']
            assert json.loads(web.FILE.read_text())['pgn']==entries[0]['pgn']
            assert all(e['pgn'].endswith('Qxf7# 1-0\n') for e in entries)
            start=s.game.pos['fen']
            reply=act('patterns')
            while 'report' not in reply:
                assert 'error' not in reply
                reply=s.action(dict(op='patterns',id=reply['id'],done=reply['done']))
            report=reply['report']
            assert report['overall']['moves']==18
            assert report['phases']['Opening']['moves']==18
            assert report['phases']['Endgame']['accuracy'] is None
            assert report['tactics']['playedMotifs']['Mate']==3
            assert report['tactics']['allowed']['Mate']==2
            assert any(p['theme']=='Allowed mate' and p['games']==2 for p in report['patterns'])
            for event in report['events']:
                assert event['i'] in entries[event['game']]['mine']
            assert s.game.pos['fen']==start
            result=s.action(dict(op='analyze',pgn=entries[1]['pgn']))
            assert result['players'][1]=='You'
            assert s.action(dict(op='scan',id=result['id'],index=5))['rows'][0]['grade']=='Allows mate'
            act('new')
            assert s.recent()==entries
            act('generate','Endgame')
            act('move',s.game.pos['legal'][0])
            assert s.recent()==entries
            assert web.Session(engine).recent()==entries
    finally:
        web.FILE=old
        engine.close()


if __name__=='__main__':
    test_history()
    print('History, patterns and saved replay passed')
