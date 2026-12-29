"""Persistent private conversations, independent of the research index."""
from collections import deque
from hashlib import sha256
import os, secrets, threading, time
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import (Column, ForeignKey, Integer, JSON, MetaData, String,
                        Table, create_engine, select, event)
from sqlalchemy.exc import IntegrityError
from engine import ROOT

router = APIRouter()
meta = MetaData()
users = Table('atlas_users', meta, Column('id', Integer, primary_key=True),
              Column('name', String(32), unique=True, nullable=False),
              Column('password_hash', String(256), nullable=False))
sessions = Table('atlas_sessions', meta, Column('digest', String(64), primary_key=True),
                 Column('owner', ForeignKey(users.c.id, ondelete='CASCADE'), nullable=False),
                 Column('expires', Integer, index=True, nullable=False))
chats = Table('atlas_chats', meta, Column('id', String(32), primary_key=True),
              Column('owner', ForeignKey(users.c.id, ondelete='CASCADE'), index=True, nullable=False),
              Column('title', String(100), nullable=False),
              Column('updated', String(32), nullable=False),
              Column('version', Integer, nullable=False), Column('turns', JSON, nullable=False))


def connect(url):
    if not url:
        if os.getenv('RENDER') or os.getenv('RENDER_EXTERNAL_HOSTNAME'):
            raise RuntimeError('Set DATABASE_URL to a PostgreSQL database on Render.')
        url = 'sqlite:///' + str(ROOT/'atlas.db')
    if url.startswith(('postgres://','postgresql://')):
        url = 'postgresql+psycopg://' + url.split('://',1)[1]
    engine = create_engine(url, pool_pre_ping=True, hide_parameters=True)
    if engine.dialect.name == 'sqlite':
        @event.listens_for(engine, 'connect')
        def foreign_keys(connection, record):
            connection.execute('PRAGMA foreign_keys=ON')
    return engine


db = connect(os.getenv('DATABASE_URL'))
hasher = PasswordHasher(memory_cost=32768,time_cost=3,parallelism=1)
dummy = hasher.hash(secrets.token_urlsafe())
cookie = 'atlas_session'
lifetime = 7*86400
attempts = deque()
guard = threading.Lock()
workers = threading.BoundedSemaphore(2)


class Credentials(BaseModel):
    username: str = Field(pattern=r'^[a-zA-Z0-9_]{3,32}$')
    password: str = Field(min_length=12,max_length=128)


class Rename(BaseModel):
    title: str = Field(min_length=1,max_length=100)


def digest(token):
    return sha256(token.encode()).hexdigest()


def current(request, required=True):
    token = request.cookies.get(cookie)
    if token:
        with db.connect() as c:
            user = c.execute(select(users.c.id,users.c.name).join(sessions).where(
                sessions.c.digest==digest(token), sessions.c.expires>int(time.time()))).mappings().first()
            if user:
                return dict(user)
    if required:
        raise HTTPException(401,'Please sign in again.')
    return None


@router.get('/me')
def me(request: Request):
    return {'user':current(request,False)}


@router.post('/auth/{action}')
def auth(action: str, data: Credentials, request: Request, response: Response):
    if action not in ('register','login'):
        raise HTTPException(404)
    now = int(time.time())
    peer = request.client.host if request.client else 'unknown'
    with guard:
        while attempts and attempts[0][0]<=now-60:
            attempts.popleft()
        if len(attempts)>=120 or sum(x[1]==peer for x in attempts)>=15:
            raise HTTPException(429,'Wait one minute before trying again.')
        attempts.append((now,peer))
    if not workers.acquire(blocking=False):
        raise HTTPException(429,'Sign-in is busy. Try again shortly.')
    name = data.username.lower()
    try:
        if action=='register':
            if not data.password.strip():
                raise HTTPException(400,'Choose a password containing more than spaces.')
            hashed = hasher.hash(data.password)
            try:
                with db.begin() as c:
                    uid = c.execute(users.insert().values(name=name,password_hash=hashed)).inserted_primary_key[0]
            except IntegrityError:
                raise HTTPException(409,'That username is taken.')
        else:
            with db.connect() as c:
                row = c.execute(select(users).where(users.c.name==name)).first()
            try:
                hasher.verify(row.password_hash if row else dummy,data.password)
            except VerifyMismatchError:
                raise HTTPException(401,'Incorrect username or password.')
            if not row:
                raise HTTPException(401,'Incorrect username or password.')
            uid = row.id
    finally:
        workers.release()
    token = secrets.token_urlsafe(32)
    with db.begin() as c:
        c.execute(sessions.delete().where((sessions.c.expires<=now) |
                  (sessions.c.digest==digest(request.cookies.get(cookie,'')))))
        c.execute(sessions.insert().values(digest=digest(token),owner=uid,expires=now+lifetime))
    response.set_cookie(cookie,token,max_age=lifetime,httponly=True,samesite='lax',
                        secure=bool(os.getenv('RENDER_EXTERNAL_HOSTNAME')) or request.url.scheme=='https')
    return {'id':uid,'name':name}


@router.post('/logout')
def logout(request: Request,response: Response):
    with db.begin() as c:
        c.execute(sessions.delete().where(sessions.c.digest==digest(request.cookies.get(cookie,''))))
    response.delete_cookie(cookie)
    return {'ok':True}


def owned(uid,cid):
    return (chats.c.owner==uid) & (chats.c.id==cid)


def read(uid,cid):
    with db.connect() as c:
        row = c.execute(select(chats).where(owned(uid,cid))).mappings().first()
    if not row:
        raise HTTPException(404,'Chat not found.')
    return dict(row)


@router.get('/chats')
def listing(request: Request):
    uid = current(request)['id']
    with db.connect() as c:
        return [dict(r) for r in c.execute(select(chats.c.id,chats.c.title,chats.c.updated)
                .where(chats.c.owner==uid).order_by(chats.c.updated.desc())).mappings()]


@router.get('/chats/{cid}')
def detail(cid: str,request: Request):
    return read(current(request)['id'],cid)


@router.patch('/chats/{cid}')
def rename(cid: str,data: Rename,request: Request):
    uid = current(request)['id']
    if not data.title.strip():
        raise HTTPException(400,'A title is required.')
    with db.begin() as c:
        if not c.execute(chats.update().where(owned(uid,cid)).values(title=data.title.strip())).rowcount:
            raise HTTPException(404,'Chat not found.')
    return {'ok':True}


@router.delete('/chats/{cid}')
def remove(cid: str,request: Request):
    uid = current(request)['id']
    with db.begin() as c:
        if not c.execute(chats.delete().where(owned(uid,cid))).rowcount:
            raise HTTPException(404,'Chat not found.')
    return {'ok':True}


def save(uid, previous, req, result):
    from datetime import datetime, timezone
    turn = {'question':req.question,'result':result,
            'time':datetime.now(timezone.utc).isoformat(timespec='milliseconds')}
    with db.begin() as c:
        if previous:
            cid = previous['id']
            v = previous['version']
            changed = c.execute(chats.update().where(owned(uid,cid),chats.c.version==v)
                .values(updated=turn['time'],version=v+1,turns=previous['turns']+[turn]))
            if not changed.rowcount:
                raise HTTPException(409,'Chat changed. Reopen it and retry.')
        else:
            cid = secrets.token_hex(16)
            c.execute(chats.insert().values(id=cid,owner=uid,title=req.question[:80],
                       updated=turn['time'],version=1,turns=[turn]))
    return cid
