"""Offline regression checks for the collection, practice and provider boundaries."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import coach
import providers
import tempo
import web
from study import library


def test_study():
    engine=tempo.Engine()
    try:
        with TemporaryDirectory() as tmp, patch.object(web,'FILE',Path(tmp)/'game.json'):
            s=web.Session(engine)
            def call(task,**kw):
                return s.action(dict(op='study',task=task,name='Tal',**kw))
            for name,games in library().items():
                assert len(games)>=30
                for i,d in enumerate(games):
                    g=s.study.master(name,i)
                    assert g.moves==d['moves']
                s.action(dict(op='style',fen=s.game.pos['fen'],value=name))
                assert coach.opponent(s.game,'700',name) in s.game.pos['legal']
            assert web.Session(engine).study.style=='Capablanca'
            featured=next(i for i,d in enumerate(library()['Tal']) if d['featured'])
            pos=dict(index=featured,ply=41)
            answer=call('answer',guess='h5f4',**pos)
            assert answer['actual'][0]['label']=='Nf4' and answer['best'] and answer['attempt']
            assert not s.game.moves
            with patch.dict(os.environ,{},clear=True),patch.object(providers,'ENV_FILE',Path(tmp)/'.env'),patch.object(providers,'request',return_value={'answer':'Example'}) as mock:
                for provider in providers.PROVIDERS:
                    args=dict(**pos,provider=provider,model='test-model')
                    if provider!='LM Studio':
                        assert 'error' in call('explain',**args)
                    providers.ENV_FILE.write_text(providers.PROVIDERS[provider][2]+'=secret-for-test')
                    result=call('explain',**args)
                    s.study.ai.job.join(2)
                    assert call('poll',token=result['pending'])['answer']=='Example'
                    assert call('explain',**args)['cached']
                assert mock.call_count==4
                assert 'secret-for-test' not in str(s.store.path.read_bytes())
            for m in 'e2e4 e7e5 d1h5 b8c6 f1c4 g8f6 h5f7'.split():
                s.game.play(m)
            s.owners=[i%2==1 for i in range(7)]
            review=s.action(dict(op='patterns',limit=5))
            while 'report' not in review:
                review=s.action(dict(op='patterns',id=review['id'],done=review['done']))
            assert call('list')['lessons']
            lesson=call('answer',index=0,personal=True)
            assert lesson['side']=='b' and lesson['match'] and lesson['actual']
            assert 'error' in call('explain',index=0,personal=True)
            assert len(s.game.moves)==7
    finally:
        engine.close()


if __name__=='__main__':
    test_study()
    print('Study, profiles, personalized review and provider checks passed')
