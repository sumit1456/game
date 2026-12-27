"""Validate explicitly saved online games using the analyzer's main-line parser."""
import hashlib
import json
import re

from analyzer import load_game
from coach import opening


def parse_import(engine,pgn,side):
    if side not in ('w','b'):
        raise ValueError('Choose the color you played.')
    if not isinstance(pgn,str) or not pgn.strip():
        raise ValueError('Paste a game first.')
    pgn=pgn.strip().lstrip('\ufeff').strip()
    headers=re.findall(r'^\s*\[(\w+)\s+"(.*?)"\s*\]',pgn,re.M)
    tags=dict(headers)
    if any(sum(key==name for key,_ in headers)>1 for name in ('Event','White','Black','Result')):
        raise ValueError('Paste one game at a time.')
    if 'FEN' in tags or tags.get('SetUp')=='1' or tags.get('Variant','Standard').lower() not in ('standard','chess'):
        raise ValueError('Save a standard chess game from the starting position.')
    if tags.get('Site')=='Local' and tags.get('Event','').startswith('Tempo'):
        raise ValueError('Tempo games are already saved under Offline.')
    game,players=load_game(engine,pgn,None)
    mine=list(range(int(side=='b'),len(game.moves),2))
    if not mine:
        raise ValueError('There are no moves by your selected color.')
    result=tags.get('Result','*')
    if result=='½-½':result='1/2-1/2'
    if result not in ('1-0','0-1','1/2-1/2','*'):
        raise ValueError('Invalid PGN result.')
    ending=re.search(r'(?:^|\s)(1-0|0-1|1/2-1/2|½-½|\*)\s*$',pgn)
    if ending:
        final=ending[1].replace('½-½','1/2-1/2')
        if result!='*' and final not in (result,'*'):
            raise ValueError('The result header and final score disagree.')
        if result=='*':result=final
    date=tags.get('Date',tags.get('UTCDate','????.??.??'))
    if not re.fullmatch(r'[0-9?]{4}\.[0-9?]{2}\.[0-9?]{2}',date):
        date='????.??.??'
    time=tags.get('UTCTime',tags.get('EndTime',tags.get('StartTime','')))[:8]
    if not re.fullmatch(r'\d\d:\d\d:\d\d',time):time=''
    # Stable site IDs survive formatting, added annotations and URL query strings.
    links=tags.get('Link','')+' '+tags.get('Site','')
    chess=re.search(r'chess\.com/(?:game/(?:live/|daily/)?|live/game/)(\d+)',links,re.I)
    lichess=re.search(r'lichess\.org/([a-zA-Z0-9]{8})(?:[a-zA-Z0-9]{4})?(?=[/?#\s]|$)',links)
    if chess:
        identity=['chess.com',chess[1]]
    elif lichess:
        identity=['lichess.org',lichess[1]]
    else:
        identity=[date,time,[p.casefold() for p in players],game.moves]
    key=hashlib.sha256(json.dumps(identity).encode()).hexdigest()
    return dict(pgn=pgn,date=date,color='Black' if side=='b' else 'White',mine=mine,
                level='online',plies=len(game.moves),result=result if result!='*' else 'Unfinished',
                opening=opening(game)['title'],opponent=players[int(side=='w')],
                import_key=key,played_at=date.replace('?','0')+' '+time)
