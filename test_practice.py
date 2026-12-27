import tempfile
from pathlib import Path
import random

import practice
import web
from tempo import Engine, Game


def test_practice():
    regular=web.FILE
    e=Engine()
    try:
        random.seed(28)
        for prefix in practice.OPENINGS.values():
            game=Game(e)
            for m in prefix.split():
                game.play(m)
        for layout,goal in practice.ENDINGS.values():
            for layout in [layout,'/'.join(r[::-1] for r in layout.split('/'))]:
                g=Game(practice.PositionEngine(e,layout+' w - - 0 1'))
                assert not g.result() and not g.pos['check'] and g.pos['legal']
                assert not any(g.pos['board'][m[2:4]]=='k' for m in g.pos['legal'])
        with tempfile.TemporaryDirectory() as tmp:
            web.FILE=Path(tmp)/'live.json'
            session=web.Session(e)
            def send(op,value=None):
                return session.action(dict(fen=session.game.pos['fen'],op=op,value=value))
            send('move','e2e4')
            regular_state=send('reply')
            saved=web.FILE.read_bytes()
            slots={}
            for phase in practice.PHASES:
                start=send('generate',phase)
                assert start['practice']['phase']==phase
                assert not start['moves'] and start['legal'] and not start['result']
                assert send('lesson')['lesson']['phase']==phase
                m=send('hint')['hint']
                assert m in start['legal']
                send('move',m)
                after=send('reply')
                assert after['moves'][0]==m
                assert send('review')['board']==start['board']
                a=send('analyze')
                assert a['total']==2
                assert session.action(dict(op='detail',id=a['id'],index=0))['board']==start['board']
                assert send('undo')['fen']==start['fen']
                send('move',m)
                assert send('retry')['fen']==start['fen']
                send('move',m)
                slots[phase]=send('reply')['fen']
                assert web.Session(e).state()['fen']==slots[phase]
            session=web.Session(e)
            for phase,fen in slots.items():
                assert send('resume',phase)['fen']==fen
                old=session.game.practice
                assert send('generate',phase)['practice']['fen']!=old['fen']
            assert send('regular')['fen']==regular_state['fen']
            assert web.Session(e).state()['fen']==regular_state['fen']
            assert web.FILE.read_bytes()==saved
            for phase,topic in [('Opening','King’s Gambit Accepted'),('Middlegame','King’s Gambit Accepted'),('Endgame','Rook activity')]:
                exercise=session.action(dict(fen=session.game.pos['fen'],op='generate',value=phase,topic=topic))
                assert exercise['practice']['title']==topic
                assert send('lesson')['lesson']['phase']==phase
            assert web.FILE.read_bytes()==saved
    finally:
        web.FILE=regular
        e.close()


if __name__=='__main__':
    test_practice()
    print('All practice phases, saves, coaching and analysis passed')
