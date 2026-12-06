import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from wsgiref.validate import validator
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import application, configuration, valid_config

class AppTest(unittest.TestCase):
    def request(self,path,env=None,method='GET'):
        status=[]
        def start(s,h): status.append((s,dict(h)))
        with patch.dict(os.environ, env or {}, clear=True):
            body=b''.join(application({'PATH_INFO':path,'REQUEST_METHOD':method},start))
        return status[0][0],status[0][1],body

    def test_config_is_external(self):
        for env,level in [('dev','DEBUG'),('test','INFO'),('prod','WARNING')]:
            _,_,body=self.request('/api/config',{'APP_ENV':env,'LOG_LEVEL':level})
            c=json.loads(body)['config']; self.assertEqual(c['APP_ENV'],env); self.assertEqual(c['LOG_LEVEL'],level)
    def test_no_secret_value_leaks(self):
        for path in ['/','/api/config','/health','/ready','/static/app.js','/invalid']:
            _,_,body=self.request(path,{'DB_PASSWORD':'highly-sensitive-xyz','API_KEY':'another-private-abc'})
            self.assertNotIn(b'highly-sensitive-xyz',body); self.assertNotIn(b'another-private-abc',body)
        _,_,body=self.request('/api/config',{'DB_PASSWORD':'abc','API_KEY':'def','UNRELATED_SECRET':'private'})
        self.assertEqual(json.loads(body)['secrets'],{'DB_PASSWORD':True,'API_KEY':True})
        self.assertNotIn(b'UNRELATED_SECRET',body)
    def test_health(self): self.assertEqual(self.request('/health')[0],'200 OK')
    def test_missing_secret_not_ready(self): self.assertEqual(self.request('/ready')[0],'503 Service Unavailable')
    def test_configured_ready(self): self.assertEqual(self.request('/ready',{'DB_PASSWORD':'a','API_KEY':'b'})[0],'200 OK')
    def test_production_debug_rejected(self): self.assertFalse(valid_config(configuration({'APP_ENV':'prod','DEBUG_MODE':'true'})))
    def test_bad_config_not_ready(self): self.assertEqual(self.request('/ready',{'DB_PASSWORD':'a','API_KEY':'b','LOG_LEVEL':'BOGUS'})[0],'503 Service Unavailable')
    def test_routes(self):
        for path in ['/','/static/app.js','/static/style.css']: self.assertEqual(self.request(path)[0],'200 OK')
        self.assertEqual(self.request('/static/../../app.py')[0],'404 Not Found')
        self.assertEqual(self.request('/api/config',method='POST')[0],'405 Method Not Allowed')
        self.assertEqual(self.request('/api/config',method='HEAD')[2],b'')
    def test_no_store(self): self.assertEqual(self.request('/api/config')[1]['Cache-Control'],'no-store')
    def test_pod_metadata(self):
        _,_,body=self.request('/api/config',{'POD_NAME':'example-pod','POD_NAMESPACE':'dev'})
        self.assertEqual(json.loads(body)['pod'],'example-pod')
        self.assertEqual(json.loads(body)['namespace'],'dev')
if __name__=='__main__': unittest.main()
