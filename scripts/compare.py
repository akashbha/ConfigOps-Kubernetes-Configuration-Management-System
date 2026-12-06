#!/usr/bin/env python3
"""Compare tracked non-secret desired configurations (not live cluster state)."""
from pathlib import Path
import yaml
root=Path(__file__).resolve().parents[1]
configs=[yaml.safe_load((root/'ansible'/'env'/f'{name}.yml').read_text()) for name in ('dev','test','prod')]
print(f'{"SETTING":<18} {"DEV":<25} {"TEST":<25} {"PROD":<25}')
print('-'*96)
for key in configs[0]:
    print(f'{key:<18} '+ ' '.join(f'{str(c.get(key,"missing")):<25}' for c in configs))
