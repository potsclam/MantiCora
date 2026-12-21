# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Independent Windows SPAdes port, using its own embedded Python runtime."""
import hashlib
import json
import os
from app_paths import ROOT

def runtime():
    root=ROOT/'engines'/'spades-native'
    paths=[root/'python'/'python.exe',root/'bin'/'spades.py',root/'bin'/'spades-core.exe']
    if os.name!='nt':raise ValueError('SPAdes / Windows requer Windows de 64 bits.')
    if not all(p.is_file() for p in paths):
        raise ValueError('SPAdes nativo não está instalado. Use o instalador completo do MantiCora.')
    return root,paths[0],paths[1]

def provenance():
    root,python,script=runtime()
    info=json.loads((root/'PROVENANCE.json').read_text(encoding='utf-8'))
    info['path']=str(script)
    info['runtime_sha256']={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()
                            for p in (python,script,root/'bin'/'spades-core.exe',root/'bin'/'spades-hammer.exe')}
    return info

def run(runner,r1,r2,threads,memory=4,phred='auto'):
    root,python,script=runtime()
    args=[python,'-B',script,'-t',str(max(1,int(threads))),'-m',str(max(1,int(memory))),
          '-o',runner.folder/'spades']
    args+=['-1',r1,'-2',r2] if r2 else ['-s',r1]
    if str(phred) not in ('auto','33','64'):raise ValueError('Phred: escolha auto, 33 ou 64.')
    if str(phred)!='auto':args+=['--phred-offset',str(phred)]
    # Native descendants are managed by Runner's Windows Job Object.
    runner.log('SPAdes Windows: adaptação independente experimental; sem WSL.\n')
    env=os.environ.copy();env['PYTHONDONTWRITEBYTECODE']='1'
    runner.command(args,env)
