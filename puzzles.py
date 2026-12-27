"""Anonymous Lichess practice with a small CC0 starter pack from lichess.org.
Only the requested theme and difficulty leave Tempo. No results are submitted.
"""
import json
import random
import re
import time
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from analyzer import load_game
from coach import describe
from tempo import notation

PACK=json.loads(Path(__file__).with_name('puzzle_pack.json').read_text())
DIFFICULTIES=('easiest','easier','normal','harder','hardest')


def position(g):
    return dict(board=g.pos['board'],check=g.pos['check'],legal=g.pos['legal'],
                side=g.pos['fen'].split()[1],last=g.moves[-1],label=g.labels[-1])


def puzzle_line(engine,data,phase):
    p=data['puzzle']
    moves=p['solution']
    pgn=data['game']['pgn']
    if (not re.fullmatch(r'[a-zA-Z0-9]{5}',p['id']) or phase not in p['themes']
            or not isinstance(moves,list) or len(moves)%2!=1 or len(moves)>31
            or not isinstance(pgn,str) or '[' in pgn or len(pgn)>6000):
        raise ValueError('Unusable puzzle')
    # The game's SAN ends with the opponent's setup move. Replay it once.
    # The solution begins with the player's first move, unlike the CSV format.
    g,_=load_game(engine,pgn,None)
    return g,moves,p


def prepare(engine,data,phase):
    g,moves,p=puzzle_line(engine,data,phase)
    root=g.moves.copy()
    states=[position(g)]
    for move in moves:
        prev=g.pos
        g.play(move)
        states.append(dict(**position(g),why=describe(prev,g.pos,move)))
    return dict(id=p['id'],rating=int(p['rating']),themes=p['themes'],
                phase=phase,states=states),root


class Puzzles:
    def __init__(self,engine):
        self.engine=engine
        self.until=0
        self.bags={}
        self.current=None

    def online(self,phase,difficulty):
        if time.monotonic()<self.until:
            raise ValueError('Lichess is cooling down.')
        url=f'https://lichess.org/api/puzzle/next?angle={phase}&difficulty={difficulty}'
        request=Request(url,headers={'User-Agent':'TempoChess/1.0 (local puzzle practice)',
                                     'Accept':'application/json'})
        try:
            with urlopen(request,timeout=6) as response:
                return json.loads(response.read(65536))
        except HTTPError as exc:
            if exc.code==429:
                retry=exc.headers.get('Retry-After','')
                self.until=time.monotonic()+max(60,int(retry) if retry.isdigit() else 60)
            exc.close()
            raise

    def new(self,phase,difficulty,source):
        if phase not in PACK or difficulty not in DIFFICULTIES or source not in ('online','offline'):
            raise ValueError('Unknown puzzle selection')
        notice=''
        result=None
        if source=='online':
            try:
                data=self.online(phase,difficulty)
                result=prepare(self.engine,data,phase)
                self.raw=data
            except (ValueError,OSError,HTTPException,KeyError,IndexError,TypeError):
                notice=('Lichess requested a pause. Using the offline pack.' if self.until>time.monotonic()
                        else 'Could not load a live puzzle. Using the offline pack.')
        if result is None:
            source='offline'
            bag=self.bags.setdefault(phase,[])
            if not bag:
                bag.extend(PACK[phase])
                random.shuffle(bag)
                if self.current and bag[-1]['puzzle']['id']==self.current['id']:
                    bag.reverse()
            result=prepare(self.engine,bag.pop(),phase)
        self.current,self.root=result
        return dict(**self.current,source=source,notice=notice)

    def alternative(self,puzzle_id,index,move):
        # Another immediate mate is always a valid solution.
        p=self.current
        if (not p or p['id']!=puzzle_id or type(index)!=int or index%2 or not 0<=index<len(p['states'])-1
                or move not in p['states'][index]['legal']):
            raise ValueError('Puzzle changed')
        prefix=self.root+[s['last'] for s in p['states'][1:index+1]]
        after=self.engine.inspect(prefix+[move])
        if not after['legal'] and after['check']:
            return dict(mate=dict(board=after['board'],legal=[],check=True,last=move,
                                  label=notation(p['states'][index],move)+'#',
                                  side=after['fen'].split()[1],why='Checkmate. You found another winning move.'))
        return dict(mate=None)
