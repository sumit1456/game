"""Imported PGNs stay separate from the live game and are scored from the chosen side."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from tempo import Engine
import web

PGN='''[Event "Live Chess"]
[Site "Chess.com"]
[Date "2026.12.{day:02d}"]
[White "WhiteUser"]
[Black "BlackUser"]
[Result "1-0"]
[Link "https://www.chess.com/game/live/{day}?move=2"]

1. e4 {{ [%clk 0:10:00] }} e5 2. Qh5 Nc6 3. Bc4 Nf6 4. Qxf7# 1-0'''


def test_online():
    engine=Engine()
    try:
        with TemporaryDirectory() as folder,patch.object(web,'FILE',Path(folder)/'game.json'):
            s=web.Session(engine)
            def save(pgn,side='b'):
                return s.action(dict(op='savePGN',pgn=pgn,side=side))
            s.action(dict(op='move',value='e2e4',fen=s.game.pos['fen']))
            start=s.state()
            assert 'error' in save('1. e4 e5 2. e6')
            assert 'error' in save(PGN.format(day=1),'')
            assert 'error' in save(start['pgn'])
            assert 'error' in save(PGN.format(day=1)+ '\n'+PGN.format(day=2))
            assert not s.recent('all','online')
            for n in (1,5,6,2,3,4):
                assert save(PGN.format(day=n))['added']
            assert not save(PGN.format(day=1).replace('?move=2',''))['added']
            assert 'error' in save(PGN.format(day=1),'w')
            assert s.state()==start
            s=web.Session(engine)
            assert s.state()==start
            assert len(s.recent('all','offline'))==1
            assert len(s.recent('all','online'))==6
            assert len(s.recent('all'))==7
            online=s.recent(5,'online')
            assert [int(x['date'][-2:]) for x in online]==[6,5,4,3,2]
            assert all(x['mine']==[1,3,5] and x['opponent']=='WhiteUser' for x in online)
            result=s.action(dict(op='patterns',source='online',limit=5))
            assert result['entries']==online
            while 'report' not in result:
                result=s.action(dict(op='patterns',id=result['id'],done=result['done']))
            assert result['report']['overall']['moves']==15
            assert all(m['i']%2 for m in result['report']['events'])
            assert s.action(dict(op='reviewCoach',id=result['id'],mode='puzzles'))['puzzles']
            s.action(dict(op='new',fen=s.game.pos['fen']))
            assert len(s.recent('all','offline'))==1 and len(s.recent('all','online'))==6
            assert 'BlackUser' not in web.FILE.read_text()
            with s.store.connect() as db:
                assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    finally:
        engine.close()


if __name__=='__main__':
    test_online()
    print('Imported PGN storage and source-specific reviews passed')
