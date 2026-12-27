"""Five-game coaching, data boundaries, puzzle legality and provider fallbacks."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json

from history_review import snapshot
import providers
import tempo
import web


def seed(s):
    g=tempo.Game(s.engine)
    for m in 'e2e4 e7e5 d1h5 b8c6 f1c4 g8f6 h5f7'.split():
        g.play(m)
    g.side='b'
    entry=snapshot(g,'700',[i%2==1 for i in range(7)])
    entry['pgn']='[Site "PrivateTestSite"]\n'+entry['pgn']
    with s.store.connect() as db:
        s.store._archive(db,[entry]*6)


def test_review_coach():
    engine=tempo.Engine()
    try:
        with TemporaryDirectory() as folder,patch.object(web,'FILE',Path(folder)/'session.json'):
            s=web.Session(engine)
            seed(s)
            result=s.action(dict(op='patterns',limit=5))
            while 'report' not in result:
                result=s.action(dict(op='patterns',id=result['id'],done=result['done']))
            key=result['id']
            def coach(**params):
                return s.action(dict(op='reviewCoach',id=key,**params))
            assert len(result['report']['games'])==5
            local=coach(mode='both',count=5)
            assert local['tips'] and local['puzzles']
            ids=[p['id'] for p in local['puzzles']]
            for number in ids:
                puzzle=coach(puzzle=number)
                assert puzzle['black'] and puzzle['steps'][0]['move'] in puzzle['legal']
            assert not coach(mode='tips')['puzzles']
            assert not coach(mode='puzzles')['tips']
            assert 'error' in coach(puzzle=500)
            answer=dict(summary='You repeatedly miss opponent checks.',
                        tips=[dict(id=1,pattern='Missed threat',advice='Compare threats first.',habit='Check enemy checks first.')],
                        puzzles=[dict(id=200,focus='Invalid',hint='Invalid'),
                                 dict(id=1,focus='Defense',hint='Which checks are possible?'),
                                 dict(id=1,focus='Dup',hint='Duplicate')])
            with patch.object(providers,'configured_keys',return_value={'GROQ_API_KEY':'test'}),patch.object(
                    providers,'request',return_value={'answer':json.dumps(answer)}) as provider:
                args=dict(mode='both',count=3,focus='Defense',provider='Groq',model='mock')
                job=coach(**args)
                s.review_coach.job.job.join(2)
                response=coach(token=job['pending'])
                assert response['generated'] and len(response['puzzles'])==1
                assert response['summary']=='You repeatedly miss opponent checks.'
                assert response['tips'][0]['text']=='Compare threats first.'
                assert response['tips'][0]['pattern']=='Missed threat'
                assert response['tips'][0]['habit']=='Check enemy checks first.'
                assert response['puzzles'][0]['focus']=='Defense'
                assert provider.call_args.kwargs['response_format']['type']=='json_schema'
                payload=provider.call_args.args[3]
                assert payload['games']==5 and payload['focus']=='Defense'
                assert 'PrivateTestSite' not in str(payload) and 'pgn' not in str(payload)
                assert payload['repeated'] and payload['examples']
                provider.return_value={'answer':'invalid reply'}
                job=coach(**args)
                s.review_coach.job.job.join(2)
                fallback=coach(token=job['pending'])
                assert not fallback['generated'] and fallback['puzzles'] and fallback['summary']==''
            s.action(dict(op='patterns',limit=1))
            assert 'error' in coach(mode='both')
            assert not s.game.moves
    finally:
        engine.close()


if __name__=='__main__':
    test_review_coach()
    print('Review coach tests passed')
