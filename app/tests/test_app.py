import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import application, configuration, valid_config


class AppTest(unittest.TestCase):
    def request(self, path, env=None, method='GET'):
        status = []

        def start(s, h):
            status.append((s, dict(h)))

        with patch.dict(os.environ, env or {}, clear=True):
            body = b''.join(application({'PATH_INFO': path, 'REQUEST_METHOD': method}, start))
        return status[0][0], status[0][1], body

    def test_config_is_external(self):
        for env, level in [('dev', 'DEBUG'), ('test', 'INFO'), ('prod', 'WARNING')]:
            _, _, body = self.request('/api/config', {'APP_ENV': env, 'LOG_LEVEL': level})
            c = json.loads(body)['config']
            self.assertEqual(c['APP_ENV'], env)
            self.assertEqual(c['LOG_LEVEL'], level)

    def test_no_secret_value_leaks(self):
        for path in ['/', '/api/config', '/health', '/ready', '/static/app.js', '/favicon.ico', '/invalid']:
            _, _, body = self.request(path, {'DB_PASSWORD': 'highly-sensitive-xyz', 'API_KEY': 'another-private-abc'})
            self.assertNotIn(b'highly-sensitive-xyz', body)
            self.assertNotIn(b'another-private-abc', body)
        _, _, body = self.request('/api/config', {'DB_PASSWORD': 'abc', 'API_KEY': 'def', 'UNRELATED_SECRET': 'private'})
        self.assertEqual(json.loads(body)['secrets'], {'DB_PASSWORD': True, 'API_KEY': True})
        self.assertNotIn(b'UNRELATED_SECRET', body)

    def test_health(self):
        status, _, body = self.request('/health')
        self.assertEqual(status, '200 OK')
        self.assertEqual(json.loads(body), {'status': 'ok'})

    def test_missing_secret_not_ready(self):
        status, _, body = self.request('/ready')
        self.assertEqual(status, '503 Service Unavailable')
        payload = json.loads(body)
        self.assertFalse(payload['ready'])
        self.assertFalse(payload['checks']['secrets_present'])

    def test_configured_ready(self):
        status, _, body = self.request('/ready', {'DB_PASSWORD': 'a', 'API_KEY': 'b'})
        self.assertEqual(status, '200 OK')
        payload = json.loads(body)
        self.assertTrue(payload['ready'])
        self.assertEqual(payload['checks'], {'config_valid': True, 'secrets_present': True})

    def test_production_debug_rejected(self):
        self.assertFalse(valid_config(configuration({'APP_ENV': 'prod', 'DEBUG_MODE': 'true'})))

    def test_invalid_config_values_rejected(self):
        invalid_cases = [
            {'APP_ENV': 'staging'},
            {'LOG_LEVEL': 'BOGUS'},
            {'DEBUG_MODE': 'yes'},
            {'FEATURE_FLAG': '1'},
            {'APP_NAME': ''},
            {'APP_VERSION': ''},
            {'DB_HOST': ''},
        ]
        for env in invalid_cases:
            self.assertFalse(valid_config(configuration(env)), msg=f'Expected invalid: {env}')
            status, _, _ = self.request('/ready', {'DB_PASSWORD': 'a', 'API_KEY': 'b', **env})
            self.assertEqual(status, '503 Service Unavailable')

    def test_routes_and_favicon(self):
        for path in ['/', '/static/app.js', '/static/style.css', '/static/favicon.svg', '/favicon.ico']:
            self.assertEqual(self.request(path)[0], '200 OK', msg=path)
        status, headers, body = self.request('/favicon.ico')
        self.assertEqual(status, '200 OK')
        self.assertEqual(headers['Content-Type'], 'image/svg+xml; charset=utf-8')
        self.assertIn(b'<svg', body)
        self.assertEqual(self.request('/favicon.ico', method='HEAD')[2], b'')
        self.assertEqual(self.request('/static/../../app.py')[0], '404 Not Found')
        self.assertEqual(self.request('/api/config', method='POST')[0], '405 Method Not Allowed')
        self.assertEqual(self.request('/api/config', method='HEAD')[2], b'')

    def test_security_headers(self):
        _, headers, _ = self.request('/api/config')
        self.assertEqual(headers['Cache-Control'], 'no-store')
        self.assertEqual(headers['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(headers['Referrer-Policy'], 'no-referrer')
        self.assertIn("default-src 'self'", headers['Content-Security-Policy'])

    def test_pod_and_image_metadata(self):
        _, _, body = self.request('/api/config', {'POD_NAME': 'example-pod', 'POD_NAMESPACE': 'dev'})
        data = json.loads(body)
        self.assertEqual(data['pod'], 'example-pod')
        self.assertEqual(data['namespace'], 'dev')
        self.assertEqual(data['image'], 'config-app:1.0')
        _, _, custom = self.request('/api/config', {'APP_IMAGE': 'config-app:1.0'})
        self.assertEqual(json.loads(custom)['image'], 'config-app:1.0')


if __name__ == '__main__':
    unittest.main()
