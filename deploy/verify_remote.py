import hashlib, json
from pathlib import Path
base=Path('/srv/sites/wanxiang')
manifest=json.loads((base/'current/release.json').read_text())
failed=[]
for name,expected in manifest['files'].items():
 p=base/'current'/name
 if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=expected:failed.append(name)
assert not failed,failed
print('Release',manifest['release'],'files checked:',len(manifest['files']))
