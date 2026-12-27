"""Unlimited game retention, migration order, custom review sizes and cancellation."""
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import web
from tempo import Engine


def test_archive():
    old=web.FILE
    engine=Engine()
    try:
        with TemporaryDirectory() as folder:
            web.FILE=Path(folder)/'game.json'
            s=web.Session(engine)
            def act(op,**options):
                return s.action(dict(op=op,fen=s.game.pos['fen'],**options))
            for i in range(13):
                act('level',value=str(300+i%11*100))
                # Repeated PGNs still represent separate games.
                act('move',value='e2e4')
                act('resign')
                if i<12:
                    act('new')
            s=web.Session(engine)
            all_games=act('history')['games']
            assert len(all_games)==13 and len(s.store.history())==12
            assert all_games[0]['level']=='400' and all_games[-1]['level']=='300'
            for limit,count in [(5,5),(10,10),('all',13),(7,7),(1,1),(50,13)]:
                data=act('patterns',limit=limit)
                assert data['entries']==all_games[:count]
                while 'report' not in data:
                    data=act('patterns',id=data['id'],done=data['done'])
                assert data['count']==count and len(data['report']['games'])==count
                assert data['report']['overall']['moves']==count
            for bad in (True,0,-2,2.5,'7',None,2**64):
                assert 'error' in act('patterns',limit=bad)
            aborted=act('patterns',limit='all')
            act('patterns',limit=1)
            assert 'error' in act('patterns',id=aborted['id'],done=aborted['done'])
            act('new')
            act('new')
            assert s.store.history()==all_games
            assert len(json.loads(web.FILE.read_text())['archive'])==5
            # Simulate the previous schema in a disposable database.
            with sqlite3.connect(s.store.path) as db:
                db.execute('''CREATE TABLE recent_games AS SELECT 14-id AS position,
                              date,color,opening,level,result,plies,pgn,human_plies
                              FROM game_history WHERE id>8''')
                db.execute('DROP TABLE game_history')
                db.execute('PRAGMA user_version=1')
            s=web.Session(engine)
            assert s.store.history()==all_games[:5]
            assert web.Session(engine).store.history()==all_games[:5]
            act('move',value='d2d4')
            act('new')
            assert s.store.history()[1:]==all_games[:5]
    finally:
        web.FILE=old
        engine.close()


if __name__=='__main__':
    test_archive()
    print('Archive, migration and range tests passed')
