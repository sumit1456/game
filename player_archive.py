"""PGN Mentor player directory and opt-in study downloads. No database writes here."""
from collections import Counter
from io import BytesIO
import json
import re
import time
from types import SimpleNamespace
import unicodedata
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zipfile import ZipFile

from analyzer import load_game
from history_review import motifs
from strategy import game_phase
from tempo import Engine, root

DIRECTORY=json.loads((root/'player_index.json').read_text())
cooldown=0


def player_label(player):
    if player in DIRECTORY:
        return DIRECTORY[player]
    if re.fullmatch(r'@[a-z0-9_-]{2,30}',player):
        return player
    raise ValueError('Choose a player from the archive or enter a Lichess username.')


def download(player,count):
    global cooldown
    player_label(player)
    lichess=player.startswith('@')
    if lichess:
        if time.monotonic()<cooldown:
            raise ValueError('Lichess rate limit. Wait a minute before retrying.')
        url=f'https://lichess.org/api/games/user/{player[1:]}?max={count}'
    else:
        url=f'https://www.pgnmentor.com/players/{player}.zip'
    headers={'User-Agent':'TempoChess/1.0 (personal study)'}
    if lichess: headers['Accept']='application/x-chess-pgn'
    try:
        with urlopen(Request(url,headers=headers),timeout=30) as result:
            raw=result.read(8000001)
    except HTTPError as error:
        if error.code==429 and lichess:
            cooldown=time.monotonic()+60
            raise ValueError('Lichess rate limit. Try again in a minute.')
        if error.code==404 and lichess:
            raise ValueError('Lichess returned no export. Check the username or try a different player.')
        raise ValueError(f'The game archive returned HTTP {error.code}. Try again later.')
    if len(raw)>8000000:raise ValueError('Archive too large to preview.')
    if not lichess:
        with ZipFile(BytesIO(raw)) as archive:
            item=next(f for f in archive.infolist() if f.filename.lower().endswith('.pgn'))
            if item.file_size>30000000:raise ValueError('Archive too large to preview.')
            raw=archive.read(item)
    try:return raw.decode('utf-8-sig')
    except UnicodeDecodeError:return raw.decode('latin1')


def fold(text):
    return ''.join(c for c in unicodedata.normalize('NFKD',text.casefold()) if c.isalnum())


def records(text,player,count,engine):
    lichess=player.startswith('@')
    entries=[]
    frequency=Counter()
    for n,pgn in enumerate(re.split(r'(?m)(?=^\[Event ")',text)):
        if not pgn.startswith('[Event ') or len(pgn)>50000:continue
        tags=dict(re.findall(r'^\[(\w+) "([^"\r\n]*)"\]',pgn,re.M))
        if ('FEN' in tags or tags.get('Variant','Standard') not in ('Standard','Chess')
                or tags.get('Result') not in ('1-0','0-1','1/2-1/2')):continue
        names=[fold(tags.get(k,'')) for k in ('White','Black')]
        if not all(names):continue
        frequency.update(names)
        date=tags.get('Date','????.??.??')
        entries.append(((date.replace('?','0'),tags.get('UTCTime',''),-n if lichess else n),names,tags,pgn))
    # Dedicated PGN Mentor files may use several spellings and initials over time.
    # Identify the recurring participant, avoiding surname-only collisions.
    games=[]
    seen=set()
    for _,names,tags,pgn in sorted(entries,reverse=True)[:count*5]:
        if lichess:
            target=fold(player)
            if target not in names:continue
            side=names.index(target)
        else:
            scores=[(frequency[x],int(x in fold(DIRECTORY[player]) or x.startswith(fold(player)))) for x in names]
            if scores[0]==scores[1]:continue
            side=int(scores[1]>scores[0])
        try:g,players=load_game(engine,re.sub(r'\{[^}]*\}',' ',pgn),None)
        except ValueError:continue
        key=tuple(g.moves)
        if len(key)<2 or key in seen:continue
        seen.add(key)
        labels={}
        for i in range(side,len(g.moves),2):
            before,after=g.history[i:i+2]
            move=g.moves[i]
            phase=game_phase(SimpleNamespace(pos=before,moves=g.moves[:i]))
            items=[phase]+sorted(motifs(before,after,move))
            if after['check']:items.append('Check')
            if before['board'][move[2:4]]!='.':items.append('Capture')
            if before['board'][move[:2]].lower()=='p':items.append('Pawn')
            labels[str(i)]=items
        games.append(dict(players=players,date=tags.get('Date','????.??.??'),event=tags['Event'][:160],
                          eco=tags.get('ECO','')[:10],result=tags['Result'],moves=g.moves,
                          side=side,start=g.labels[:2],tags=labels,featured=False,
                          source='Lichess account' if lichess else 'PGN Mentor'))
        if len(games)==count:break
    return games


def fetch(player,count):
    text=download(player,count)
    engine=Engine()
    try:
        games=records(text,player,count,engine)
    finally:
        engine.close()
    if not games:raise ValueError('No replayable standard games found for this player.')
    return games
