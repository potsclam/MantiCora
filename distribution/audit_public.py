# SPDX-License-Identifier: GPL-3.0-only
"""Read-only check of publishable source files. Never uploads or prints secrets."""
import ast,json,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
EXCLUDED={'.git','.venv','venv','__pycache__','build','dist','Windows','work-local-test'}
FORBIDDEN={'.exe','.dll','.pyd','.msi','.whl','.sqlite','.sqlite3','.db','.ab1','.fasta','.fastq','.fq','.gb','.gbk','.pfx','.p12','.pem','.key','.log'}
RULES={
 'private_key':r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',
 'github_token':r'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})',
 'aws_key':r'AKIA[A-Z0-9]{16}',
 'openai_key':r'sk-(?:proj-)?[A-Za-z0-9_-]{40,}',
 'personal_windows_path':r'(?i)[a-z]:[\\/]+Users[\\/]+(?!Public\b|Default\b)[A-Za-z0-9_. -]+[\\/]',
}
def files():
 if (ROOT/'.git').exists():
  result=subprocess.run(['git','ls-files','--cached','--others','--exclude-standard','-z'],cwd=ROOT,capture_output=True,check=True)
  return [ROOT/n for n in sorted(set(result.stdout.decode('utf-8').split('\0'))-set(['']))]
 return [p for p in ROOT.rglob('*') if p.is_file() and not any(x in EXCLUDED for x in p.relative_to(ROOT).parts)]
def check():
 issues=[];items=files()
 for p in items:
  rel=p.relative_to(ROOT).as_posix()
  if p.is_symlink():issues.append((rel,'symlink'));continue
  if not p.exists():issues.append((rel,'tracked_missing'));continue
  if p.suffix.lower() in FORBIDDEN or p.name.endswith('.seqstudio.json') or any(x in {'engines','analyses','imports','backups'} for x in p.relative_to(ROOT).parts):issues.append((rel,'private_or_binary_file'))
  if p.suffix.lower() in {'.py','.md','.json','.txt','.yml','.yaml','.ps1','.iss',''}:
   try:s=p.read_text(encoding='utf-8-sig')
   except UnicodeDecodeError:continue
   for key,pattern in RULES.items():
    if re.search(pattern,s):issues.append((rel,key))
   if p.suffix=='.py':
    try:ast.parse(s)
    except SyntaxError:issues.append((rel,'syntax_error'))
 inv=json.loads((ROOT/'DEPENDENCIAS.json').read_text(encoding='utf-8'))
 import hashlib
 for e in inv['license_files']:
  p=ROOT/e['path']
  if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=e['sha256']:issues.append((e['path'],'license_hash'))
 return {'ok':not issues,'files_checked':len(items),'issues':issues,'limits':'Pattern scan and license hashes; not exhaustive secret detection or binary license clearance.'}
if __name__=='__main__':
 result=check();print(json.dumps(result,ensure_ascii=False,indent=2));sys.exit(0 if result['ok'] else 1)
