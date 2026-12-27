"""SQLite migrations, ownership, rollback, relaunch and browser progress."""
import json
import sqlite3
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

from storage import Store
import tempo
import web


def test_storage():
    old=web.FILE
    engine=tempo.Engine()
    try:
        with TemporaryDirectory() as folder:
            web.FILE=Path(folder)/'.web-game.json'
            g=tempo.Game(engine)
            g.play('e2e4')
            record=dict(side='w',level='700',note='saved',started='2026.12.26',
                        moves=g.moves,owners=[True],fen=g.pos['fen'],pgn=web.export_pgn(g,'700'),
                        archive=[web.snapshot(g,'700',[True])])
            web.FILE.write_text(json.dumps(record))
            drill=dict(phase='Endgame',title='Rook checkmate',goal='Mate',
                       fen='8/8/3k4/8/8/5K2/8/R7 w - - 0 1',labels=[])
            slot=dict(setup=drill,side='w',level='900',moves=[],note='Mate')
            previous=web.FILE.with_name('.tempo-drills.json')
            previous.write_text(json.dumps(dict(slots={'Endgame':slot},active='Endgame')))
            s=web.Session(engine)
            assert s.game.practice==drill
            assert s.regular.pos['fen']==g.pos['fen']
            assert s.archive==record['archive']
            web.FILE.unlink()
            previous.unlink()
            s=web.Session(engine)
            assert s.game.practice==drill and s.owners==[True]
            s.action(dict(op='regular',fen=s.game.pos['fen']))
            def sync(ids):
                return s.action(dict(op='puzzleProgress',phase='opening',ids=ids))['count']
            with ThreadPoolExecutor(max_workers=1) as pool:
                assert pool.submit(sync,['abc12','abc12','12345']).result()==2
                assert pool.submit(sync,['abc12']).result()==2
                assert pool.submit(s.action,dict(op='reply',fen=s.game.pos['fen'])).result()['moves'][0]=='e2e4'
            before=s.game.pos['fen']
            with patch.object(s.store,'save_game',side_effect=sqlite3.OperationalError('disk full')):
                try:
                    s.action(dict(op='undo',fen=before))
                    raise AssertionError('Failed commit should be reported')
                except sqlite3.OperationalError:
                    pass
            assert s.game.pos['fen']==before and s.game is s.regular
            saved=s.store.load()
            assert saved[0]['owners']==[True,False]
            assert saved[0]['fen']==s.game.pos['fen']
            bad=dict(saved[0],moves=['a2a3'],archive=[dict(s.archive[0],pgn=None)])
            try:
                s.store.save_game(bad,new_game=True)
                raise AssertionError('Invalid save should fail')
            except sqlite3.IntegrityError:
                pass
            assert s.store.load()==saved
            web.FILE.write_text('invalid old snapshot')
            s=web.Session(engine)
            assert s.game.pos['fen']==saved[0]['fen'] and sync([])==2
            assert s.store.sync_puzzles('endgame',[])==0
            with s.store.connect() as db:
                assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
                assert not db.execute('PRAGMA foreign_key_check').fetchall()
                assert db.execute('PRAGMA user_version').fetchone()[0]==5
                for stmt in ["INSERT INTO game_titles VALUES(987654,'orphan')",
                             "INSERT INTO puzzle_themes VALUES('12345','fork')",
                             "INSERT INTO review_positions VALUES(1,987654,'{}')",
                             "INSERT INTO study_games VALUES('unknown','e2e4','{}')"]:
                    try:
                        db.execute(stmt)
                        raise AssertionError('Unexpected orphan row')
                    except sqlite3.IntegrityError:
                        pass
                db.execute("INSERT INTO game_titles VALUES(0,'Active')")
                db.execute("INSERT INTO game_titles VALUES(1,'Archived')")
                db.execute("INSERT INTO collections VALUES(1,'Examples')")
                db.execute("INSERT INTO game_collections VALUES(1,1)")
                db.execute('DELETE FROM game_history WHERE id=1')
                assert db.execute('SELECT game_id FROM game_titles').fetchall()[0][0]==0
                assert not db.execute('SELECT * FROM game_collections').fetchall()
        with TemporaryDirectory() as folder:
            legacy=Path(folder)/'old.json'
            legacy.write_text('broken')
            try:
                Store(legacy)
                raise AssertionError('Invalid JSON should not be discarded')
            except json.JSONDecodeError:
                pass
            legacy.write_text(json.dumps(record))
            assert Store(legacy).load()[0]['moves']==['e2e4']
    finally:
        web.FILE=old
        engine.close()


if __name__=='__main__':
    test_storage()
    print('SQLite migration, rollback and persistence passed')
