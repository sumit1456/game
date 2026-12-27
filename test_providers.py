"""Offline checks for key loading, provider catalogs and dynamic model selection."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch, MagicMock
import os
import providers


def test_catalogs():
    with TemporaryDirectory() as tmp, patch.dict(os.environ,{},clear=True), patch.object(
            providers,'ENV_FILE',Path(tmp)/'.env'), patch.object(providers,'send') as send:
        job=providers.ProviderJob()
        try:
            job.refresh(dict(provider='OpenAI'))
        except ValueError as exc:
            assert 'OPENAI_API_KEY' in str(exc)
        else:
            raise AssertionError('Missing key was ignored')
        for name,(_,_,env,_) in providers.PROVIDERS.items():
            providers.ENV_FILE.write_text(f'{env}="sample-token"\n')
            assert providers.options()[name]['configured']
            assert 'sample-token' not in str(providers.options())
            for token in ('sample-token','replacement'):
                if token=='replacement':
                    providers.ENV_FILE.write_text(f'{env}=replacement\n')
                res=MagicMock(status=200)
                res.read.return_value=b'{"data":[{"id":"b"},{"id":"a"},{"id":"a"},{"id":"c","active":false}]}'
                send.return_value.__enter__.return_value=res
                pending=job.refresh(dict(provider=name,key='ignored'))
                job.job.join(2)
                assert job.poll(pending['pending'])==dict(models=['a','b'])
                send.assert_called_with(name,token,'/models')
            res.status=401
            assert '401' in providers.list_models(name,'bad')['error']


if __name__=='__main__':
    test_catalogs()
    print('Provider tests passed')
