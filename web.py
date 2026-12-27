"""Local Tempo board. Start with python3 web.py."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import base64
import hmac
import os
from pathlib import Path
import json
import sqlite3
from storage import Store
from study import Study, save_review
from coach import opponent, lesson
import tempo
import practice
from game_pgn import export_pgn
from history_review import snapshot, Series

ON_RENDER = os.getenv('RENDER') == 'true'
if ON_RENDER:
    BIND = ('0.0.0.0', int(os.environ['PORT']))
    HOST = os.environ['RENDER_EXTERNAL_HOSTNAME']
    ORIGIN = 'https://' + HOST
    password = os.environ.get('TEMPO_PASSWORD')
    if not password:
        raise RuntimeError('Set TEMPO_PASSWORD on Render before starting Tempo.')
    AUTH = b'Basic ' + base64.b64encode(('tempo:' + password).encode())
else:
    BIND = ('127.0.0.1', 8765)
    HOST = '127.0.0.1:8765'
    ORIGIN = 'http://' + HOST
    AUTH = None
DATA_DIR = Path(os.getenv('TEMPO_DATA_DIR', tempo.root))
PRACTICE = range(300, 1301, 100)
LEVELS = tuple(map(str, [*PRACTICE, 1320, *range(1400, 3101, 100), 3190])) + ('chat',)
FILE = DATA_DIR / '.web-game.json'
WEB_REPLY = DATA_DIR / ".web-reply.json"


def metadata(g):
    return dict(side=g.side, started=g.started, resigned=g.resigned, finished_as=g.finished_as)


def restore_metadata(g, data):
    g.side=data.get('side','w')
    g.started=data.get('started','????.??.??')
    g.resigned=data.get('resigned')
    g.finished_as=data.get('finished_as')


class Session:
    def __init__(self, engine):
        self.engine = engine
        self.level = '700'
        self.game = tempo.Game(engine)
        self.archive=[]
        self.owners=[]
        self.reviews={}
        self.store=Store(FILE)
        self.study=Study(self.store,engine)
        self.pages={}
        data,self.slots,active=self.store.load()
        if data is not None:
            self.level = data['level']
            for move in data['moves']:
                self.game.play(move)
            restore_metadata(self.game,data)
            self.game.note = data['note']
            self.archive=data.get('archive',[])[:5]
            side=self.game.finished_as[0] if self.game.finished_as else self.game.side
            self.owners=data.get('owners',[i%2==(side=='b') for i in range(len(self.game.moves))])

        self.regular = self.game
        self.regular_level = self.level
        if active:
            self.resume(active)

    def resume(self, phase):
        slot=self.slots[phase]
        g=practice.restore(self.engine,slot['setup'])
        for move in slot['moves']:
            g.play(move)
        g.note=slot['note']
        restore_metadata(g,slot)
        self.game=g
        self.level=slot['level']

    def save_drills(self):
        g=self.game
        setup=getattr(g,'practice',None)
        active=setup['phase'] if setup else None
        if active:
            self.slots[active]=dict(**metadata(g),setup=setup,moves=g.moves.copy(),level=self.level,note=g.note)
        self.store.save_practice(active,self.slots.get(active))

    def state(self):
        g = self.game
        return dict(**g.pos, style=self.study.style, side=g.side, resigned=g.resigned, pgn=export_pgn(g,self.level), coachVersion=2, practice=getattr(g,'practice',None),
                    slots=list(self.slots),topics=dict(openings=list(practice.OPENINGS),endings=list(practice.ENDINGS)), moves=g.moves, labels=g.labels, result=g.result(),
                    note=g.note, level=self.level, version=self.engine.version, levels=list(LEVELS))

    def recent(self,limit=5,source='all',details=False):
        level=self.level if self.game is self.regular else self.regular_level
        current=snapshot(self.regular,level,self.owners) if self.store.active_in(source) else None
        if limit!='all' and (type(limit)!=int or limit<1 or limit>2**63-1):
            raise ValueError('Choose a positive whole number of games.')
        count=-1 if limit=='all' else limit-int(current is not None)
        return self.store.history(count,source,details,current)

    def saved_analysis(self,entry,deep):
        from analyzer import Analysis
        key=(entry['pgn'],deep)
        if key not in self.reviews:
            if len(self.reviews)>=10:
                self.reviews.pop(next(iter(self.reviews)))
            level=self.level if self.game is self.regular else self.regular_level
            live=entry['pgn']==export_pgn(self.regular,level)
            self.reviews[key]=Analysis(self.engine,'' if live else entry['pgn'],self.regular,deep)
        return self.reviews[key]

    def action(self, data):
        if data.get('op') not in ('generate','resume','retry','regular','new','side',
                                  'resign','undo','level','move','reply'):
            return self._action(data)
        # A failed commit must leave the visible position and drill selection
        # matching the last transaction. Position records themselves are immutable.
        g=self.game
        saved_game=dict(vars(g),moves=g.moves.copy(),labels=g.labels.copy(),history=g.history.copy())
        saved_session=dict(vars(self),slots=self.slots.copy(),owners=self.owners.copy())
        try:
            return self._action(data)
        except sqlite3.Error:
            vars(g).clear()
            vars(g).update(saved_game)
            vars(self).update(saved_session)
            raise

    def _action(self, data):
        g = self.game
        study=getattr(self,'study',None)
        page=data.get('page')
        if page is not None and data.get('op') in ('study','puzzle','puzzleAlternative','closePage'):
            if not isinstance(page,str) or not 1<=len(page)<=64:return dict(error='Invalid page.')
            if data['op']=='closePage':
                self.pages.pop(page,None)
                return dict(closed=True)
            if page not in self.pages:
                if len(self.pages)>=24:self.pages.pop(next(iter(self.pages)))
                self.pages[page]=Study(self.store,self.engine)
            study=self.pages[page]
        if data.get('op')=='study':
            try:
                return study.handle(data)
            except (KeyError,IndexError,TypeError):
                return dict(error='Reload the study collection.')
            except ValueError as exc:
                return dict(error=str(exc))
        if data.get('op')=='puzzleProgress':
            return dict(count=self.store.sync_puzzles(data['phase'],data.get('ids',[])))
        if data.get('op') in ('puzzle','puzzleAlternative'):
            from puzzles import Puzzles
            if not hasattr(study,'puzzles'):
                study.puzzles=Puzzles(self.engine)
            if data['op']=='puzzle':
                reply=study.puzzles.new(data['phase'],data['difficulty'],data['source'])
                if reply['source']=='online':
                    study.remember(study.puzzles.raw,data['phase'],data['difficulty'])
                    reply['saved']=reply['id'] in {x['id'] for x in self.store.saved_puzzles()}
                return reply
            return study.puzzles.alternative(data['id'],data['index'],data['move'])
        if data.get('op') in ('analyze','scan','detail','gameReview','history','patterns','reviewCoach','savePGN','createCollection','organizeGame'):
            from analyzer import Analysis
            import secrets
            try:
                deep=data.get('deep') is True
                if data['op']=='reviewCoach':
                    if (not getattr(self,'review_coach',None) or data.get('id')!=self.series_id):
                        raise ValueError('Run the multi-game review again to refresh these positions.')
                    if 'token' in data:return self.review_coach.job.poll(data['token'])
                    if 'opening' in data:
                        return self.review_coach.opening_position(self.engine,data['opening'],data.get('variation'),data.get('side'))
                    if 'branch' in data:
                        return self.review_coach.training_move(data['branch'],data.get('move'),manual=data.get('manual') is True)
                    if 'position' in data:
                        return self.review_coach.training_puzzle(self,data['position'])
                    if 'puzzle' in data:return self.review_coach.puzzle(self,data['puzzle'])
                    return self.review_coach.start(data)
                if data['op']=='createCollection':
                    return dict(id=self.store.create_collection(data.get('title')))
                if data['op']=='organizeGame':
                    if data.get('gameId')==0 and (not self.regular.moves or data.get('fen')!=self.regular.pos['fen']):
                        raise ValueError('Current game changed. Refresh your library.')
                    self.store.organize(data.get('gameId'),data.get('title',''),data.get('collections'))
                    return dict(saved=True)
                if data['op']=='savePGN':
                    from online_pgn import parse_import
                    entry=parse_import(self.engine,data.get('pgn'),data.get('side'))
                    saved=self.store.save_import(entry,data.get('collection'),data.get('title',''))
                    return dict(**saved,color=entry['color'],opponent=entry['opponent'])
                if data['op']=='history':
                    source=data.get('source','all')
                    details=data.get('details') is True
                    games=self.recent(data.get('limit','all'),source,details)
                    info=self.store.library_info(bool(self.regular.moves)) if details else {}
                    if details and games and games[0]['gameId']==0:games[0]['fen']=self.regular.pos['fen']
                    return dict(games=games,active=bool(self.regular.moves) and self.store.active_in(source),**info)
                if data['op']=='patterns':
                    if 'id' not in data:
                        entries=self.recent(data.get('limit',5),data.get('source','all'),data.get('details') is True)
                        if not entries:
                            raise ValueError('No saved games for this source. Play a game or save an online PGN first.')
                        self.review_coach=None
                        self.series=Series(entries,deep,data.get('training') is True)
                        self.series_id=secrets.token_hex(12)
                    elif (not hasattr(self,'series') or data['id']!=self.series_id
                          or data.get('done')!=self.series.done or self.series.done>=self.series.total):
                        raise ValueError('Start the game review again.')
                    result=self.series.advance(self)
                    if 'report' in result:
                        from review_coach import ReviewCoach
                        if not self.series.training:
                            save_review(self.store,self.series)
                        self.review_coach=ReviewCoach(self.series,result['report'])
                        result['providers']=list(self.study.catalogs)
                    if 'id' not in data:
                        result['entries']=self.series.entries
                    return dict(id=self.series_id,**result)
                if data['op']=='analyze':
                    pgn=data.get('pgn','')
                    entry=None
                    if hasattr(self,'regular'):
                        if pgn:
                            entry=next((e for e in self.recent() if e['pgn']==pgn),None)
                        elif pgn=='' and g is self.regular:
                            entry=snapshot(g,self.level,self.owners)
                    self.analysis=self.saved_analysis(entry,deep) if entry else Analysis(self.engine,pgn,g,deep)
                    self.single_review=None
                    self.analysis_id=secrets.token_hex(12)
                    return dict(id=self.analysis_id, game=self.analysis.timeline(), **self.analysis.batch(0))
                if not hasattr(self,'analysis') or data.get('id')!=self.analysis_id:
                    raise ValueError('Another game was loaded. Start the analysis again.')
                if data['op']=='gameReview':
                    from game_review import GameReview
                    if self.single_review is None:
                        self.single_review=GameReview(self.analysis,self.store)
                    if 'branch' in data:
                        return self.single_review.training_move(data['branch'],data.get('move'),manual=data.get('manual') is True)
                    if 'retry' in data:return self.single_review.retry(data['retry'])
                    return self.single_review.report
                if data['op']=='scan':
                    return self.analysis.batch(data.get('index'))
                return self.analysis.detail(data.get('index'),preview_only=data.get('previewOnly') is True)
            except ValueError as err:
                return dict(error=str(err))
        if data.get('fen') != g.pos['fen']:
            raise ValueError('Position changed')
        op = data['op']
        mine = len(g.moves)%2 == (g.side=='b')
        manual=data.get('manual') is True and self.level!='chat'
        if manual and not mine and op in ('move','hint','lesson','traps'):
            mine=True
            if op!='move':
                from copy import copy
                g=copy(g)
                g.side='wb'[len(g.moves)%2]
        if op in ('generate','resume','retry','regular'):
            if not hasattr(g,'practice'):
                self.regular,self.regular_level=g,self.level
            phase=data.get('value')
            if op=='regular':
                self.game,self.level=self.regular,self.regular_level
            elif op=='retry':
                if not hasattr(g,'practice'):
                    raise ValueError('No training position')
                self.game=practice.restore(self.engine,g.practice)
            elif op=='resume':
                self.resume(phase)
            else:
                previous=self.slots.get(phase,{}).get('setup')
                try:
                    self.game=practice.generate(self.engine,phase,previous,data.get("topic"))
                except ValueError as exc:
                    return dict(self.state(),problem=str(exc))
                if self.level=='chat':
                    self.level='700'
            if op in ('generate','retry'):
                self.game.side=g.side
                if g.side=='b':
                    self.game.note='Playing as Black. Stockfish moves first.'
            self.save_drills()
            return self.state()
        if op=='style':
            self.study.set_style(data['value'])
            return self.state()
        if op=='traps' and mine and not g.result():
            from traps import scan
            return dict(trap=scan(g))
        if op == 'review':
            from strategy import comparison
            return comparison(g,data.get('value'))
        if hasattr(g,'practice') and (op=='new' or (op=='level' and data['value']=='chat')):
            raise ValueError('Return to the regular game first.')
        archive_previous=False
        if op == 'new':
            previous=snapshot(g,self.level,self.owners)
            if previous:
                archive_previous=True
                self.archive=[previous]+self.archive[:4]
            self.owners=[]
            self.game = tempo.Game(self.engine)
            self.game.side=g.side
            g=self.game
            if g.side=='b':
                g.note='Playing as Black. Stockfish moves first.'
        elif op=='side' and data['value'] in ('w','b'):
            g.side=data['value']
            if g.side=='b' and self.level=='chat':
                self.level='700'
            g.note='Playing as '+('Black' if g.side=='b' else 'White')+'.'
        elif op == 'resign' and g.moves and not g.result():
            g.resigned=g.side
            g.note=g.result()
        elif op == 'undo':
            g.undo(single=manual)
        elif op == 'level' and data['value'] in LEVELS and (g.side=='w' or data['value']!='chat'):
            self.level = data['value']
        elif op == 'move' and mine:
            g.play(data['value'], True)
        elif op == 'lesson' and mine and not g.result():
            return dict(self.state(), lesson=lesson(g,data.get('value')))
        elif op == 'hint' and mine and not g.result():
            m = g.engine.search(g.moves)[0]
            return dict(self.state(), hint=m, note=tempo.explain(g.pos, m))
        elif op == 'reply' and not mine and not g.result():
            if self.level == 'chat':
                if not WEB_REPLY.exists():
                    return self.state()
                answer = json.loads(WEB_REPLY.read_text())
                if answer['moves'] != g.moves:
                    return self.state()
                g.play(answer['move'])
                g.note = answer['note']

            else:
                g.play(opponent(g, self.level, self.study.style))
        else:
            raise ValueError('Invalid action')
        if g.result() and not g.finished_as:
            g.finished_as=(g.side,self.level)
        if hasattr(g,'practice'):
            self.save_drills()
            return self.state()
        self.regular,self.regular_level=g,self.level
        self.owners=self.owners[:len(g.moves)]
        while len(self.owners)<len(g.moves):
            i=len(self.owners)
            self.owners.append(op=='move' if i==len(g.moves)-1 and op in ('move','reply') else i%2==(g.side=='b'))
        record=dict(**metadata(g),archive=self.archive,owners=self.owners,pgn=export_pgn(g,self.level),
                    level=self.level,moves=g.moves,note=g.note,fen=g.pos['fen'])
        self.store.save_game(record,new_game=archive_previous)
        if op=='reply' and self.level=='chat':
            WEB_REPLY.unlink(missing_ok=True)
        # Retain the JSON snapshot for the existing tempo.py web-reply command.
        try:
            temp=FILE.with_suffix('.tmp')
            temp.write_text(json.dumps(record))
            temp.replace(FILE)
        except OSError as exc:
            print('Tempo saved to SQLite but could not refresh the chat snapshot:',exc)
        return self.state()


class Handler(BaseHTTPRequestHandler):
    def send(self, content, mime='application/json', code=200):
        self.send_response(code)
        self.send_header('Content-Type', mime+'; charset=utf-8')
        self.send_header('Content-Length', str(len(content)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Frame-Options', 'DENY')
        self.end_headers()
        self.wfile.write(content)

    def authorized(self):
        if self.headers.get('Host') != HOST:
            self.send_error(403)
            return False
        if AUTH and not hmac.compare_digest(self.headers.get('Authorization', '').encode(), AUTH):
            self.send_response(401)
            self.send_header('WWW-Authenticate', 'Basic realm="Tempo"')
            self.end_headers()
            return False
        return True

    def do_GET(self):
        if self.path == '/healthz':
            return self.send(b'{"ok":true}')
        if not self.authorized():
            return
        if self.path.split('?',1)[0] in ('/','/puzzles','/study'):
            self.send((tempo.root/'board.html').read_bytes(), 'text/html')
        elif self.path in ('/notices.js','/notices.css','/roadmap.js','/board-layout.js','/game-review.js','/game-review.css'):
            mime='text/css' if self.path.endswith('.css') else 'application/javascript'
            self.send((tempo.root/self.path[1:]).read_bytes(),mime)
        elif self.path == '/study.js':
            self.send((tempo.root/'study.js').read_bytes(), 'application/javascript')
        elif self.path == '/puzzles.js':
            self.send((tempo.root/'puzzles.js').read_bytes(), 'application/javascript')
        elif self.path in ('/analyze','/user','/roadmap'):
            self.send((tempo.root/'analyze.html').read_bytes(), 'text/html')
        elif self.path == '/state':
            self.send(json.dumps(self.server.session.state()).encode())
        else:
            self.send_error(404)

    def do_POST(self):
        if not self.authorized():
            return
        if (self.path != '/play' or self.headers.get('Origin') != ORIGIN or
                self.headers.get('Content-Type') != 'application/json'):
            return self.send_error(403)
        try:
            n = int(self.headers.get('Content-Length','0'))
            if not 0 < n <= 65536:
                raise ValueError()
            data = json.loads(self.rfile.read(n))
            if not isinstance(data, dict):
                raise ValueError()
            self.send(json.dumps(self.server.session.action(data)).encode())
        except sqlite3.Error:
            self.send(b'{"error":"Could not access the Tempo database."}',code=503)
        except (ValueError, KeyError, TypeError):
            self.send(json.dumps(self.server.session.state()).encode(), code=409)


if __name__ == '__main__':
    with HTTPServer(BIND,Handler) as server:
        engine = tempo.Engine()
        try:
            server.session = Session(engine)
            print('Tempo is ready at '+ORIGIN+'/',flush=True)
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            engine.close()
