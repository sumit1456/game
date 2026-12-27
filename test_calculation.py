"""Offline exercises and simulated Lichess/provider integrations."""
import json
import random
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import calculation
import providers
import puzzles
import tempo
import web


def test_calculation():
    engine=tempo.Engine()
    try:
        with TemporaryDirectory() as tmp, patch.object(web,'FILE',Path(tmp)/'game.json'):
            session=web.Session(engine)
            def request(task='calculation',**kw):
                return session.action(dict(op='study',task=task,**kw))
            random.seed(12)
            session.game.play('d2d4')
            fen=session.game.pos['fen']
            assert session.action(dict(op='analyze',pgn=''))['total']==1
            assert 'error' in request(theme='invalid')
            assert 'error' in request(theme='personal')
            for theme in ['calculate','win','hold','sacrifice','pawn']:
                r=request(theme=theme,depth=5)
                assert 'error' not in r,r
                frames=r['frames']
                assert len(frames)==6 or r['result']
                assert len(r['choices'])>=2
                if theme=='sacrifice':assert frames[1]['last'][2:4]==frames[2]['last'][2:4]
                for a,b in zip(frames,frames[1:]):
                    assert b['last'] in a['legal']
            with session.store.connect() as db:
                session.store.replace_review(db,[
                    dict(pgn='e4 e5 Nf3 Nc6 Bb5 a6',row=dict(game=1,i=4))])
            personal=request(theme='personal',depth=3)
            assert personal['setup']==['e4','e5','Nf3','Nc6']
            trainer=session.study.trainer
            def fetch():
                job=request(source='lichess',theme='fork',difficulty='normal')
                trainer.fetch.job.join(3)
                return request(source='lichess',token=job['pending'])
            with patch.object(trainer.puzzles,'online',return_value=puzzles.PACK['opening'][0]):
                online=fetch()
                assert online['source']=='IWl3w' and 'Live' in online['credit']
            with patch.object(trainer.puzzles,'online',side_effect=OSError):
                cached=fetch()
                assert cached['frames']==online['frames'] and 'cached' in cached['credit']
            def explain():
                return request('academyAI',provider='LM Studio',model='test',token=cached['token'])
            with patch.object(providers,'request',return_value=dict(answer='Look for the fork.')) as mock:
                job=explain()
                session.study.ai.job.join(3)
                assert request('poll',token=job['pending'])['answer']=='Look for the fork.'
                assert explain()['cached'] and mock.call_count==1
                body=mock.call_args.args[3]
                assert 'pgn' not in body and 'candidates' in body
            with session.store.connect() as db:
                assert db.execute("SELECT count(*) FROM study_data WHERE id GLOB 'academy:*'").fetchone()[0]==0
            assert not session.store.saved_puzzles()
            again=request(source='session',theme=online['source'])
            assert again['frames']==online['frames']
            assert request('savePuzzle',id=online['source'])['saved']
            assert len(request('savePuzzle',id=online['source'])['puzzles'])==1
            new=web.Session(engine)
            assert 'error' in new.action(dict(op='study',task='calculation',source='session',theme=online['source']))
            restored=new.action(dict(op='study',task='calculation',source='saved',theme=online['source']))
            assert restored['frames']==online['frames'] and restored['saved']
            with patch.object(puzzles.Puzzles,'online',return_value=puzzles.PACK['opening'][1]):
                live=session.action(dict(op='puzzle',page='a',phase='opening',difficulty='normal',source='online'))
            def save(page):
                return session.action(dict(op='study',page=page,task='savePuzzle',id=live['id']))
            assert 'error' in save('b')
            session.action(dict(op='closePage',page='a'))
            assert 'a' not in session.pages and 'error' in save('a')
            assert len(session.store.saved_puzzles())==1
            with session.store.connect() as db:
                db.execute('DELETE FROM saved_puzzles')
                assert not db.execute('SELECT * FROM puzzle_themes').fetchall()
            assert session.game.pos['fen']==fen
    finally:
        engine.close()


if __name__=='__main__':
    test_calculation()
    print('Calculation, live/cache fallback, AI and active game isolation passed')
