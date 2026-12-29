import os, secrets, tempfile, unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import app
import vault


class HistoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        url = os.getenv('ATLAS_TEST_URL') or 'sqlite:///'+tmp.name+'/test.db'
        db = vault.connect(url)
        rep = patch.object(vault,'db',db)
        rep.start()
        self.addCleanup(rep.stop)
        self.addCleanup(db.dispose)
        self.data = {'username':'atlas_'+secrets.token_hex(5),'password':secrets.token_urlsafe(18)}
        self.query = {'question':'What is the Orion budget?'}

    def test_private_history(self):
        with TestClient(app) as c:
            self.assertEqual(c.get('/chats').status_code,401)
            self.assertNotIn('chat_id',c.post('/ask',json=self.query).json())
            first = c.post('/auth/register',json=self.data)
            self.assertEqual(first.status_code,200)
            self.assertIn('HttpOnly',first.headers['set-cookie'])
            self.assertEqual(c.get('/chats').json(),[])
            cid = c.post('/ask',json=self.query).json()['chat_id']
            path = '/chats/'+cid
            h = {'x-atlas-chat':cid}
            c.post('/ask',headers=h,json={'question':'What is the Cedar budget?'})
            c.post('/ask?baseline=true',json=self.query,headers=h)
            self.assertEqual(len(c.get(path).json()['turns']),2)
            self.assertEqual(c.patch(path,json={'title':'Saved work'}).status_code,200)
            token = c.cookies.get(vault.cookie)
            c.post('/logout')
            c.cookies.set(vault.cookie,token)
            self.assertEqual(c.get(path).status_code,401)
            c.cookies.clear()
            other = dict(self.data,username='second_'+secrets.token_hex(5))
            self.assertEqual(c.post('/auth/register',json=other).status_code,200)
            self.assertEqual(c.get('/chats').json(),[])
            self.assertEqual(c.get(path).status_code,404)
            self.assertEqual(c.delete(path).status_code,404)
            self.assertEqual(c.patch(path,json={'title':'x'}).status_code,404)
            self.assertEqual(c.post('/ask',json=self.query,headers=h).status_code,404)
        with TestClient(app) as fresh:
            self.assertEqual(fresh.post('/auth/login',json=self.data).status_code,200)
            self.assertEqual(fresh.get('/chats').json()[0]['title'],'Saved work')
            self.assertIn('480,000',fresh.get(path).json()['turns'][0]['result']['answer'])
            self.assertEqual(fresh.delete(path).status_code,200)
            self.assertEqual(fresh.get('/chats').json(),[])

    def test_auth(self):
        with TestClient(app) as c:
            self.assertEqual(c.post('/auth/register',json=self.data,headers={'origin':'https://other.example'}).status_code,403)
            self.assertEqual(c.post('/auth/register',json=self.data).status_code,200)
            self.assertEqual(c.post('/auth/register',json=self.data).status_code,409)
            self.assertEqual(c.post('/ask',json=self.query,headers={'x-atlas-user':'guest'}).status_code,401)
            c.post('/logout')
            self.assertEqual(c.post('/auth/login',json=dict(self.data,password='wrong-long-secret')).status_code,401)
            bad=c.post('/auth/login',json=dict(self.data,password='private'))
            self.assertEqual(bad.status_code,422)
            self.assertNotIn('private',bad.text)
