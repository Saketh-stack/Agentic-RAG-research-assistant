import unittest
from unittest.mock import patch
from engine import Request, research
from evaluate import evaluate
from pydantic import ValidationError
import httpx, json


class Tests(unittest.TestCase):
    def test_suite(self):
        out = evaluate()
        self.assertTrue(all(x['passed'] for x in out['agent']['cases']))
        self.assertTrue(all(x['steps']==1 for x in out['baseline']['cases']))

    def test_retry(self):
        r = research(Request(question='Which project powers the library and what is its budget?'))
        self.assertEqual(r['retries'],1)
        self.assertIn('480,000',r['answer'])
        self.assertNotIn('Lumen',r['answer'])

    def test_limits(self):
        r = research(Request(question='Which project installed rooftop panels and what is its budget?',steps=1))
        self.assertEqual(r['steps'],1)
        self.assertTrue(r['gaps'])
        self.assertFalse(research(Request(question='What is the Orion budget?',tokens=64))['sources'])
        with self.assertRaises(ValidationError):
            Request(question=' ')

    def test_abstention(self):
        self.assertFalse(research(Request(question='Who designed the Neptune spacecraft?'))['sources'])

    @patch.dict('os.environ',GEMINI_API_KEY='',OPENAI_API_KEY='mock',TAVILY_API_KEY='mock')
    @patch('engine.httpx.post')
    def test_free(self,post):
        research(Request(question='latest news',ai=True,live=True))
        post.assert_not_called()

    @patch.dict('os.environ',GEMINI_API_KEY='',OPENAI_API_KEY='mock',TAVILY_API_KEY='mock')
    @patch('engine.httpx.post')
    def test_providers(self,post):
        def response(data):
            return httpx.Response(200,json=data,request=httpx.Request('POST','https://example.org'))
        def model(obj):
            return response(dict(usage=dict(total_tokens=52),choices=[dict(message=dict(content=json.dumps(obj)))]))
        post.side_effect=[model(dict(tasks=['latest robotics'])),
                          response(dict(results=[dict(url='https://example.org',content='Robotics research report')])),
                          model(dict(claims=[dict(quote='fabricated',source=1)]))]
        out = research(Request(question='latest robotics',ai=True,live=True,dollars=1))
        self.assertEqual(out['answer'],'Robotics research report [1]')
        self.assertGreater(out['cost'],0)
        self.assertEqual(post.call_count,3)
