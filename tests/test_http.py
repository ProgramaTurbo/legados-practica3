import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import server

class HttpTests(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(server.app); server.last_count=None;server.last_count_at=0
    def test_static(self):
        self.assertEqual(self.client.get('/').status_code,200)
        self.assertIn('Spectrum Archive',self.client.get('/').text)
    def test_invalid_queries(self):
        for params in [{'mode':'tape','q':'A-45'},{'mode':'name','q':''},{'mode':'wat','q':'A'}]:
            self.assertEqual(self.client.get('/api/search',params=params).status_code,400)
    def test_invoke(self):
        with patch.object(server,'invoke',return_value={'total':763,'records':[],'pages':43}) as wrapped:
            r=self.client.get('/api/search',params={'mode':'tape','q':'a'})
            self.assertEqual(r.status_code,200); wrapped.assert_called_once_with('tape','A');self.assertEqual(r.json()['total'],763)
    def test_busy(self):
        with patch.object(server,'invoke',side_effect=server.Busy('Ocupado')):
            self.assertEqual(self.client.get('/api/search',params={'mode':'tape','q':'A'}).status_code,409)
    def test_health(self):self.assertFalse(self.client.get('/api/health').json()['legacy_verified'])
    def test_missing_engine(self):
        with patch.object(server,'invoke',side_effect=RuntimeError('test')):
            with self.assertLogs('uvicorn.error',level='ERROR'):
                self.assertEqual(self.client.get('/api/status').status_code,502)
