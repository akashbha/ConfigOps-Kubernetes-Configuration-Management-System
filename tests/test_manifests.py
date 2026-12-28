import hashlib
import json
from pathlib import Path
import unittest
import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Environment(
    loader=FileSystemLoader(ROOT / 'ansible/templates'),
    undefined=StrictUndefined,
    keep_trailing_newline=True,
)
ENGINE.filters.update(to_json=json.dumps, string=str)


def render(env, changes=None, secret_revision='123', image_repo='config-app', image_tag=None):
    cfg = yaml.safe_load((ROOT / f'ansible/env/{env}.yml').read_text(encoding='utf-8'))
    cfg.update(changes or {})
    tag = image_tag if image_tag is not None else cfg['image_tag']
    app_image = f'{image_repo}:{tag}'
    cm = ENGINE.get_template('configmap.yml.j2').render(cfg=cfg)
    context = dict(
        cfg=cfg,
        config_checksum=hashlib.sha256(cm.encode()).hexdigest(),
        secret_revision=secret_revision,
        app_image=app_image,
        image_pull_policy='IfNotPresent',
    )
    return [yaml.safe_load(ENGINE.get_template(name + '.yml.j2').render(**context)) for name in ('configmap', 'deployment', 'service')]


class ManifestTests(unittest.TestCase):
    def test_environment_isolation_and_contract(self):
        expected = [
            ('dev', 1, '50', 'mock', 'sample', 'true'),
            ('test', 2, '20', 'sandbox', 'test', 'true'),
            ('prod', 3, '10', 'live-sim', 'live', 'false'),
        ]
        for ns, replicas, discount, payment, catalog, rec in expected:
            cm, dep, svc = render(ns)
            self.assertTrue(all(x['metadata']['namespace'] == ns for x in [cm, dep, svc]))
            self.assertEqual(dep['spec']['replicas'], replicas)
            self.assertEqual(cm['data']['APP_ENV'], ns)
            self.assertEqual(cm['data']['DISCOUNT_PERCENTAGE'], discount)
            self.assertEqual(cm['data']['PAYMENT_PROVIDER'], payment)
            self.assertEqual(cm['data']['CATALOG_MODE'], catalog)
            self.assertEqual(cm['data']['FEATURE_RECOMMENDATION'], rec)
            self.assertEqual(cm['data']['MAINTENANCE_MODE'], 'false')
            self.assertTrue(all(isinstance(v, str) for v in cm['data'].values()))
            self.assertFalse({'DB_PASSWORD', 'API_KEY'} & cm['data'].keys())
            spec = dep['spec']['template']['spec']
            c = spec['containers'][0]
            self.assertEqual(c['image'], 'config-app:1.0')
            self.assertIn({'name': 'APP_IMAGE', 'value': 'config-app:1.0'}, c['env'])
            self.assertIn({'configMapRef': {'name': cm['metadata']['name']}}, c['envFrom'])
            self.assertIn({'secretRef': {'name': 'app-secret'}}, c['envFrom'])
            self.assertEqual(svc['spec']['selector'], dep['spec']['selector']['matchLabels'])
            self.assertEqual(c['readinessProbe']['httpGet']['path'], '/ready')
            self.assertEqual(c['livenessProbe']['httpGet']['path'], '/health')
            self.assertEqual(svc['spec']['ports'][0]['targetPort'], c['ports'][0]['name'])
            self.assertFalse(spec['automountServiceAccountToken'])

    def test_config_update_changes_pod_template(self):
        before = render('prod')
        after = render('prod', {'discount_percentage': '30'})
        self.assertNotEqual(
            before[1]['spec']['template']['metadata']['annotations'],
            after[1]['spec']['template']['metadata']['annotations'],
        )
        self.assertEqual(
            before[1]['spec']['template']['spec']['containers'][0]['image'],
            after[1]['spec']['template']['spec']['containers'][0]['image'],
        )
        self.assertEqual(after[0]['data']['DISCOUNT_PERCENTAGE'], '30')

    def test_image_tag_override_updates_deployment_and_env(self):
        _, dep, _ = render('test', image_repo='ghcr.io/example/config-app', image_tag='2.0')
        c = dep['spec']['template']['spec']['containers'][0]
        self.assertEqual(c['image'], 'ghcr.io/example/config-app:2.0')
        self.assertIn({'name': 'APP_IMAGE', 'value': 'ghcr.io/example/config-app:2.0'}, c['env'])

    def test_secret_rotation_changes_pod_template(self):
        before = render('dev', secret_revision='123')
        after = render('dev', secret_revision='124')
        self.assertNotEqual(
            before[1]['spec']['template']['metadata']['annotations'],
            after[1]['spec']['template']['metadata']['annotations'],
        )
        self.assertIsInstance(before[1]['spec']['template']['metadata']['annotations']['configops/secret-revision'], str)

    def test_stable_configuration(self):
        self.assertEqual(render('dev'), render('dev'))

    def test_production_guardrails(self):
        prod_cm = render('prod')[0]['data']
        self.assertEqual(prod_cm['DEBUG_MODE'], 'false')
        self.assertEqual(prod_cm['PAYMENT_PROVIDER'], 'live-sim')
        self.assertEqual(prod_cm['CATALOG_MODE'], 'live')
        self.assertEqual(prod_cm['FEATURE_RECOMMENDATION'], 'false')

    def test_special_characters(self):
        self.assertEqual(
            render('dev', {'app_name': 'ConfigShop: "quoted"'})[0]['data']['APP_NAME'],
            'ConfigShop: "quoted"',
        )

    def test_manual_demo_checksum_matches_configmap(self):
        cm_path = ROOT / 'k8s/manual-demo/configmap.yaml'
        dep_path = ROOT / 'k8s/manual-demo/deployment.yaml'
        digest = hashlib.sha256(cm_path.read_text(encoding='utf-8').replace('\r\n', '\n').encode('utf-8')).hexdigest()
        dep = yaml.safe_load(dep_path.read_text(encoding='utf-8'))
        self.assertEqual(dep['spec']['template']['metadata']['annotations']['configops/config-checksum'], digest)

    def test_yaml_parse(self):
        for path in [*ROOT.glob('k8s/**/*.yaml'), *ROOT.glob('ansible/*.yml'), *ROOT.glob('ansible/env/*.yml'), *ROOT.glob('.github/workflows/*.yml')]:
            self.assertTrue(list(yaml.safe_load_all(path.read_text(encoding='utf-8'))), str(path))


if __name__ == '__main__':
    unittest.main()
