"""SQLite storage for the Tempo desktop and browser session."""
from contextlib import contextmanager
import json
import re
import sqlite3


class Store:
    def __init__(self, legacy):
        self.path=legacy.with_name('tempo.sqlite3')
        if not self.path.exists():
            self.path.touch(mode=0o600, exist_ok=True)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            version=db.execute('PRAGMA user_version').fetchone()[0]
            if version==0:
                self._create(db)
                self._import(db,legacy)
                db.execute('PRAGMA user_version=2')
            elif version==1:
                self._create_history(db)
                # Old position 1 was newest. Insert oldest first to preserve order.
                db.execute('''INSERT INTO game_history(date,color,opening,level,result,plies,pgn,human_plies)
                              SELECT date,color,opening,level,result,plies,pgn,human_plies
                              FROM recent_games ORDER BY position DESC''')
                db.execute('DROP TABLE recent_games')
                db.execute('PRAGMA user_version=2')
            elif version not in (2,3,4,5):
                raise ValueError('Unsupported Tempo database version. Open with a newer Tempo.')

            if version<3:
                db.execute('ALTER TABLE game_history ADD COLUMN import_key TEXT')
                db.execute('ALTER TABLE game_history ADD COLUMN opponent TEXT')
                db.execute('ALTER TABLE game_history ADD COLUMN played_at TEXT')
                db.execute('CREATE UNIQUE INDEX unique_import ON game_history(import_key) WHERE import_key IS NOT NULL')
                db.execute('PRAGMA user_version=3')
            if version<4:
                # ID 0 is the active local game. Its labels follow it into history.
                db.execute('''CREATE TABLE IF NOT EXISTS collections(
                    id INTEGER PRIMARY KEY, title TEXT NOT NULL UNIQUE COLLATE NOCASE)''')
                db.execute('''CREATE TABLE IF NOT EXISTS game_titles(
                    game_id INTEGER PRIMARY KEY, title TEXT NOT NULL)''')
                db.execute('''CREATE TABLE IF NOT EXISTS game_collections(
                    game_id INTEGER NOT NULL, collection_id INTEGER NOT NULL REFERENCES collections(id),
                    PRIMARY KEY(game_id,collection_id)) WITHOUT ROWID''')
                db.execute('PRAGMA user_version=4')

            if version<5:
                self._study_schema(db)
                if db.execute('PRAGMA foreign_key_check').fetchone():
                    raise ValueError('Inconsistent game links. Database upgrade rolled back.')
                db.execute('PRAGMA user_version=5')

    @staticmethod
    def _study_schema(db):
        # ID 0 is reserved for the live board. Only archived IDs require a history row.
        for name,fields,columns in (
                ('game_titles','game_id INTEGER PRIMARY KEY, title TEXT NOT NULL','game_id,title'),
                ('game_collections','game_id INTEGER NOT NULL, collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE','game_id,collection_id')):
            db.execute(f'ALTER TABLE {name} RENAME TO old_{name}')
            pk=', PRIMARY KEY(game_id,collection_id)' if name=='game_collections' else ''
            db.execute(f'''CREATE TABLE {name}({fields},
                history_id INTEGER GENERATED ALWAYS AS (NULLIF(game_id,0)) VIRTUAL
                REFERENCES game_history(id) ON DELETE CASCADE {pk})''')
            db.execute(f'INSERT INTO {name}({columns}) SELECT {columns} FROM old_{name}')
            db.execute(f'DROP TABLE old_{name}')
            db.execute(f'CREATE INDEX {name}_history ON {name}(history_id)')
        db.execute('CREATE INDEX collection_games ON game_collections(collection_id,game_id)')
        db.execute('CREATE TABLE IF NOT EXISTS study_data (id TEXT PRIMARY KEY, value TEXT)')
        db.execute('CREATE TABLE IF NOT EXISTS master_notes (id TEXT PRIMARY KEY, answer TEXT)')
        db.execute('CREATE TABLE IF NOT EXISTS roadmap_cache(id TEXT PRIMARY KEY, value BLOB NOT NULL)')
        db.execute("INSERT OR REPLACE INTO roadmap_cache SELECT id,value FROM study_data WHERE id GLOB 'roadmap:*' ORDER BY rowid")
        # Old automatic downloads were never user saves.
        db.execute("DELETE FROM study_data WHERE id GLOB 'roadmap:*' OR id GLOB 'academy:puzzle:*'")
        db.execute('CREATE TABLE IF NOT EXISTS study_players(player TEXT PRIMARY KEY NOT NULL)')
        db.execute('CREATE TABLE IF NOT EXISTS study_games(player TEXT, moves TEXT, game TEXT, PRIMARY KEY(player,moves)) WITHOUT ROWID')
        db.execute('ALTER TABLE study_games RENAME TO old_study_games')
        db.execute('INSERT OR IGNORE INTO study_players SELECT DISTINCT player FROM old_study_games')
        db.execute('''CREATE TABLE study_games(
            player TEXT NOT NULL REFERENCES study_players(player) ON DELETE CASCADE,
            moves TEXT NOT NULL, game TEXT NOT NULL, PRIMARY KEY(player,moves)) WITHOUT ROWID''')
        db.execute('INSERT INTO study_games SELECT * FROM old_study_games')
        db.execute('DROP TABLE old_study_games')
        db.execute('''CREATE TABLE IF NOT EXISTS saved_puzzles(
            id TEXT NOT NULL PRIMARY KEY CHECK(length(id)=5), rating INTEGER NOT NULL,
            pgn TEXT NOT NULL, solution TEXT NOT NULL, saved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)''')
        db.execute('''CREATE TABLE IF NOT EXISTS puzzle_themes(
            puzzle_id TEXT NOT NULL REFERENCES saved_puzzles(id) ON DELETE CASCADE,
            theme TEXT NOT NULL, PRIMARY KEY(puzzle_id,theme)) WITHOUT ROWID''')
        db.execute('CREATE INDEX IF NOT EXISTS puzzles_by_theme ON puzzle_themes(theme,puzzle_id)')
        db.execute('''CREATE TABLE IF NOT EXISTS review_games(
            id INTEGER PRIMARY KEY, history_id INTEGER REFERENCES game_history(id) ON DELETE RESTRICT,
            snapshot TEXT, opening TEXT NOT NULL, CHECK((history_id IS NULL) != (snapshot IS NULL)))''')
        db.execute('''CREATE TABLE IF NOT EXISTS review_positions(
            position INTEGER PRIMARY KEY, game_id INTEGER NOT NULL REFERENCES review_games(id) ON DELETE CASCADE,
            evidence TEXT NOT NULL)''')
        db.execute('CREATE INDEX IF NOT EXISTS review_by_game ON review_positions(game_id)')
        previous=db.execute("SELECT value FROM study_data WHERE id='review'").fetchone()
        if previous:
            Store.replace_review(db,json.loads(previous[0]))
            db.execute("DELETE FROM study_data WHERE id='review'")

    @staticmethod
    def replace_review(db,items):
        db.execute('DELETE FROM review_games')
        ids={}
        for rank,item in enumerate(items):
            pgn=item['pgn']
            if pgn not in ids:
                ref=db.execute('SELECT id FROM game_history WHERE pgn=? LIMIT 1',(pgn,)).fetchone()
                ids[pgn]=db.execute('INSERT INTO review_games(history_id,snapshot,opening) VALUES (?,?,?)',
                    (ref[0] if ref else None,None if ref else pgn,item.get('opening',''))).lastrowid
            db.execute('INSERT INTO review_positions VALUES (?,?,?)',(rank,ids[pgn],json.dumps(item['row'])))

    def review(self):
        with self.connect() as db:
            rows=db.execute('''SELECT COALESCE(h.pgn,g.snapshot),g.opening,p.evidence
                FROM review_positions p JOIN review_games g ON g.id=p.game_id
                LEFT JOIN game_history h ON h.id=g.history_id ORDER BY p.position''')
            return [dict(pgn=pgn,opening=opening,row=json.loads(evidence)) for pgn,opening,evidence in rows]

    def save_puzzle(self,raw):
        p=raw['puzzle']
        with self.connect() as db:
            db.execute('INSERT INTO saved_puzzles(id,rating,pgn,solution) VALUES (?,?,?,?) ON CONFLICT(id) DO NOTHING',
                       (p['id'],int(p['rating']),raw['game']['pgn'],' '.join(p['solution'])))
            db.executemany('INSERT OR IGNORE INTO puzzle_themes VALUES (?,?)',((p['id'],t) for t in p['themes']))

    def saved_puzzles(self,pid=None):
        with self.connect() as db:
            rows=db.execute('''SELECT p.id,p.rating,group_concat(t.theme),p.pgn,p.solution
                FROM saved_puzzles p JOIN puzzle_themes t ON p.id=t.puzzle_id
                WHERE ? IS NULL OR p.id=? GROUP BY p.id ORDER BY p.saved_at DESC,p.rowid DESC''',(pid,pid))
            if pid is None:
                return [dict(id=r[0],rating=r[1],themes=r[2].split(',')) for r in rows]
            for key,rating,themes,pgn,line in rows:
                return dict(game=dict(pgn=pgn),puzzle=dict(id=key,rating=rating,themes=themes.split(','),solution=line.split()))
            raise ValueError('Saved puzzle not found.')

    @contextmanager
    def connect(self):
        # The GTK launcher starts the session and serves HTTP on separate threads.
        db=sqlite3.connect(self.path,timeout=5)
        db.row_factory=sqlite3.Row
        try:
            db.execute('PRAGMA foreign_keys=ON')
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def _create(db):
        db.execute("""CREATE TABLE sessions(
            slot TEXT PRIMARY KEY, side TEXT NOT NULL CHECK(side IN ('w','b')),
            started TEXT NOT NULL, level TEXT NOT NULL, note TEXT NOT NULL,
            resigned TEXT, finished_as TEXT, fen TEXT, pgn TEXT, setup TEXT,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        db.execute("""CREATE TABLE moves(
            slot TEXT REFERENCES sessions(slot) ON DELETE CASCADE,
            ply INTEGER NOT NULL, uci TEXT NOT NULL, human INTEGER CHECK(human IN (0,1)),
            PRIMARY KEY(slot,ply))""")
        Store._create_history(db)
        db.execute("""CREATE TABLE active_session(
            id INTEGER PRIMARY KEY CHECK(id=1), phase TEXT REFERENCES sessions(slot))""")
        db.execute('INSERT INTO active_session VALUES(1,NULL)')
        db.execute("""CREATE TABLE solved_puzzles(
            phase TEXT NOT NULL CHECK(phase IN ('opening','middlegame','endgame')),
            puzzle_id TEXT NOT NULL, recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(phase,puzzle_id))""")

    def _import(self,db,legacy):
        if legacy.exists():
            data=json.loads(legacy.read_text())
            self._session(db,'regular',data)
            self._archive(db,reversed(data.get('archive',[])))
        drills=legacy.with_name('.tempo-drills.json')
        if drills.exists():
            saved=json.loads(drills.read_text())
            for phase,record in saved['slots'].items():
                self._session(db,phase,record)
            if saved.get('active') in saved['slots']:
                db.execute('UPDATE active_session SET phase=?',(saved['active'],))

    @staticmethod
    def _session(db,slot,record):
        finished=record.get('finished_as')
        side=record.get('side','w')
        db.execute("""INSERT INTO sessions(slot,side,started,level,note,resigned,finished_as,fen,pgn,setup)
                      VALUES(?,?,?,?,?,?,?,?,?,?)
                      ON CONFLICT(slot) DO UPDATE SET side=excluded.side,started=excluded.started,
                      level=excluded.level,note=excluded.note,resigned=excluded.resigned,
                      finished_as=excluded.finished_as,fen=excluded.fen,pgn=excluded.pgn,
                      setup=excluded.setup,updated_at=CURRENT_TIMESTAMP""",
                   (slot,side,record.get('started','????.??.??'),record['level'],record['note'],
                    record.get('resigned'),json.dumps(finished),record.get('fen'),record.get('pgn'),
                    json.dumps(record['setup']) if 'setup' in record else None))
        owners=record.get('owners',[])
        player=finished[0] if finished else side
        def human(i):
            if slot=='regular':
                return owners[i] if i<len(owners) else i%2==(player=='b')
        db.execute('DELETE FROM moves WHERE slot=?',(slot,))
        db.executemany('INSERT INTO moves(slot,ply,uci,human) VALUES(?,?,?,?)',
                       ((slot,i,m,human(i)) for i,m in enumerate(record['moves'])))

    @staticmethod
    def _create_history(db):
        db.execute("""CREATE TABLE game_history(
            id INTEGER PRIMARY KEY,
            date TEXT NOT NULL, color TEXT NOT NULL, opening TEXT NOT NULL,
            level TEXT NOT NULL, result TEXT NOT NULL, plies INTEGER NOT NULL,
            pgn TEXT NOT NULL, human_plies TEXT NOT NULL)""")

    @staticmethod
    def _archive(db,entries):
        db.executemany("""INSERT INTO game_history(date,color,opening,level,result,plies,pgn,human_plies)
                          VALUES(?,?,?,?,?,?,?,?)""",
                       ((e['date'],e['color'],e['opening'],e['level'],e['result'],e['plies'],
                         e['pgn'],json.dumps(e['mine'])) for e in entries))

    @staticmethod
    def _name(value,optional=False):
        if not isinstance(value,str) or len(value.strip())>80 or (not optional and not value.strip()):
            raise ValueError('Use a title between 1 and 80 characters.')
        return ' '.join(value.split())

    def create_collection(self,title):
        title=self._name(title)
        if title.casefold() in ('all games','local games','online games','offline','imported pgns'):
            raise ValueError('Choose a different collection name.')
        with self.connect() as db:
            row=db.execute('INSERT OR IGNORE INTO collections(title) VALUES (?)',(title,))
            if not row.rowcount:raise ValueError('That collection already exists.')
            return row.lastrowid

    @staticmethod
    def _validate_collection(db,cid):
        if (type(cid)!=int or not 0<cid<2**63 or
                not db.execute('SELECT 1 FROM collections WHERE id=?',(cid,)).fetchone()):
            raise ValueError('Choose an existing collection.')

    def organize(self,game_id,title,collections):
        if type(game_id)!=int or not 0<=game_id<2**63 or not isinstance(collections,list):
            raise ValueError('Select a saved game.')
        title=self._name(title,True)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if game_id and not db.execute('SELECT 1 FROM game_history WHERE id=?',(game_id,)).fetchone():
                raise ValueError('Game not found.')
            for cid in collections:self._validate_collection(db,cid)
            db.execute('DELETE FROM game_collections WHERE game_id=?',(game_id,))
            db.executemany('INSERT OR IGNORE INTO game_collections VALUES (?,?)',((game_id,c) for c in collections))
            db.execute('DELETE FROM game_titles WHERE game_id=?',(game_id,))
            if title:db.execute('INSERT INTO game_titles VALUES (?,?)',(game_id,title))

    def library_info(self,active):
        with self.connect() as db:
            total,online=db.execute('SELECT count(*),count(import_key) FROM game_history').fetchone()
            total+=int(active)
            counts=dict(all=total,offline=total-online,online=online)
            collections=[]
            for row in db.execute('''SELECT c.id,c.title,count(g.game_id) AS amount FROM collections c
                                   LEFT JOIN game_collections g ON g.collection_id=c.id AND (g.game_id>0 OR ?)
                                   GROUP BY c.id ORDER BY c.title COLLATE NOCASE''',(int(active),)):
                collections.append(dict(id=row['id'],title=row['title']))
                counts['collection:'+str(row['id'])]=row['amount']
            return dict(counts=counts,collections=collections)

    def active_in(self,source):
        if source in ('offline','all'):return True
        if source=='online':return False
        with self.connect() as db:
            cid=self._collection_id(db,source)
            return bool(db.execute('SELECT 1 FROM game_collections WHERE game_id=0 AND collection_id=?',(cid,)).fetchone())

    @staticmethod
    def _collection_id(db,source):
        if not isinstance(source,str) or not re.fullmatch(r'collection:[0-9]{1,19}',source):
            raise ValueError('Choose a valid game source.')
        cid=int(source.split(':')[1])
        Store._validate_collection(db,cid)
        return cid

    @staticmethod
    def _details(db,entries):
        labels={r[0]:r[1] for r in db.execute('SELECT game_id,title FROM game_titles')}
        groups={}
        for game_id,cid in db.execute('SELECT game_id,collection_id FROM game_collections'):
            groups.setdefault(game_id,[]).append(cid)
        for entry in entries:
            gid=entry['gameId']
            entry.update(title=labels.get(gid,''),collections=groups.get(gid,[]))

    def save_import(self,game,collection=None,title=''):
        title=self._name(title,True)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if collection is not None:self._validate_collection(db,collection)
            existing=db.execute('SELECT id,color FROM game_history WHERE import_key=?',(game['import_key'],)).fetchone()
            if existing:
                if existing['color']!=game['color']:
                    raise ValueError('Already saved as '+existing['color']+'. No duplicate added.')
                gid=existing['id']
            else:
                gid=db.execute("""INSERT INTO game_history(date,color,opening,level,result,plies,pgn,human_plies,
                              import_key,opponent,played_at) VALUES (:date,:color,:opening,:level,:result,
                              :plies,:pgn,:human_plies,:import_key,:opponent,:played_at)""",
                           dict(game,human_plies=json.dumps(game['mine']))).lastrowid
            if title:
                db.execute('INSERT OR IGNORE INTO game_titles VALUES (?,?)',(gid,title))
            linked=False
            if collection is not None:
                linked=bool(db.execute('INSERT OR IGNORE INTO game_collections VALUES (?,?)',(gid,collection)).rowcount)
            return dict(added=existing is None,linked=linked,gameId=gid)

    @staticmethod
    def _history(db,limit,source='all',details=False):
        entries=[]
        where={'all':'','offline':' WHERE import_key IS NULL','online':' WHERE import_key IS NOT NULL'}.get(source) if isinstance(source,str) else None
        args=[]
        if where is None:
            args.append(Store._collection_id(db,source))
            where=' WHERE id IN (SELECT game_id FROM game_collections WHERE collection_id=?)'
        order='played_at DESC,id DESC' if source=='online' else 'id DESC'
        for row in db.execute('SELECT * FROM game_history'+where+' ORDER BY '+order+' LIMIT ?',(*args,limit)):
            entry={k:row[k] for k in ('date','color','opening','level','result','plies','pgn')}
            entry['mine']=json.loads(row['human_plies'])
            if row['import_key']:
                entry.update(source='online',opponent=row['opponent'])
            if details:entry['gameId']=row['id']
            entries.append(entry)
        return entries

    def history(self,limit=-1,source='all',details=False,current=None):
        with self.connect() as db:
            rows=self._history(db,limit,source,details)
            if current:
                if details:current['gameId']=0
                rows.insert(0,current)
            if details:self._details(db,rows)
            return rows

    def load(self):
        with self.connect() as db:
            db.execute('BEGIN')
            records={}
            for row in db.execute('SELECT * FROM sessions'):
                slot=row['slot']
                data={k:row[k] for k in ('level','side','started','note','resigned')}
                data['finished_as']=json.loads(row['finished_as'])
                moves=db.execute('SELECT uci,human FROM moves WHERE slot=? ORDER BY ply',(slot,)).fetchall()
                data['moves']=[m['uci'] for m in moves]
                if slot=='regular':
                    data.update(owners=[bool(m['human']) for m in moves],fen=row['fen'],pgn=row['pgn'])
                else:
                    data['setup']=json.loads(row['setup'])
                records[slot]=data
            current=records.pop('regular',None)
            if current is not None:
                # Only mirror five PGNs in the legacy chat snapshot.
                current['archive']=self._history(db,5,'offline')
            active=db.execute('SELECT phase FROM active_session').fetchone()[0]
            return current,records,active

    def save_game(self,record,new_game=False):
        with self.connect() as db:
            self._session(db,'regular',record)
            if new_game:
                self._archive(db,record['archive'][:1])
                gid=db.execute('SELECT last_insert_rowid()').fetchone()[0]
                db.execute('UPDATE game_titles SET game_id=? WHERE game_id=0',(gid,))
                db.execute('UPDATE game_collections SET game_id=? WHERE game_id=0',(gid,))
            elif not record['moves']:
                db.execute('DELETE FROM game_titles WHERE game_id=0')
                db.execute('DELETE FROM game_collections WHERE game_id=0')

    def save_practice(self,active,record):
        with self.connect() as db:
            if active:
                self._session(db,active,record)
            db.execute('UPDATE active_session SET phase=?',(active,))

    def sync_puzzles(self,phase,ids):
        if (phase not in ('opening','middlegame','endgame') or not isinstance(ids,list)
                or any(not isinstance(i,str) or not re.fullmatch('[a-zA-Z0-9]{5}',i) for i in ids)):
            raise ValueError('Invalid puzzle progress')
        with self.connect() as db:
            db.executemany('INSERT OR IGNORE INTO solved_puzzles(phase,puzzle_id) VALUES(?,?)',
                           ((phase,i) for i in ids))
            return db.execute('SELECT count(*) FROM solved_puzzles WHERE phase=?',(phase,)).fetchone()[0]
