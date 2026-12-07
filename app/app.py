"""ConfigOps: dependency-free WSGI application. Never return secret values."""
import json
import logging
import os
from pathlib import Path
from wsgiref.simple_server import make_server

STATIC = Path(__file__).parent / 'static'
PUBLIC = {
    'APP_NAME': 'ConfigOps', 'APP_ENV': 'local', 'APP_VERSION': '1.0',
    'DEBUG_MODE': 'false', 'LOG_LEVEL': 'INFO', 'DB_HOST': 'not-configured',
    'FEATURE_FLAG': 'false',
}
SECRET_KEYS = ('DB_PASSWORD', 'API_KEY')
LOG = logging.getLogger('configops')
logging.basicConfig(level=logging.INFO)


def configuration(environ=None):
    source = os.environ if environ is None else environ
    config = {k: source.get(k, default) for k, default in PUBLIC.items()}
    return {
        'config': config,
        'secrets': {key: bool(source.get(key)) for key in SECRET_KEYS},
        'pod': source.get('POD_NAME', 'local-container'),
        'namespace': source.get('POD_NAMESPACE', 'local'),
        'image': source.get('APP_IMAGE', 'config-app:1.0'),
    }


def valid_config(data):
    c = data['config']
    return (c['APP_ENV'] in ('dev', 'test', 'prod', 'local')
            and c['LOG_LEVEL'] in ('DEBUG', 'INFO', 'WARNING', 'ERROR')
            and all(c[key] in ('true', 'false') for key in ('DEBUG_MODE', 'FEATURE_FLAG'))
            and bool(c['APP_NAME'] and c['APP_VERSION'] and c['DB_HOST'])
            and not (c['APP_ENV'] == 'prod' and c['DEBUG_MODE'] == 'true'))


def application(environ, start_response):
    path = environ.get('PATH_INFO', '/')
    method = environ.get('REQUEST_METHOD', 'GET')
    data = configuration()
    c = data['config']
    LOG.setLevel(getattr(logging, c['LOG_LEVEL'], logging.INFO))
    LOG.debug('Request: %s', path if path in ('/', '/api/config', '/health', '/ready') else 'other')
    status = '200 OK'
    content_type = 'application/json; charset=utf-8'
    if method not in ('GET', 'HEAD'):
        status, body = '405 Method Not Allowed', {'error': 'Method not allowed'}
    elif path == '/health':
        body = {'status': 'ok'}
    elif path == '/ready':
        config_ok = valid_config(data)
        secrets_ok = all(data['secrets'].values())
        ready = config_ok and secrets_ok
        status = '200 OK' if ready else '503 Service Unavailable'
        body = {'ready': ready, 'checks': {'config_valid': config_ok, 'secrets_present': secrets_ok}}
    elif path == '/api/config':
        body = data
    elif path in ('/', '/static/style.css', '/static/app.js', '/static/favicon.svg', '/favicon.ico'):
        filename, content_type = {
            '/': ('index.html', 'text/html; charset=utf-8'),
            '/static/style.css': ('style.css', 'text/css; charset=utf-8'),
            '/static/app.js': ('app.js', 'text/javascript; charset=utf-8'),
            '/static/favicon.svg': ('favicon.svg', 'image/svg+xml; charset=utf-8'),
            '/favicon.ico': ('favicon.svg', 'image/svg+xml; charset=utf-8'),
        }[path]
        body = (STATIC / filename).read_bytes()
    else:
        status, body = '404 Not Found', {'error': 'Not found'}
    if not isinstance(body, bytes):
        body = json.dumps(body, separators=(',', ':')).encode('utf-8')
    headers = [('Content-Type', content_type), ('Content-Length', str(len(body))),
               ('Cache-Control', 'no-store'), ('X-Content-Type-Options', 'nosniff'),
               ('Referrer-Policy', 'no-referrer'),
               ('Content-Security-Policy', "default-src 'self'; frame-ancestors 'none'; base-uri 'none'")]
    if status.startswith('405'):
        headers.append(('Allow', 'GET, HEAD'))
    start_response(status, headers)
    return [b'' if method == 'HEAD' else body]


if __name__ == '__main__':
    with make_server('127.0.0.1', 5000, application) as server:
        print('Local preview: http://127.0.0.1:5000', flush=True)
        server.serve_forever()
