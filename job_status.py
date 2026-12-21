# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Atomic job status and validation before a result can be published."""
import json,os
from pathlib import Path
from datetime import datetime,timezone

def atomic_json(path,data):
    path=Path(path);tmp=path.with_name(path.name+'.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(path)

def state(runner,name,detail=''):
    with runner._process_lock:
        old=getattr(runner,'run_state',{})
        if old.get('state') in ('completed','cancelled','failed') and name in ('queued','running','cancelling'):return
        data=dict(old,state=name,detail=detail,updated=datetime.now(timezone.utc).isoformat(),owner_pid=os.getpid())
        data.setdefault('created',data['updated']);atomic_json(runner.folder/'run_state.json',data);runner.run_state=data
        from analysis_card import save
        save(runner)

def validate(result):
    from Bio import SeqIO
    kind=result['kind']
    if kind in ('alignment','assembly'):
        records=list(SeqIO.parse(result['path'],'fasta'))
        if not records or any(not len(r) for r in records):raise ValueError('Saída FASTA vazia ou incompleta.')
        if kind=='alignment' and result.get('expected_sequences') and len(records)!=result['expected_sequences']:raise ValueError('Faltam sequências no alinhamento produzido.')
        if kind=='alignment' and (len(records)<2 or len({len(r) for r in records})!=1):raise ValueError('Alinhamento incompleto ou com comprimentos diferentes.')
    elif kind=='tree':
        from engines_api import read_tree
        tree=read_tree(result['tree'],result['format'])
        if result.get('expected_taxa') and len(tree.get_terminals())!=result['expected_taxa']:raise ValueError('A árvore não contém todos os táxons esperados.')
        if len(tree.get_terminals())<4:raise ValueError('Árvore incompleta: menos de quatro táxons.')
    elif kind=='report':
        path=Path(result['report'])
        if not path.is_file() or not path.stat().st_size or not result.get('model'):raise ValueError('Relatório do modelo ausente ou vazio.')
    else:raise ValueError('Tipo de resultado não reconhecido.')
    for name in ('path','tree','report'):
        if result.get(name) and not Path(result[name]).is_file():raise ValueError('Arquivo de saída ausente: '+result[name])

def publish(runner,result):
    with runner._process_lock:
        if runner.cancelled.is_set():raise RuntimeError('Execução cancelada antes da publicação.')
        validate(result);atomic_json(runner.folder/'result.json',{k:v for k,v in result.items() if not k.startswith('_')});state(runner,'completed','Arquivos validados.')

def inspect(folder):
    folder=Path(folder);path=folder/'run_state.json'
    try:
        status=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'state':'legacy'}
        if status['state'] not in ('completed','legacy'):return status,None
        result=json.loads((folder/'result.json').read_text(encoding='utf-8'));validate(result)
        return dict(status,state='completed' if path.exists() else 'legacy',detail=''),result
    except Exception as e:return {'state':'incomplete','detail':str(e)},None
