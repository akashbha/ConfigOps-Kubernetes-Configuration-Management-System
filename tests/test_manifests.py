import hashlib
import json
from pathlib import Path
import unittest
import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined
ROOT=Path(__file__).resolve().parents[1]
ENGINE=Environment(loader=FileSystemLoader(ROOT/'ansible/templates'),undefined=StrictUndefined,keep_trailing_newline=True)
ENGINE.filters.update(to_json=json.dumps,string=str)

def render(env, changes=None, secret_revision='123'):
    cfg=yaml.safe_load((ROOT/f'ansible/env/{env}.yml').read_text())
    cfg.update(changes or {})
    cm=ENGINE.get_template('configmap.yml.j2').render(cfg=cfg)
    context=dict(cfg=cfg, config_checksum=hashlib.sha256(cm.encode()).hexdigest(),secret_revision=secret_revision)
    return [yaml.safe_load(ENGINE.get_template(name+'.yml.j2').render(**context)) for name in ('configmap','deployment','service')]

class ManifestTests(unittest.TestCase):
    def test_environment_isolation_and_contract(self):
        for ns,replicas in [('dev',1),('test',2),('prod',3)]:
            cm,dep,svc=render(ns)
            self.assertTrue(all(x['metadata']['namespace']==ns for x in [cm,dep,svc]))
            self.assertEqual(dep['spec']['replicas'],replicas)
            self.assertEqual(cm['data']['APP_ENV'],ns)
            self.assertTrue(all(isinstance(v,str) for v in cm['data'].values()))
            self.assertFalse({'DB_PASSWORD','API_KEY'} & cm['data'].keys())
            spec=dep['spec']['template']['spec']; c=spec['containers'][0]
            self.assertEqual(c['image'],'config-app:1.0')
            self.assertIn({'configMapRef':{'name':cm['metadata']['name']}},c['envFrom'])
            self.assertIn({'secretRef':{'name':'app-secret'}},c['envFrom'])
            self.assertEqual(svc['spec']['selector'],dep['spec']['selector']['matchLabels'])
            self.assertEqual(c['readinessProbe']['httpGet']['path'],'/ready')
            self.assertEqual(c['livenessProbe']['httpGet']['path'],'/health')
            self.assertEqual(svc['spec']['ports'][0]['targetPort'],c['ports'][0]['name'])
            self.assertFalse(spec['automountServiceAccountToken'])
    def test_config_update_changes_pod_template(self):
        before=render('prod'); after=render('prod',{'log_level':'INFO'})
        self.assertNotEqual(before[1]['spec']['template']['metadata']['annotations'],after[1]['spec']['template']['metadata']['annotations'])
        self.assertEqual(before[1]['spec']['template']['spec']['containers'][0]['image'],after[1]['spec']['template']['spec']['containers'][0]['image'])
    def test_secret_rotation_changes_pod_template(self):
        before=render('dev',secret_revision='123'); after=render('dev',secret_revision='124')
        self.assertNotEqual(before[1]['spec']['template']['metadata']['annotations'],after[1]['spec']['template']['metadata']['annotations'])
        self.assertIsInstance(before[1]['spec']['template']['metadata']['annotations']['configops/secret-revision'],str)
    def test_stable_configuration(self): self.assertEqual(render('dev'),render('dev'))
    def test_production_debug_disabled(self): self.assertEqual(render('prod')[0]['data']['DEBUG_MODE'],'false')
    def test_special_characters(self): self.assertEqual(render('dev',{'app_name':'Demo: "quoted"'})[0]['data']['APP_NAME'],'Demo: "quoted"')
    def test_yaml_parse(self):
        for path in [*ROOT.glob('k8s/**/*.yaml'),*ROOT.glob('ansible/*.yml'),*ROOT.glob('.github/workflows/*.yml')]:
            self.assertTrue(list(yaml.safe_load_all(path.read_text())),str(path))
if __name__=='__main__': unittest.main()
