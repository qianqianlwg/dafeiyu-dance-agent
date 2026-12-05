from fastapi.testclient import TestClient
from unittest import TestCase

from src.dance.web import app


class DanceBoundaryTests(TestCase):
    def test_pages_and_untrusted_hosts(self):
        for path in ['/dance','/dance/compose','/dance/motions']:
            with TestClient(app,base_url='http://127.0.0.1:18790',client=('127.0.0.1',4000)) as client:
                self.assertEqual(client.get(path).status_code,200)
                self.assertEqual(client.get(path,headers={'Host':'outside.invalid'}).status_code,403)
                self.assertEqual(client.get('/dance/../.env').status_code,404)
        with TestClient(app,base_url='http://127.0.0.1:18790',client=('198.51.100.10',4000)) as client:
            self.assertEqual(client.get('/dance').status_code,403)

    def test_mutations_require_same_origin_and_token(self):
        with TestClient(app,base_url='http://127.0.0.1:18790',client=('127.0.0.1',4000)) as client:
            for path,body in [('/api/dance/compose',{'track_id':'x'}),('/api/move-review',{'no':1,'enabled':True})]:
                self.assertEqual(client.post(path,json=body,headers={'Origin':'http://outside.invalid'}).status_code,403)
                self.assertEqual(client.post(path,json=body,headers={'Origin':'http://127.0.0.1:18790'}).status_code,403)
