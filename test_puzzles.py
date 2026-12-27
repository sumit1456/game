"""Local puzzle regressions. No Lichess requests are made by tests."""
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError

import puzzles
import tempo
import web


def test_puzzles():
    engine=tempo.Engine()
    old=web.FILE
    try:
        with TemporaryDirectory() as folder:
            web.FILE=Path(folder)/'test.json'
            s=web.Session(engine)
            s.action(dict(op='move',value='e2e4',fen=s.game.pos['fen']))
            save=web.FILE.read_bytes()
            snapshot=s.game.pos['fen']
            colors=set()
            for phase in puzzles.PACK:
                ids=set()
                for _ in range(3):
                    p=s.action(dict(op='puzzle',phase=phase,source='offline',difficulty='easiest'))
                    assert p['source']=='offline' and phase in p['themes']
                    ids.add(p['id'])
                    states=p['states']
                    colors.add(states[0]['side'])
                    assert len(states)%2==0
                    for i,frame in enumerate(states[1:]):
                        assert frame['side']!=states[i]['side'] and frame['last'] in states[i]['legal']
                    if any(t.startswith('mateIn') for t in p['themes']):
                        assert states[-1]['check'] and not states[-1]['legal']
                        ans=s.action(dict(op='puzzleAlternative',id=p['id'],index=len(states)-2,move=states[-1]['last']))
                        assert ans['mate']['board']==states[-1]['board']
                    wrong=next(m for m in states[0]['legal'] if m!=states[1]['last'])
                    ans=s.action(dict(op='puzzleAlternative',id=p['id'],index=0,move=wrong))
                    if ans['mate']:
                        assert ans['mate']['check'] and not ans['mate']['legal']
                assert len(ids)==3
            assert colors=={'w','b'}
            assert s.game.pos['fen']==snapshot and web.FILE.read_bytes()==save
            request=dict(op='puzzle',phase='opening',difficulty='easiest',source='online')
            with patch('puzzles.urlopen',return_value=io.BytesIO(json.dumps(puzzles.PACK['opening'][0]).encode())) as fetch:
                assert s.action(request)['source']=='online'
                assert fetch.call_args.args[0].full_url=='https://lichess.org/api/puzzle/next?angle=opening&difficulty=easiest'
            with patch('puzzles.urlopen',side_effect=HTTPError('url',429,'rate',{},None)) as fetch:
                assert s.action(request)['source']=='offline'
                assert s.action(request)['source']=='offline'
                assert fetch.call_count==1
            assert web.FILE.read_bytes()==save
    finally:
        web.FILE=old
        engine.close()


if __name__=='__main__':
    test_puzzles()
    print('Puzzle pack, online parsing, rate limits and isolation passed')
