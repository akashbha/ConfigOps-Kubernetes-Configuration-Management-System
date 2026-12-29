import io
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import EVENT_LOG, application, configuration, valid_config

BASE_SECRETS = {'DB_PASSWORD': 'demo-db-secret', 'API_KEY': 'demo-api-secret'}
ENV_PROFILES = {
    'dev': {
        'APP_ENV': 'dev',
        'APP_NAME': 'ConfigShop Dev',
        'APP_VERSION': '1.0',
        'DEBUG_MODE': 'true',
        'LOG_LEVEL': 'DEBUG',
        'DB_HOST': 'dev-db',
        'CATALOG_MODE': 'sample',
        'DISCOUNT_PERCENTAGE': '50',
        'PAYMENT_PROVIDER': 'mock',
        'FEATURE_RECOMMENDATION': 'true',
        'MAINTENANCE_MODE': 'false',
        **BASE_SECRETS,
    },
    'test': {
        'APP_ENV': 'test',
        'APP_NAME': 'ConfigShop Test',
        'APP_VERSION': '1.0',
        'DEBUG_MODE': 'false',
        'LOG_LEVEL': 'INFO',
        'DB_HOST': 'test-db',
        'CATALOG_MODE': 'test',
        'DISCOUNT_PERCENTAGE': '20',
        'PAYMENT_PROVIDER': 'sandbox',
        'FEATURE_RECOMMENDATION': 'true',
        'MAINTENANCE_MODE': 'false',
        **BASE_SECRETS,
    },
    'prod': {
        'APP_ENV': 'prod',
        'APP_NAME': 'ConfigShop',
        'APP_VERSION': '1.0',
        'DEBUG_MODE': 'false',
        'LOG_LEVEL': 'WARNING',
        'DB_HOST': 'prod-db',
        'CATALOG_MODE': 'live',
        'DISCOUNT_PERCENTAGE': '10',
        'PAYMENT_PROVIDER': 'live-sim',
        'FEATURE_RECOMMENDATION': 'false',
        'MAINTENANCE_MODE': 'false',
        **BASE_SECRETS,
    },
}


class AppTest(unittest.TestCase):
    def setUp(self):
        EVENT_LOG.clear()

    def request(self, path, env=None, method='GET', payload=None, raw_body=None):
        status = []
        if raw_body is not None:
            data = raw_body
        elif payload is not None:
            data = json.dumps(payload).encode('utf-8')
        else:
            data = b''

        def start(s, h):
            status.append((s, dict(h)))

        wsgi_env = {
            'PATH_INFO': path,
            'REQUEST_METHOD': method,
            'CONTENT_LENGTH': str(len(data)),
            'wsgi.input': io.BytesIO(data),
        }
        with patch.dict(os.environ, env or {}, clear=True):
            body = b''.join(application(wsgi_env, start))
        return status[0][0], status[0][1], body

    def test_config_is_external(self):
        for env, profile in ENV_PROFILES.items():
            _, _, body = self.request('/api/config', profile)
            payload = json.loads(body)
            self.assertEqual(payload['config']['APP_ENV'], env)
            self.assertEqual(payload['config']['DISCOUNT_PERCENTAGE'], profile['DISCOUNT_PERCENTAGE'])
            self.assertEqual(payload['config']['PAYMENT_PROVIDER'], profile['PAYMENT_PROVIDER'])

    def test_dynamic_discounts_and_catalog_visibility(self):
        # Dev: 50% off, sample catalog includes beta watch
        _, _, dev_body = self.request('/api/catalog', ENV_PROFILES['dev'])
        dev = json.loads(dev_body)
        dev_hp = next(p for p in dev['products'] if p['id'] == 'headphones')
        self.assertEqual(dev_hp['original_price_inr'], 2000)
        self.assertEqual(dev_hp['final_price_inr'], 1000)
        self.assertIn('watch', [p['id'] for p in dev['products']])
        self.assertIn('mouse', [p['id'] for p in dev['products']])
        self.assertTrue(dev['feature_recommendation'])
        self.assertGreater(len(dev['recommendations']), 0)

        # Test: 20% off, QA mouse visible, beta watch hidden
        _, _, test_body = self.request('/api/catalog', ENV_PROFILES['test'])
        test = json.loads(test_body)
        test_hp = next(p for p in test['products'] if p['id'] == 'headphones')
        self.assertEqual(test_hp['final_price_inr'], 1600)
        self.assertIn('mouse', [p['id'] for p in test['products']])
        self.assertNotIn('watch', [p['id'] for p in test['products']])

        # Prod: 10% off, only approved live items, recommendations off
        _, _, prod_body = self.request('/api/catalog', ENV_PROFILES['prod'])
        prod = json.loads(prod_body)
        prod_hp = next(p for p in prod['products'] if p['id'] == 'headphones')
        self.assertEqual(prod_hp['final_price_inr'], 1800)
        self.assertNotIn('mouse', [p['id'] for p in prod['products']])
        self.assertNotIn('watch', [p['id'] for p in prod['products']])
        self.assertFalse(prod['feature_recommendation'])
        self.assertEqual(prod['recommendations'], [])

        # Dynamic sale update without code change: prod 10% -> 30%
        sale_env = {**ENV_PROFILES['prod'], 'DISCOUNT_PERCENTAGE': '30'}
        _, _, sale_body = self.request('/api/catalog', sale_env)
        sale_hp = next(p for p in json.loads(sale_body)['products'] if p['id'] == 'headphones')
        self.assertEqual(sale_hp['final_price_inr'], 1400)
        self.assertEqual(sale_hp['savings_inr'], 600)

    def test_checkout_respects_environment_pricing_and_catalog(self):
        # Prod checkout at 10% off for qty 2 headphones (2 * 1800 = 3600)
        status, _, body = self.request('/api/checkout', ENV_PROFILES['prod'], method='POST', payload={'product_id': 'headphones', 'quantity': 2})
        self.assertEqual(status, '200 OK')
        order = json.loads(body)
        self.assertTrue(order['simulated'])
        self.assertEqual(order['payment_provider'], 'live-sim')
        self.assertEqual(order['subtotal_inr'], 4000)
        self.assertEqual(order['discount_amount_inr'], 400)
        self.assertEqual(order['total_inr'], 3600)
        self.assertTrue(order['order_id'].startswith('PRD-SIM-'))

        # Beta product cannot be purchased in prod
        status, _, body = self.request('/api/checkout', ENV_PROFILES['prod'], method='POST', payload={'product_id': 'watch', 'quantity': 1})
        self.assertEqual(status, '404 Not Found')
        err = json.loads(body)
        self.assertEqual(err['error_mode'], 'friendly')
        self.assertNotIn('debug', err)

        # Dev checkout returns detailed debug payload on error
        status, _, body = self.request('/api/checkout', ENV_PROFILES['dev'], method='POST', payload={'product_id': 'headphones', 'quantity': 99})
        self.assertEqual(status, '400 Bad Request')
        dev_err = json.loads(body)
        self.assertEqual(dev_err['error_mode'], 'detailed')
        self.assertIn('debug', dev_err)

        # Test checkout returns controlled error with reference ID
        status, _, body = self.request('/api/checkout', ENV_PROFILES['test'], method='POST', payload={'product_id': 'headphones', 'quantity': 99})
        self.assertEqual(status, '400 Bad Request')
        test_err = json.loads(body)
        self.assertEqual(test_err['error_mode'], 'controlled')
        self.assertIn('reference', test_err)
        self.assertNotIn('debug', test_err)

    def test_maintenance_mode_blocks_checkout_but_stays_ready(self):
        maint_env = {**ENV_PROFILES['prod'], 'MAINTENANCE_MODE': 'true'}
        ready_status, _, ready_body = self.request('/ready', maint_env)
        self.assertEqual(ready_status, '200 OK')
        self.assertTrue(json.loads(ready_body)['maintenance_mode'])

        co_status, _, co_body = self.request('/api/checkout', maint_env, method='POST', payload={'product_id': 'headphones', 'quantity': 1})
        self.assertEqual(co_status, '503 Service Unavailable')
        err = json.loads(co_body)
        self.assertEqual(err['code'], 'MAINTENANCE_MODE')
        self.assertNotIn('debug', err)

    def test_log_levels_filter_runtime_logs(self):
        _, _, dev_body = self.request('/api/config', ENV_PROFILES['dev'])
        dev_levels = {entry['level'] for entry in json.loads(dev_body)['logs']}
        self.assertIn('DEBUG', dev_levels)
        self.assertIn('INFO', dev_levels)

        _, _, prod_body = self.request('/api/config', ENV_PROFILES['prod'])
        prod_levels = {entry['level'] for entry in json.loads(prod_body)['logs']}
        self.assertNotIn('DEBUG', prod_levels)
        self.assertNotIn('INFO', prod_levels)
        self.assertIn('WARNING', prod_levels)

    def test_no_secret_value_leaks(self):
        secret_env = {
            **ENV_PROFILES['dev'],
            'DB_PASSWORD': 'highly-sensitive-xyz',
            'API_KEY': 'another-private-abc',
            'UNRELATED_SECRET': 'private-unrelated',
        }
        for path in ['/', '/api/config', '/api/catalog', '/health', '/ready', '/static/app.js', '/favicon.ico', '/invalid']:
            _, _, body = self.request(path, secret_env)
            self.assertNotIn(b'highly-sensitive-xyz', body)
            self.assertNotIn(b'another-private-abc', body)
            self.assertNotIn(b'private-unrelated', body)
        _, _, co_body = self.request('/api/checkout', secret_env, method='POST', payload={'product_id': 'headphones', 'quantity': 1})
        self.assertNotIn(b'highly-sensitive-xyz', co_body)
        self.assertNotIn(b'another-private-abc', co_body)
        _, _, cfg_body = self.request('/api/config', secret_env)
        self.assertEqual(json.loads(cfg_body)['secrets'], {'DB_PASSWORD': True, 'API_KEY': True})

    def test_health_and_readiness(self):
        status, _, body = self.request('/health')
        self.assertEqual(status, '200 OK')
        self.assertEqual(json.loads(body), {'status': 'ok'})

        status, _, body = self.request('/ready')
        self.assertEqual(status, '503 Service Unavailable')
        self.assertFalse(json.loads(body)['checks']['secrets_present'])

        status, _, body = self.request('/ready', ENV_PROFILES['prod'])
        self.assertEqual(status, '200 OK')
        self.assertTrue(json.loads(body)['ready'])

    def test_invalid_config_values_rejected(self):
        invalid_cases = [
            {'APP_ENV': 'staging'},
            {'LOG_LEVEL': 'BOGUS'},
            {'DEBUG_MODE': 'yes'},
            {'FEATURE_RECOMMENDATION': '1'},
            {'MAINTENANCE_MODE': 'on'},
            {'CATALOG_MODE': 'unknown'},
            {'PAYMENT_PROVIDER': 'crypto'},
            {'DISCOUNT_PERCENTAGE': '150'},
            {'DISCOUNT_PERCENTAGE': '95'},
            {'DISCOUNT_PERCENTAGE': '-10'},
            {'DISCOUNT_PERCENTAGE': 'fifty'},
            {'APP_ENV': 'prod', 'DEBUG_MODE': 'true'},
            {'APP_ENV': 'prod', 'PAYMENT_PROVIDER': 'mock'},
            {'APP_NAME': ''},
            {'APP_VERSION': ''},
            {'DB_HOST': ''},
        ]
        for env in invalid_cases:
            self.assertFalse(valid_config(configuration(env)), msg=f'Expected invalid: {env}')
            status, _, _ = self.request('/ready', {**BASE_SECRETS, **env})
            self.assertEqual(status, '503 Service Unavailable')

    def test_checkout_body_validation_and_limits(self):
        status, _, _ = self.request('/api/checkout', ENV_PROFILES['dev'], method='POST', raw_body=b'x' * 5000)
        self.assertEqual(status, '413 Payload Too Large')
        status, _, _ = self.request('/api/checkout', ENV_PROFILES['dev'], method='POST', raw_body=b'{not-json')
        self.assertEqual(status, '400 Bad Request')
        status, headers, _ = self.request('/api/checkout', ENV_PROFILES['dev'], method='GET')
        self.assertEqual(status, '405 Method Not Allowed')
        self.assertEqual(headers['Allow'], 'POST')
        status, _, _ = self.request('/api/checkout', ENV_PROFILES['dev'], method='POST', payload={'product_id': 'headphones', 'quantity': True})
        self.assertEqual(status, '400 Bad Request')

    def test_routes_assets_and_security_headers(self):
        for path in [
            '/',
            '/static/app.js',
            '/static/style.css',
            '/static/favicon.svg',
            '/favicon.ico',
            '/static/products/headphones.jpg',
            '/static/products/speaker.jpg',
            '/static/products/case.jpg',
            '/static/products/keyboard.jpg',
            '/static/products/mouse.jpg',
            '/static/products/watch.jpg',
            '/static/fonts/ibm-plex-sans-400.woff2',
            '/static/fonts/ibm-plex-sans-600.woff2',
            '/static/fonts/ibm-plex-mono-400.woff2',
        ]:
            status, headers, _ = self.request(path)
            self.assertEqual(status, '200 OK', msg=path)
            self.assertEqual(headers['Cache-Control'], 'no-store')
            self.assertEqual(headers['X-Content-Type-Options'], 'nosniff')
            self.assertEqual(headers['Referrer-Policy'], 'no-referrer')
            self.assertIn("default-src 'self'", headers['Content-Security-Policy'])

        self.assertEqual(self.request('/static/../../app.py')[0], '404 Not Found')
        self.assertEqual(self.request('/api/config', method='POST')[0], '405 Method Not Allowed')
        self.assertEqual(self.request('/api/config', method='HEAD')[2], b'')
        self.assertEqual(self.request('/favicon.ico', method='HEAD')[2], b'')

    def test_pod_and_image_metadata(self):
        env = {**ENV_PROFILES['dev'], 'POD_NAME': 'example-pod', 'POD_NAMESPACE': 'dev', 'APP_IMAGE': 'config-app:2.0'}
        _, _, body = self.request('/api/config', env)
        data = json.loads(body)
        self.assertEqual(data['pod'], 'example-pod')
        self.assertEqual(data['namespace'], 'dev')
        self.assertEqual(data['image'], 'config-app:2.0')


if __name__ == '__main__':
    unittest.main()
