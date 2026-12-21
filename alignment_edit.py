# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Reversible alignment-column edits; original source molecules remain intact."""
import copy
from datetime import datetime,timezone

def change(document,group_index,lo,hi,action,row_index=None):
    group=document.analysis['groups'][group_index];n=group['length']
    if not 0<=lo<hi<=n:raise ValueError('Selecione um intervalo de colunas.')
    if action not in ('remove','keep','gaps_n'):raise ValueError('Ação inválida.')
    if action=='remove' and hi-lo==n:raise ValueError('O corte não pode remover todo o alinhamento.')
    before=copy.deepcopy(group)
    if action in ('remove','keep'):
        chosen=list(range(lo,hi)) if action=='keep' else list(range(lo))+list(range(hi,n))
        group['column_origins']=[group.get('column_origins',list(range(n)))[i] for i in chosen]
        for row in group['rows']:
            row['map']=[row['map'][i] for i in chosen]
            old=row.get('display_overrides',{});row['display_overrides']={str(j):old[str(i)] for j,i in enumerate(chosen) if str(i) in old}
        if group.get('baseline'):group['baseline']=''.join(group['baseline'][i] for i in chosen)
        group['length']=len(chosen)
    else:
        rows=group['rows'] if row_index is None else [group['rows'][row_index]]
        for row in rows:
            for i in range(lo,hi):
                if row['map'][i] is None:row.setdefault('display_overrides',{})[str(i)]='N'
    if group==before:return False
    history=document.analysis.setdefault('column_undo',[]);history.append((group_index,before));del history[:-20]
    document.analysis['column_redo']=[]
    document.analysis.setdefault('history',[]).append(f'{action}: colunas {lo+1}–{hi}; '+('todas as sequências' if row_index is None else f'linha {row_index+1}'))
    document.modified_at=datetime.now(timezone.utc).isoformat();document.dirty=True
    return True

def undo(document,redo=False):
    src=document.analysis.setdefault('column_redo' if redo else 'column_undo',[])
    if not src:return False
    index,group=src.pop();dest=document.analysis.setdefault('column_undo' if redo else 'column_redo',[])
    dest.append((index,copy.deepcopy(document.analysis['groups'][index])));document.analysis['groups'][index]=group
    document.modified_at=datetime.now(timezone.utc).isoformat();document.dirty=True;return True

def paste(document,group_index,lo,hi,text,row_index=None):
    group=document.analysis['groups'][group_index]
    if not 0<=lo<hi<=group['length']:raise ValueError('Selecione as colunas que serão substituídas.')
    rows=group['rows'] if row_index is None else [group['rows'][row_index]]
    lines=[''.join(line.split()).upper() for line in text.strip().splitlines() if line.strip()]
    if len(lines)!=len(rows) or any(len(line)!=hi-lo for line in lines):
        raise ValueError('Cole uma linha por sequência selecionada, com o mesmo número de bases das colunas selecionadas.')
    if any(set(line)-set('ACGTRYSWKMBDHVN-') for line in lines):raise ValueError('Use bases IUPAC ou gaps (-).')
    before=copy.deepcopy(group)
    for row,line in zip(rows,lines):
        row.setdefault('display_overrides',{}).update({str(lo+i):base for i,base in enumerate(line)})
    history=document.analysis.setdefault('column_undo',[]);history.append((group_index,before));del history[:-20]
    document.analysis['column_redo']=[];document.analysis.setdefault('history',[]).append(f'Colagem: colunas {lo+1}–{hi}')
    document.modified_at=datetime.now(timezone.utc).isoformat();document.dirty=True
