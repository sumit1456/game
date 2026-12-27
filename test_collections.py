"""User collections preserve the source, move ownership and a single copy of each PGN."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from test_online import PGN
from tempo import Engine
import web


def test_collections():
    engine=Engine()
    try:
        with TemporaryDirectory() as folder,patch.object(web,'FILE',Path(folder)/'session.json'):
            session=web.Session(engine)
            def act(op,**kwargs):
                return session.action(dict(op=op,**kwargs))
            def history(source='all'):
                return act('history',source=source,details=True)
            def local(op,value=None):
                act(op,fen=session.game.pos['fen'],value=value)
            local('move','e2e4')
            cid=act('createCollection',title='Tactics')['id']
            source=f'collection:{cid}'
            other=act('createCollection',title='Black')['id']
            assert 'error' in act('createCollection',title='tactics')
            assert 'error' in act('createCollection',title='   ')
            assert not history(source)['games']
            assert act('organizeGame',gameId=0,fen=session.game.pos['fen'],title='Test local',collections=[cid])['saved']
            assert history(source)['games'][0]['title']=='Test local'
            session=web.Session(engine)
            local('reply')
            local('new')
            local('move','d2d4')
            saved=history(source)['games']
            assert len(saved)==1 and saved[0]['gameId']>0 and saved[0]['title']=='Test local'
            assert history('offline')['games'][0]['title']==''
            def add(day,collection):
                return act('savePGN',pgn=PGN.format(day=day),side='b',collection=collection,title='Online game')
            assert 'error' in add(1,9999)
            assert not history('online')['games']
            assert add(1,other)['added']
            assert add(1,cid)['linked']
            assert not add(1,cid)['linked']
            assert add(2,None)['added']
            assert history()['counts']=={'online':2,'offline':2,'all':4,source:2,f'collection:{other}':1}
            session=web.Session(engine)
            online=history(source)['games'][0]
            assert online['title']=='Online game' and set(online['collections'])=={cid,other}
            assert online['source']=='online' and online['mine']==[1,3,5]
            result=act('patterns',source=source,limit='all')
            assert len(result['entries'])==2 and result['entries'][0]['pgn']==online['pgn']
            while 'report' not in result:
                result=act('patterns',id=result['id'],done=result['done'])
            assert result['report']['overall']['moves']==4
            assert act('organizeGame',gameId=online['gameId'],title='Renamed',collections=[other])['saved']
            assert len(history(source)['games'])==1 and history()['counts']['all']==4
            assert history(f'collection:{other}')['games'][0]['title']=='Renamed'
            assert 'error' in act('patterns',source='collection:9999')
            with session.store.connect() as db:
                assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    finally:
        engine.close()


if __name__=='__main__':
    test_collections()
    print('User collections passed')
