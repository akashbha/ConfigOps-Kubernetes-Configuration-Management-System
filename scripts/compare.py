#!/usr/bin/env python3
"""Compare tracked non-secret desired configurations (not live cluster state)."""
from pathlib import Path
import yaml
root=Path(__file__).resolve().parents[1]
configs=[yaml.safe_load((root/'ansible'/'env'/f'{name}.yml').read_text()) for name in ('dev','test','prod')]
print(f'{"SETTING":<24} {"DEV":<22} {"TEST":<22} {"PROD":<22}')
print('-' * 92)
for key in configs[0]:
    print(f'{key:<24} ' + ' '.join(f'{str(c.get(key, "missing")):<22}' for c in configs))
