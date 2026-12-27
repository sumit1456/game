"""Search, preview isolation, saved players and duplicate handling."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import player_archive as archive
import tempo
import web


def test_players():
    engine=tempo.Engine()
    try:
        with TemporaryDirectory() as tmp,patch.object(web,'FILE',Path(tmp)/'test.json'):
            s=web.Session(engine)
            def request(task,**kw):
                return s.action(dict(op='study',task=task,**kw))
            def count():
                with s.store.connect() as db:
                    return db.execute('SELECT count(*) FROM study_games').fetchone()[0]
            menu=request('players')
            assert 'Anand' in menu['directory'] and menu['counts']['Carlsen']>=30
            assert request('position',name='Carlsen',index=0)['players']
            assert count()==0
            text='''[Event "Example"]
[White "Anand,V"]
[Black "Other"]
[Date "2023.02.01"]
[Result "1-0"]

1.e4 e5 2.Nf3 1-0

[Event "Example"]
[White "Third"]
[Black "Anand,V"]
[Date "2023.02.02"]
[Result "0-1"]

1.d4 d5 2.c4 0-1'''
            games=archive.records(text,'Anand',5,engine)
            assert [g['side'] for g in games]==[1,0]
            assert archive.records(text,'@other',5,engine)[0]['side']==1
            assert 'error' in request('fetchPlayer',player='../unknown',count=5)
            with patch.object(archive,'fetch',return_value=games):
                d=request('fetchPlayer',player='Anand',count=5)
                s.study.download.job.join(2)
                preview=request('fetchPlayer',token=d['pending'])['name']
            assert request('answer',name=preview,limit=2,index=0)['side']=='b'
            assert count()==0
            assert request('savePlayer',name=preview,index=1)['added']==1
            assert request('savePlayer',name=preview)['added']==1
            assert request('savePlayer',name=preview)['added']==0
            assert count()==2
            s=web.Session(engine)
            assert request('players')['counts']['Anand']==2
            assert request('position',name='Anand',index=0,limit=2)['side']=='b'
            assert 'error' in request('position',name=preview,index=0,limit=2)
            assert not s.game.moves
    finally:
        engine.close()


if __name__=='__main__':
    test_players()
    print('Player import and persistence checks passed')
