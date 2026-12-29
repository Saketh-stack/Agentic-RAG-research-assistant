import os, json, httpx, unittest
from unittest.mock import patch
from engine import research, Request

def mock_api(url,headers,json,timeout):
    req = httpx.Request("POST",url)
    if "tavily.com" in url:
        assert headers["Authorization"]=="Bearer test-tavily"
        data={"results":[{"url":"https://example.org/rag","content":"Retrieval augmented generation combines retrieval with text generation."}]}
    else:
        assert "googleapis.com" in url and headers["x-goog-api-key"]=="test-gemini"
        prompt=json["contents"][0]["parts"][0]["text"]
        result = '{"tasks":["retrieval augmented generation"]}' if "tasks" in prompt else '{"claims":[{"quote":"Retrieval augmented generation combines retrieval with text generation.","source":1}]}'
        data={"usageMetadata":{"totalTokenCount":90},"candidates":[{"content":{"parts":[{"text":result}]}}]}
    return httpx.Response(200,json=data,request=req)

@patch.dict(os.environ,GEMINI_API_KEY='test-gemini',TAVILY_API_KEY='test-tavily')
class GeminiTests(unittest.TestCase):
    def test_combined(self):
        with patch("engine.httpx.post",side_effect=mock_api) as post:
            out=research(Request(question="Web: What is retrieval augmented generation?",live=True,ai=True,dollars=.1))
            self.assertEqual(post.call_count,3)
            self.assertIn("generation. [1]",out["answer"])
            self.assertNotIn("test-gemini",json.dumps(out))

    def test_bad_key(self):
        response=httpx.Response(403,text='secret error',request=httpx.Request("POST","https://example.org"))
        with patch("engine.httpx.post",return_value=response):
            out=research(Request(question="Web: robotics",live=True,ai=True,dollars=.1))
            self.assertIn("HTTP 403",str(out['trace']))
            self.assertNotIn("secret error",str(out))
            self.assertFalse(out["sources"])
