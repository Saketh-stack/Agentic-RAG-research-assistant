"""Local Windows launch. Bind only to loopback and choose an available port."""
import os
import secrets
import socket
import threading
import webbrowser
import uvicorn
from app import app

if __name__ == '__main__':
    if os.getenv('GEMINI_API_KEY') or os.getenv('TAVILY_API_KEY'):
        code = secrets.token_hex(12)
        os.environ['ATLAS_ACCESS_CODE'] = code
        print('Local cloud access code for this session (keep private):',code,flush=True)
    with socket.socket() as sock:
        try:
            sock.bind(('127.0.0.1',8001))
        except OSError:
            sock.bind(('127.0.0.1',0))
        url = 'http://127.0.0.1:'+str(sock.getsockname()[1])
        print('Opening',url,flush=True)
        class Server(uvicorn.Server):
            async def startup(self,sockets=None):
                await super().startup(sockets=sockets)
                if self.started:
                    threading.Timer(.3,lambda:webbrowser.open(url)).start()
        Server(uvicorn.Config(app,host='127.0.0.1')).run(sockets=[sock])
