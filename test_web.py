import io
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
import web
from tempo import Engine


class Request:
    def __init__(self, data):
        self.output = io.BytesIO()
        self.data = data

    def makefile(self, mode, *_):
        return io.BytesIO(self.data)

    def sendall(self, data):
        self.output.write(data)


def test_web():
    files = web.FILE,web.WEB_REPLY
    engine = Engine()
    try:
        with tempfile.TemporaryDirectory() as d:
            web.FILE = Path(d)/'game.json'
            web.WEB_REPLY = Path(d)/'reply.json'
            server = SimpleNamespace(session=web.Session(engine))

            def request(path, action=None, expected=200):
                method = 'POST' if action else 'GET'
                body = json.dumps(action).encode() if action else b''
                header = (f'{method} {path} HTTP/1.1\r\nHost: {web.HOST}\r\n'
                          f'Origin: http://{web.HOST}\r\nContent-Type: application/json\r\n'
                          f'Content-Length: {len(body)}\r\n\r\n')
                req = Request(header.encode()+body)
                web.Handler(req,('127.0.0.1',1234),server)
                status, reply = req.output.getvalue().split(b'\r\n\r\n',1)
                assert int(status.split()[1]) == expected
                return json.loads(reply) if path in ('/play','/state') else reply

            def act(op,value=None,expected=200):
                return request('/play',dict(op=op,value=value,fen=server.session.game.pos['fen']),expected)

            assert b'Tempo' in request('/')
            assert b'studyQuery' in request('/study?lesson=push')
            assert b'practicePage' in request('/puzzles')
            assert b'studyMatches' in request('/study.js')
            assert request('/play',dict(op='study',task='curriculum',page='test'))['themes']['advancedPawn']
            assert request('/play',dict(op='closePage',page='test'))['closed']
            assert not server.session.pages
            assert request('/state')['level']=='700'
            act('move','e2e5',409)
            for level in web.LEVELS:
                act('level',level)
                assert act('hint')['hint'] in server.session.game.pos['legal']
                p = act('move','e2e4')
                if level=='chat':
                    assert act('reply')['moves']==['e2e4']
                    web.WEB_REPLY.write_text(json.dumps(dict(moves=['e2e4'],move='e7e5',note='Center')))
                after = act('reply')
                assert after['moves'][1] in p['legal']
                assert web.Session(engine).state()==after
                assert act('undo')['moves']==[]
            assert act('new')['level']=='chat'
    finally:
        engine.close()
        web.FILE,web.WEB_REPLY=files


if __name__=='__main__':
    test_web()
    print('Web tests passed')
