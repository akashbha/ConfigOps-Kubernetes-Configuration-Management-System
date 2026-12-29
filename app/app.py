"""ConfigOps / ConfigShop: dependency-free WSGI e-commerce app. Never return secret values."""
from collections import deque
import json
import logging
import os
from pathlib import Path
import re
import secrets
from datetime import datetime, timezone
from wsgiref.simple_server import make_server

BASE_DIR = Path(__file__).parent
STATIC = BASE_DIR / 'static'
CATALOG = json.loads((BASE_DIR / 'products.json').read_text(encoding='utf-8'))
MAX_BODY_BYTES = 4096

PUBLIC = {
    'APP_NAME': 'ConfigShop',
    'APP_ENV': 'local',
    'APP_VERSION': '1.0',
    'DEBUG_MODE': 'false',
    'LOG_LEVEL': 'INFO',
    'DB_HOST': 'not-configured',
    'CATALOG_MODE': 'sample',
    'DISCOUNT_PERCENTAGE': '0',
    'PAYMENT_PROVIDER': 'mock',
    'FEATURE_RECOMMENDATION': 'false',
    'MAINTENANCE_MODE': 'false',
}
SECRET_KEYS = ('DB_PASSWORD', 'API_KEY')
LEVEL_ORDER = {'DEBUG': 10, 'INFO': 20, 'WARNING': 30, 'ERROR': 40}
CATALOG_LABELS = {
    'sample': 'Sample catalogue (includes beta items)',
    'test': 'Test catalogue (approved + QA stage)',
    'live': 'Customer-facing catalogue (approved only)',
}
PAYMENT_LABELS = {
    'mock': 'Mock payment (dev simulation)',
    'sandbox': 'Sandbox payment gateway (test)',
    'live-sim': 'Live-mode simulation (no real charge)',
}
ORDER_PREFIX = {'mock': 'DEV-MOCK', 'sandbox': 'TST-SBX', 'live-sim': 'PRD-SIM'}

STATIC_ROUTES = {
    '/': (STATIC / 'index.html', 'text/html; charset=utf-8'),
    '/static/style.css': (STATIC / 'style.css', 'text/css; charset=utf-8'),
    '/static/app.js': (STATIC / 'app.js', 'text/javascript; charset=utf-8'),
    '/static/favicon.svg': (STATIC / 'favicon.svg', 'image/svg+xml; charset=utf-8'),
    '/favicon.ico': (STATIC / 'favicon.svg', 'image/svg+xml; charset=utf-8'),
}
MIME_TYPES = {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.svg': 'image/svg+xml; charset=utf-8', '.woff2': 'font/woff2'}
for product in CATALOG:
    img_path = product['image']
    suffix = Path(img_path).suffix.lower()
    STATIC_ROUTES[img_path] = (STATIC / img_path.removeprefix('/static/'), MIME_TYPES.get(suffix, 'application/octet-stream'))
for font_file in sorted((STATIC / 'fonts').glob('*.woff2')):
    STATIC_ROUTES[f'/static/fonts/{font_file.name}'] = (font_file, 'font/woff2')

LOG = logging.getLogger('configops')
logging.basicConfig(level=logging.INFO)
EVENT_LOG = deque(maxlen=8)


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


def valid_discount(raw):
    if not isinstance(raw, str) or not re.fullmatch(r'[0-9]{1,2}', raw):
        return False
    return 0 <= int(raw) <= 90


def valid_config(data):
    c = data['config']
    return (
        c['APP_ENV'] in ('dev', 'test', 'prod', 'local')
        and c['LOG_LEVEL'] in LEVEL_ORDER
        and all(c[key] in ('true', 'false') for key in ('DEBUG_MODE', 'FEATURE_RECOMMENDATION', 'MAINTENANCE_MODE'))
        and c['CATALOG_MODE'] in CATALOG_LABELS
        and c['PAYMENT_PROVIDER'] in PAYMENT_LABELS
        and valid_discount(c['DISCOUNT_PERCENTAGE'])
        and bool(c['APP_NAME'] and c['APP_VERSION'] and c['DB_HOST'])
        and not (c['APP_ENV'] == 'prod' and c['DEBUG_MODE'] == 'true')
        and not (c['APP_ENV'] == 'prod' and c['PAYMENT_PROVIDER'] == 'mock')
    )


def error_mode(config):
    if config['DEBUG_MODE'] == 'true' or config['APP_ENV'] == 'dev':
        return 'detailed'
    if config['APP_ENV'] == 'test':
        return 'controlled'
    return 'friendly'


def parse_discount(config):
    return int(config['DISCOUNT_PERCENTAGE']) if valid_discount(config['DISCOUNT_PERCENTAGE']) else 0


def price_item(product, discount_pct):
    original = product['price_inr']
    final = round(original * (100 - discount_pct) / 100)
    return {
        'id': product['id'],
        'name': product['name'],
        'category': product['category'],
        'description': product['description'],
        'image': product['image'],
        'badge': product['badge'],
        'recommended': product['recommended'],
        'original_price_inr': original,
        'discount_percentage': discount_pct,
        'final_price_inr': final,
        'savings_inr': original - final,
    }


def build_catalog(data):
    c = data['config']
    mode = c['CATALOG_MODE'] if c['CATALOG_MODE'] in CATALOG_LABELS else 'live'
    pct = parse_discount(c)
    rec_enabled = c['FEATURE_RECOMMENDATION'] == 'true'
    visible = [price_item(item, pct) for item in CATALOG if mode in item['environments']]
    recommendations = [item for item in visible if item['recommended']] if rec_enabled else []
    return {
        'catalog_mode': mode,
        'catalog_label': CATALOG_LABELS[mode],
        'currency': 'INR',
        'currency_symbol': '₹',
        'discount_percentage': pct,
        'payment_provider': c['PAYMENT_PROVIDER'],
        'payment_label': PAYMENT_LABELS.get(c['PAYMENT_PROVIDER'], 'Unknown'),
        'feature_recommendation': rec_enabled,
        'maintenance_mode': c['MAINTENANCE_MODE'] == 'true',
        'products': visible,
        'recommendations': recommendations,
    }


def format_error(data, code, friendly_msg, controlled_msg, detail_msg, extra=None):
    mode = error_mode(data['config'])
    if mode == 'detailed':
        payload = {
            'error': detail_msg,
            'code': code,
            'error_mode': mode,
            'debug': {
                'environment': data['config']['APP_ENV'],
                'pod': data['pod'],
                'namespace': data['namespace'],
                'payment_provider': data['config']['PAYMENT_PROVIDER'],
                'maintenance_mode': data['config']['MAINTENANCE_MODE'],
                'discount_percentage': data['config']['DISCOUNT_PERCENTAGE'],
                **(extra or {}),
            },
        }
    elif mode == 'controlled':
        payload = {
            'error': controlled_msg,
            'code': code,
            'error_mode': mode,
            'reference': f'REF-{secrets.token_hex(3).upper()}',
        }
    else:
        payload = {
            'error': friendly_msg,
            'code': code,
            'error_mode': mode,
        }
    return payload


def runtime_logs(data):
    c = data['config']
    threshold = LEVEL_ORDER.get(c['LOG_LEVEL'], 20)
    entries = [
        ('DEBUG', f"Environment '{c['APP_ENV']}' loaded on pod {data['pod']}"),
        ('DEBUG', f"Discount configuration applied: {c['DISCOUNT_PERCENTAGE']}%"),
        ('DEBUG', f"Catalog mode active: {c['CATALOG_MODE']}"),
        ('INFO', f"Payment provider active: {c['PAYMENT_PROVIDER']}"),
        ('INFO', f"Recommendation feature flag: {c['FEATURE_RECOMMENDATION']}"),
    ]
    if c['MAINTENANCE_MODE'] == 'true':
        entries.append(('WARNING', 'Maintenance mode is ENABLED — checkout requests return 503'))
    if c['APP_ENV'] == 'prod':
        entries.append(('WARNING', 'Production guard active — debug diagnostics disabled'))
    if not all(data['secrets'].values()):
        entries.append(('ERROR', 'One or more required Secrets are missing'))
    if not valid_config(data):
        entries.append(('ERROR', 'Configuration validation failed — check /ready'))
    entries.extend(list(EVENT_LOG))
    return [
        {'level': lvl, 'message': msg}
        for lvl, msg in entries
        if LEVEL_ORDER.get(lvl, 20) >= threshold
    ]


def record_event(level, message):
    EVENT_LOG.append((level, message))
    LOG.log(LEVEL_ORDER.get(level, logging.INFO), message)


def read_json_body(environ):
    raw_len = environ.get('CONTENT_LENGTH') or '0'
    try:
        length = int(raw_len)
    except ValueError:
        return None, 'invalid_length'
    if length < 0 or length > MAX_BODY_BYTES:
        return None, 'too_large'
    raw = environ['wsgi.input'].read(length) if length > 0 else b''
    if not raw:
        return None, 'empty'
    try:
        payload = json.loads(raw.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, 'invalid_json'
    if not isinstance(payload, dict):
        return None, 'invalid_json'
    return payload, None


def handle_checkout(environ, data):
    c = data['config']
    if c['MAINTENANCE_MODE'] == 'true':
        record_event('WARNING', 'Checkout blocked: maintenance mode active')
        return '503 Service Unavailable', format_error(
            data,
            'MAINTENANCE_MODE',
            'ConfigShop is undergoing scheduled maintenance. Please check back shortly.',
            'Checkout temporarily disabled due to maintenance mode.',
            'HTTP 503: POST /api/checkout rejected because MAINTENANCE_MODE=true in ConfigMap.',
            {'rule': 'MAINTENANCE_MODE == "true"'},
        )
    if not valid_config(data):
        record_event('ERROR', 'Checkout rejected: invalid runtime configuration')
        return '503 Service Unavailable', format_error(
            data,
            'INVALID_CONFIG',
            'Checkout is temporarily unavailable. Please try again later.',
            'Checkout blocked because environment configuration failed validation.',
            'HTTP 503: Runtime config validation failed. Inspect ConfigMap values.',
        )
    if not all(data['secrets'].values()):
        record_event('ERROR', 'Checkout rejected: required payment or DB secret missing')
        return '503 Service Unavailable', format_error(
            data,
            'MISSING_SECRET',
            'Payment service is temporarily unavailable. Please try again later.',
            'Checkout blocked: required Secret keys are not configured.',
            'HTTP 503: DB_PASSWORD or API_KEY missing from app-secret.',
            {'missing_keys': [k for k, present in data['secrets'].items() if not present]},
        )

    payload, err = read_json_body(environ)
    if err == 'too_large':
        return '413 Payload Too Large', format_error(
            data,
            'PAYLOAD_TOO_LARGE',
            'Request could not be processed.',
            'Request body exceeds 4096 bytes.',
            'HTTP 413: Payload exceeded MAX_BODY_BYTES=4096.',
        )
    if err:
        return '400 Bad Request', format_error(
            data,
            'INVALID_REQUEST',
            'Please select a valid product and quantity.',
            f'Invalid checkout payload ({err}).',
            f'HTTP 400: Failed to parse checkout JSON ({err}).',
        )

    product_id = payload.get('product_id')
    quantity = payload.get('quantity', 1)
    if not isinstance(product_id, str) or not product_id:
        return '400 Bad Request', format_error(
            data,
            'INVALID_PRODUCT',
            'Please select a valid product.',
            'Missing or invalid product_id.',
            'HTTP 400: Field product_id must be a non-empty string.',
        )
    if isinstance(quantity, bool) or not isinstance(quantity, int) or not (1 <= quantity <= 10):
        return '400 Bad Request', format_error(
            data,
            'INVALID_QUANTITY',
            'Please choose a quantity between 1 and 10.',
            'Quantity must be an integer from 1 to 10.',
            f'HTTP 400: Received invalid quantity={quantity!r}; expected int in [1, 10].',
        )

    mode = c['CATALOG_MODE']
    item = next((p for p in CATALOG if p['id'] == product_id and mode in p['environments']), None)
    if item is None:
        return '404 Not Found', format_error(
            data,
            'PRODUCT_UNAVAILABLE',
            'This product is currently unavailable.',
            f"Product '{product_id}' is not enabled in catalog mode '{mode}'.",
            f"HTTP 404: Product '{product_id}' is absent or gated out of CATALOG_MODE='{mode}'.",
            {'requested_product': product_id, 'catalog_mode': mode},
        )

    pct = parse_discount(c)
    priced = price_item(item, pct)
    subtotal = priced['original_price_inr'] * quantity
    total = priced['final_price_inr'] * quantity
    provider = c['PAYMENT_PROVIDER']
    order_id = f"{ORDER_PREFIX.get(provider, 'ORD')}-{secrets.token_hex(3).upper()}"
    record_event('INFO', f"Simulated order {order_id} processed via {provider} ({pct}% off)")

    return '200 OK', {
        'status': 'confirmed',
        'simulated': True,
        'order_id': order_id,
        'timestamp': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'product_id': priced['id'],
        'product_name': priced['name'],
        'quantity': quantity,
        'unit_original_inr': priced['original_price_inr'],
        'unit_final_inr': priced['final_price_inr'],
        'subtotal_inr': subtotal,
        'discount_percentage': pct,
        'discount_amount_inr': subtotal - total,
        'total_inr': total,
        'currency_symbol': '₹',
        'payment_provider': provider,
        'payment_label': PAYMENT_LABELS[provider],
        'environment': c['APP_ENV'],
        'message': f"Order {order_id} confirmed via {PAYMENT_LABELS[provider]}.",
    }


def application(environ, start_response):
    path = environ.get('PATH_INFO', '/')
    method = environ.get('REQUEST_METHOD', 'GET')
    data = configuration()
    c = data['config']
    LOG.setLevel(LEVEL_ORDER.get(c['LOG_LEVEL'], logging.INFO))
    LOG.debug('Request: %s %s', method, path if path in ('/', '/api/config', '/api/catalog', '/api/checkout', '/health', '/ready') else 'other')

    status = '200 OK'
    content_type = 'application/json; charset=utf-8'
    allow = None

    if path == '/api/checkout':
        if method != 'POST':
            status, body, allow = '405 Method Not Allowed', {'error': 'Method not allowed'}, 'POST'
        else:
            status, body = handle_checkout(environ, data)
    elif method not in ('GET', 'HEAD'):
        status, body, allow = '405 Method Not Allowed', {'error': 'Method not allowed'}, 'GET, HEAD'
    elif path == '/health':
        body = {'status': 'ok'}
    elif path == '/ready':
        config_ok = valid_config(data)
        secrets_ok = all(data['secrets'].values())
        ready = config_ok and secrets_ok
        status = '200 OK' if ready else '503 Service Unavailable'
        body = {
            'ready': ready,
            'maintenance_mode': c['MAINTENANCE_MODE'] == 'true',
            'checks': {'config_valid': config_ok, 'secrets_present': secrets_ok},
        }
    elif path == '/api/config':
        body = {
            **data,
            'error_mode': error_mode(c),
            'payment_label': PAYMENT_LABELS.get(c['PAYMENT_PROVIDER'], 'Unknown'),
            'catalog_label': CATALOG_LABELS.get(c['CATALOG_MODE'], 'Unknown'),
            'logs': runtime_logs(data),
        }
    elif path == '/api/catalog':
        body = build_catalog(data)
    elif path in STATIC_ROUTES:
        file_path, content_type = STATIC_ROUTES[path]
        body = file_path.read_bytes()
    else:
        status, body = '404 Not Found', format_error(
            data,
            'NOT_FOUND',
            'The requested page was not found.',
            f'Route {path} not found.',
            f'HTTP 404: No handler registered for {method} {path}.',
        )

    if not isinstance(body, bytes):
        body = json.dumps(body, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    headers = [
        ('Content-Type', content_type),
        ('Content-Length', str(len(body))),
        ('Cache-Control', 'no-store'),
        ('X-Content-Type-Options', 'nosniff'),
        ('Referrer-Policy', 'no-referrer'),
        ('Content-Security-Policy', "default-src 'self'; frame-ancestors 'none'; base-uri 'none'"),
    ]
    if allow:
        headers.append(('Allow', allow))
    start_response(status, headers)
    return [b'' if method == 'HEAD' else body]


if __name__ == '__main__':
    port = int(os.environ.get('PORT', '5000'))
    with make_server('127.0.0.1', port, application) as server:
        print(f'ConfigShop preview: http://127.0.0.1:{port}', flush=True)
        server.serve_forever()
