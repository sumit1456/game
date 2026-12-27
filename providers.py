"""Opt-in explanations. Master positions and explicitly requested review summaries."""
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request
from urllib.error import HTTPError, URLError
import json
import os
import threading
import secrets
from pathlib import Path

ENV_FILE=Path(__file__).resolve().with_name(".env")
DEFAULT_MAX_TOKENS=10000

PROVIDERS = {
    'NVIDIA': ('integrate.api.nvidia.com', '/v1', 'NVIDIA_API_KEY', ''),
    'Groq': ('api.groq.com', '/openai/v1', 'GROQ_API_KEY', 'llama-3.3-70b-versatile'),
    'OpenAI': ('api.openai.com', '/v1', 'OPENAI_API_KEY', 'gpt-5-mini'),
    'LM Studio': ('127.0.0.1:1234', '/v1', 'LM_API_TOKEN', ''),
}


def configured_keys():
    """Read only known token names. No shell execution or variable expansion."""
    keys={env:os.getenv(env,'').strip() for _,_,env,_ in PROVIDERS.values()}
    try:
        lines=ENV_FILE.read_text(encoding='utf-8-sig').splitlines()
    except (OSError,UnicodeError):
        return keys
    for line in lines:
        name,sep,value=line.partition('=')
        name=name.strip()
        if sep and name in keys and not keys[name]:
            value=value.split(' #',1)[0].strip()
            if len(value)>=2 and value[0]==value[-1] and value[0] in ('"',"'"):
                value=value[1:-1].strip()
            keys[name]=value
    return keys


def options():
    keys=configured_keys()
    return {name:dict(env=env,model=model,configured=bool(keys[env]))
            for name,(_,_,env,model) in PROVIDERS.items()}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None


def send(name,key,endpoint,body=None,timeout=24):
    host,path,_,_=PROVIDERS[name]
    local=name=='LM Studio'
    url=('http://' if local else 'https://')+host+path+endpoint
    opener=build_opener(NoRedirect(),ProxyHandler({} if local else None))
    data=json.dumps(body).encode() if body is not None else None
    req=Request(url,data=data,headers={'Content-Type':'application/json'})
    if key:
        req.add_unredirected_header('Authorization','Bearer '+key)
    try:
        return opener.open(req,timeout=timeout)
    except HTTPError as exc:
        return exc


def list_models(name,key):
    with send(name,key,'/models') as res:
        if res.status!=200:
            message={401:'Check your API key.',403:'Check your account access.',
                     429:'Rate limit reached. Try again later.'}.get(res.status,'Try refreshing later.')
            return dict(error=f'Model list returned HTTP {res.status}. {message}')
        rows=json.loads(res.read(4000000))['data']
        ids=sorted({row['id'].strip() for row in rows if isinstance(row,dict)
                    and isinstance(row.get('id'),str) and row['id'].strip()
                    and row.get('active') is not False},key=str.casefold)
        return dict(models=ids)


def _chunk_text(payload):
    choice=(payload.get('choices') or [{}])[0]
    delta=choice.get('delta') or choice.get('message') or {}
    content=delta.get('content')
    if isinstance(content,str):
        return content,choice.get('finish_reason')
    if isinstance(content,list):
        return ''.join(part.get('text','') for part in content if isinstance(part,dict)),choice.get('finish_reason')
    return '',choice.get('finish_reason')


def _extract_answer(res,on_progress=None):
    if res.status!=200:
        return dict(error={401:'Check the API key.',403:'Check model access.',
                           429:'Rate or credit limit reached.'}.get(res.status,
                           f'Provider returned HTTP {res.status}. Refresh the model list.'))
    ctype=(res.headers.get('Content-Type','') if getattr(res,'headers',None) else '').lower()
    if 'text/event-stream' in ctype:
        parts=[]
        total=0
        finish=None
        for raw in res:
            line=raw.decode('utf-8','replace').strip()
            if not line.startswith('data:'):
                continue
            data=line[5:].strip()
            if data=='[DONE]':
                break
            try:
                payload=json.loads(data)
            except ValueError:
                continue
            piece,reason=_chunk_text(payload)
            if reason:
                finish=reason
            if piece:
                parts.append(piece)
                total+=len(piece)
                if total<=16000 and on_progress is not None:
                    on_progress(''.join(parts)[:16000])
                if total>=32000:
                    break
        answer=''.join(parts).strip()
        if answer:
            return dict(answer=answer[:16000])
        if finish=='length':
            return dict(error='Model ran out of tokens before answering. Increase Max tokens or try a faster chat model.')
        return dict(error='The model returned no explanation.')
    payload=json.loads(res.read(1000000))
    answer,finish=_chunk_text(payload)
    answer=answer.strip()
    if answer:
        return dict(answer=answer[:16000])
    if finish=='length':
        return dict(error='Model ran out of tokens before answering. Increase Max tokens or try a faster chat model.')
    return dict(error='The model returned no explanation.')


def request(name,model,key,position,prompt=None,response_format=None,on_progress=None,max_tokens=DEFAULT_MAX_TOKENS):
    if type(max_tokens) is not int or not 100<=max_tokens<=65536:
        raise ValueError('Max tokens must be a whole number between 100 and 65536.')
    prompt=prompt or ('Coach a 700 Elo chess player in under 100 words. Explain one plausible plan, '
            'what the opponent could do, and a pattern to remember. Separate evidence from '
            'inference. Only cite supplied moves. Never claim to know thoughts or invent lines.')
    body=dict(model=model,messages=[dict(role='system',content=prompt),
                                    dict(role='user',content=json.dumps(position))])
    body['max_completion_tokens' if name=='OpenAI' else 'max_tokens']=max_tokens
    if response_format is not None:
        body['response_format']=response_format
    if on_progress is not None:
        body['stream']=True
    with send(name,key,'/chat/completions',body,timeout=120) as res:
        if res.status==400 and response_format is not None:
            # Retry once without strict json_schema if a model rejects response_format.
            body.pop('response_format',None)
            with send(name,key,'/chat/completions',body,timeout=120) as retry_res:
                return _extract_answer(retry_res,on_progress)
        return _extract_answer(res,on_progress)


class ProviderJob:
    job=None

    def launch(self,operation,stream=False):
        if self.job and self.job.is_alive():
            raise ValueError('A request is already running. Try again shortly.')
        self.token=secrets.token_hex(12)
        self.result=dict(pending=self.token)
        def progress(text):
            if self.result.get('pending')==self.token:
                self.result=dict(pending=self.token,partial=text)
        def run():
            try:
                self.result=operation(progress) if stream else operation()
            except TimeoutError:
                self.result=dict(error='Provider request timed out (120s). Try a faster model.')
            except URLError as exc:
                if isinstance(getattr(exc,'reason',None),TimeoutError):
                    self.result=dict(error='Provider request timed out (120s). Try a faster model.')
                else:
                    self.result=dict(error=f'Could not reach provider ({type(exc.reason).__name__}).')
            except Exception as exc:
                self.result=dict(error=f'No usable response ({type(exc).__name__}). Check the provider connection and model.')
        self.job=threading.Thread(target=run,daemon=True)
        self.job.start()
        return dict(pending=self.token)

    def poll(self,token):
        if not self.job or token!=self.token:
            raise ValueError('Request expired.')
        return self.result

    def refresh(self,data):
        name=data['provider']
        if name not in PROVIDERS:
            raise ValueError('Choose a provider.')
        env=PROVIDERS[name][2]
        key=configured_keys()[env]
        if not key and name in ('Groq','OpenAI'):
            raise ValueError('Add '+env+' to .env.')
        return self.launch(lambda:list_models(name,key))


class Explanations(ProviderJob):
    def start(self,data,position,store):
        name=data['provider']
        if name not in PROVIDERS:
            raise ValueError('Choose a provider.')
        _,_,env,default=PROVIDERS[name]
        model=(data.get('model') or default).strip()
        if not model or len(model)>160:
            raise ValueError('Choose an available model.')
        # Stockfish lines can change between searches of the same position.
        cache=json.dumps([name,model,position['fen'],position['recent'],position['played']])
        if store is not None:
            with store.connect() as db:
                row=db.execute('SELECT answer FROM master_notes WHERE id=?',(cache,)).fetchone()
            if row:
                return dict(answer=row[0],cached=True)
        key=configured_keys()[env]
        if not key and name!='LM Studio':
            raise ValueError('Set '+env+' in .env.')
        def explain():
            result=request(name,model,key,position)
            if store is not None and 'answer' in result:
                with store.connect() as db:
                    db.execute('INSERT OR REPLACE INTO master_notes VALUES (?,?)',(cache,result['answer']))
            return result
        return self.launch(explain)
