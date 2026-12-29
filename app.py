"""Atlas service with optional accounts and private history."""
import os
import secrets
import threading
from collections import deque
from time import monotonic
from fastapi import FastAPI, HTTPException, Request as HTTPRequest
from fastapi.responses import FileResponse
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from engine import ROOT, Request, research

from contextlib import asynccontextmanager
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
import vault


@asynccontextmanager
async def lifespan(app):
    vault.meta.create_all(vault.db)
    yield
    vault.db.dispose()


app = FastAPI(lifespan=lifespan,docs_url=None, redoc_url=None, openapi_url=None)
hostname = os.getenv('RENDER_EXTERNAL_HOSTNAME', '').strip()
hosts = ['localhost', '127.0.0.1', 'testserver']
if hostname:
    hosts.append(hostname)
app.include_router(vault.router)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({'detail':'Check the fields and try again.'},status_code=422)


@app.middleware('http')
async def protect(request, call_next):
    if request.method not in ('GET','HEAD'):
        host = request.headers['host']
        allowed = {f'https://{host}'}
        if request.url.hostname in ('localhost','127.0.0.1','testserver'):
            allowed.add(f'http://{host}')
        origin = request.headers.get('origin')
        if (origin and origin not in allowed) or request.headers.get('sec-fetch-site')=='cross-site':
            return JSONResponse({'detail':'Open Atlas directly.'},403)
        if int(request.headers.get('content-length') or 0)>12000:
            return JSONResponse({'detail':'Request too large.'},413)
    response = await call_next(request)
    response.headers['Cache-Control']='no-store'
    response.headers['X-Content-Type-Options']='nosniff'
    return response


app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)
slots = threading.BoundedSemaphore(3)
calls = deque()
lock = threading.Lock()


@app.get('/healthz')
def health():
    return {'ok': True}


@app.get('/')
def home():
    return FileResponse(ROOT/'index.html', headers={'Cache-Control':'no-store',
        'X-Frame-Options':'DENY','Referrer-Policy':'no-referrer'})


@app.get('/status')
def status():
    ready = len(os.getenv('ATLAS_ACCESS_CODE','').strip()) >= 16
    gemini = bool(os.getenv('GEMINI_API_KEY'))
    return dict(ai=ready and gemini, gemini=gemini, locked=not ready,
                live=ready and bool(os.getenv('TAVILY_API_KEY')),
                files=[f.name for f in (ROOT/'docs').iterdir() if f.suffix.lower() in ['.txt','.md','.pdf']])


@app.post('/ask')
def ask(req: Request, request: HTTPRequest, baseline: bool=False):
    user = vault.current(request,False)
    expected = request.headers.get('x-atlas-user')
    if expected is not None and expected!=str(user['id'] if user else 'guest'):
        raise HTTPException(401,'Account changed or session expired. Refresh the page.')
    cid = request.headers.get('x-atlas-chat')
    if cid and not user:
        raise HTTPException(401,'Please sign in again.')
    previous = vault.read(user['id'],cid) if cid else None
    if previous and len(previous['turns'])>=50 and not baseline:
        raise HTTPException(400,'This chat has 50 turns. Start a new chat.')
    if req.live or req.ai:
        code = os.getenv('ATLAS_ACCESS_CODE','').strip()
        given = request.headers.get('x-atlas-code','')
        if len(code)<16 or not secrets.compare_digest(given.encode(),code.encode()):
            raise HTTPException(403,'Enter the cloud access code under Sources & limits.')
        if (req.live and not os.getenv('TAVILY_API_KEY')) or (req.ai and not os.getenv('GEMINI_API_KEY')):
            raise HTTPException(400,'Provider is not configured.')
        if req.dollars<=0 or req.dollars>.10 or req.steps>8 or req.tokens>6000:
            raise HTTPException(400,'Cloud limits are 8 steps, 6000 token units and $0.10 estimated per run.')
        with lock:
            now = monotonic()
            while calls and calls[0] <= now-60:
                calls.popleft()
            if len(calls)>=6:
                raise HTTPException(429,'Cloud is busy. Try again in a minute.')
            calls.append(now)
    if not slots.acquire(blocking=False):
        raise HTTPException(429,'Server is busy. Try again shortly.')
    try:
        result = research(req,baseline)
        if user and not baseline:
            if vault.current(request)['id']!=user['id']:
                raise HTTPException(401,'Session changed.')
            cid = vault.save(user['id'],previous,req,result)
            return {**result,'chat_id':cid}
        return result
    finally:
        slots.release()


if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8001)
