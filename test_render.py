import os, unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import app

class CloudTest(unittest.TestCase):
    def test_access(self):
        with TestClient(app) as client, patch.dict(os.environ, GEMINI_API_KEY='dummy',ATLAS_ACCESS_CODE='demo-for-tests-only'):
            self.assertTrue(client.get('/healthz').json()['ok'])
            self.assertNotIn('dummy',client.get('/status').text)
            q=dict(question="What is the Orion budget?")
            self.assertIn('480,000',client.post('/ask',json=q).json()['answer'])
            q.update(ai=True,dollars=.1)
            with patch('app.research',return_value={'ok':True}) as run:
                self.assertEqual(client.post('/ask',json=q).status_code,403)
                headers={'X-Atlas-Code':'demo-for-tests-only'}
                self.assertEqual(client.post('/ask',json=q,headers={**headers,'Origin':'https://other.example'}).status_code,403)
                self.assertEqual(client.post('/ask',json={**q,'steps':9},headers=headers).status_code,400)
                run.assert_not_called()
                self.assertEqual(client.post('/ask',json=q,headers=headers).status_code,200)
