# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Allowlist-based release staging; never copy a working library wholesale."""
import argparse,ast,hashlib,json,shutil,tempfile,zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DOCS=('LICENSE','COPYRIGHT.md','DISTRIBUICAO.md','DEPENDENCIAS.json','DEPENDENCIAS_E_LICENCAS.md','PROGRAMAS_E_REFERENCIAS.txt','requirements.txt','requirements-build.txt','LEIA_ME.md','README.md','CHANGELOG.md','CONTRIBUTING.md')

def version():
    tree=ast.parse((ROOT/'app.py').read_text(encoding='utf-8'))
    return next(n.value.value for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='VERSION' for t in n.targets))

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def check_policy(public):
    policy=json.loads((ROOT/'distribution/release-policy.json').read_text(encoding='utf-8'))
    if public and policy['public_release_blockers']:raise ValueError('Publicação bloqueada:\n'+'\n'.join(policy['public_release_blockers']))
    return policy

def audit(folder):
    blocked={'analyses','imports','backups','__pycache__','.git'}
    for p in folder.rglob('*'):
        rel=p.relative_to(folder)
        if rel.parts[0]=='engines' and len(rel.parts)>1 and rel.parts[1] not in ('mafft','iqtree','mrbayes','cap3','blast','spades-native'):raise ValueError('Motor não permitido: '+str(rel))
        if p.is_symlink():raise ValueError('Link simbólico não permitido: '+str(rel))
        if any(part.lower() in blocked for part in rel.parts):raise ValueError('Diretório privado/externo não permitido: '+str(rel))
        if p.is_file() and (p.suffix.lower() in ('.sqlite3','.sqlite','.db','.ab1','.fasta','.fastq','.gb','.gbk','.log') or p.name=='engines.json' or p.name.endswith('.seqstudio.json')):raise ValueError('Arquivo de dados não permitido: '+str(rel))

def manifest(folder):
    audit(folder)
    entries={p.relative_to(folder).as_posix():sha(p) for p in sorted(folder.rglob('*')) if p.is_file() and p.name!='SHA256SUMS.json'}
    (folder/'SHA256SUMS.json').write_text(json.dumps(entries,indent=2),encoding='utf-8')
    return entries

def archive(folder):
    dest=folder.with_suffix('.zip')
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(folder.rglob('*')):
            if p.is_file():z.write(p,Path(folder.name)/p.relative_to(folder))
    return dest

def build(public=False,with_engines=False,no_portable_zip=False):
    if with_engines:raise ValueError('This source-only publication does not package external engines. Review redistribution separately.')
    policy=check_policy(public);v=version();binary=ROOT/'Windows'/('MantiCora-'+v)
    if not (binary/('MantiCora-'+v+'.exe')).is_file():raise ValueError('Compile o executável antes de empacotar.')
    outbase=ROOT.parent.parent/'work'/'distribution';outbase.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix=v+'-',dir=outbase));source=out/'MantiCora-source';stage=out/'MantiCora-preview';source.mkdir();stage.mkdir()
    for p in ROOT.glob('*.py'):shutil.copy2(p,source/p.name)
    for dest in (source,stage):
        for name in DOCS:shutil.copy2(ROOT/name,dest/name)
        shutil.copytree(ROOT/'LICENSE_INVENTORY',dest/'LICENSE_INVENTORY')
        shutil.copytree(ROOT/'docs',dest/'docs')
        (dest/'PREVIA.txt').write_text('MantiCora '+v+' — prévia local para revisão. Não publicar.\nAutor: Matheus Potsclam Barro. Código próprio: GPLv3.\nMotores externos não incluídos; configure suas instalações existentes.\nPendências:\n'+'\n'.join(policy['public_release_blockers'])+'\n',encoding='utf-8')
    shutil.copytree(ROOT/'assets',source/'assets')
    shutil.copytree(ROOT/'distribution',source/'distribution',ignore=shutil.ignore_patterns('__pycache__'))
    if with_engines:
        for name in ('mafft','iqtree','mrbayes','cap3','blast','spades-native'):shutil.copytree(ROOT/'engines'/name,stage/'engines'/name,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
        (stage/'PREVIA.txt').write_text('Prévia pessoal completa: MAFFT, CAP3, IQ-TREE/ModelFinder, MrBayes, BLAST+ e SPAdes Windows nativo (adaptação independente 4.3.0-dev).\nSPAdes Windows inclui Python próprio e dispensa WSL. A opção WSL requer instalação externa. CAP3 tem termos próprios. Não publicar esta prévia.\n',encoding='utf-8')
    shutil.copytree(binary/'_internal',stage/'_internal')
    shutil.copy2(binary/('MantiCora-'+v+'.exe'),stage/'MantiCora.exe')
    (stage/'manticora-install.json').write_text(json.dumps({'version':v,'layout':'flat','preview':not public}),encoding='utf-8')
    outputs={}
    for p in (source,stage):
        manifest(p)
        if p==stage and no_portable_zip:continue
        z=archive(p);outputs[z.name]={'sha256':sha(z),'bytes':z.stat().st_size}
    (out/'release.json').write_text(json.dumps({'version':v,'preview':not public,'with_engines':with_engines,'files':outputs,'policy':policy},ensure_ascii=False,indent=2),encoding='utf-8')
    print(out,flush=True);return out

if __name__=='__main__':
    p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group(required=True);g.add_argument('--preview',action='store_true');g.add_argument('--public',action='store_true');p.add_argument('--with-engines',action='store_true');p.add_argument('--no-portable-zip',action='store_true');args=p.parse_args();build(args.public,args.with_engines,args.no_portable_zip)
