# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Assembly-only read removal and source feature projection (no source edits)."""
import copy
from datetime import datetime, timezone
from core import feature_name

def remove_reads(document, group_index, indices):
    if document.analysis['kind'] != 'assembly':
        raise ValueError('Esta ação é exclusiva de montagens.')
    group = document.analysis['groups'][group_index]
    indices = set(indices)
    if not indices or any(i < 0 or i >= len(group['rows']) for i in indices):
        raise ValueError('Selecione as leituras pelos nomes.')
    if any(group['rows'][i].get('is_reference') or group['rows'][i]['source_uid'] == group.get('reference_uid') for i in indices):
        raise ValueError('Mantenha a referência. Para trocá-la, use Refazer montagem e escolha outra referência.')
    remaining = [r for i, r in enumerate(group['rows']) if i not in indices]
    if not any(not r.get('is_reference') for r in remaining):
        raise ValueError('Mantenha pelo menos uma leitura na montagem.')
    history = document.analysis.setdefault('assembly_undo', [])
    history.append((group_index, copy.deepcopy(group)))
    del history[:-20]
    document.analysis['assembly_redo'] = []
    group['rows'] = remaining
    document.analysis.setdefault('history', []).append('Removidas da montagem: ' + ', '.join(str(i+1) for i in sorted(indices)))
    document.modified_at = datetime.now(timezone.utc).isoformat()
    document.dirty = True

def undo(document, redo=False):
    source = document.analysis.setdefault('assembly_redo' if redo else 'assembly_undo', [])
    if not source:
        return False
    index, group = source.pop()
    document.analysis.setdefault('assembly_undo' if redo else 'assembly_redo', []).append((index, copy.deepcopy(document.analysis['groups'][index])))
    document.analysis['groups'][index] = group
    document.modified_at = datetime.now(timezone.utc).isoformat()
    document.dirty = True
    return True

def remaining_sources(document, documents, group_index):
    group = document.analysis['groups'][group_index]
    ids = list(dict.fromkeys(r['source_uid'] for r in group['rows']))
    lookup = {d.uid: d for d in documents if not d.analysis}
    if any(uid not in lookup for uid in ids):
        raise ValueError('Há fontes ausentes. Restaure-as antes de refazer a montagem.')
    if group.get('unmapped') or not ids:
        raise ValueError('Esta montagem não tem leituras vinculadas para refazer.')
    return [lookup[uid] for uid in ids]

def project_features(row):
    """Project current source coordinates through persistent-ID mapping, including reverse reads."""
    features = []
    positions = [(col, pos) for col, pos in enumerate(row['indices']) if pos is not None]
    for feature in row['doc'].record.features:
        if feature.type == 'source' or feature.location is None:
            continue
        segments = []
        for part in feature.location.parts:
            cols = [col for col, pos in positions if int(part.start) <= pos < int(part.end)]
            if cols:
                segments.append((min(cols), max(cols)+1))
        if segments:
            features.append(dict(name=feature_name(feature), type=feature.type,
                                 segments=sorted(segments), strand=(feature.location.strand or 0)*row['strand']))
    ends = []
    for feature in sorted(features, key=lambda f: (f['segments'][0][0], f['segments'][-1][1])):
        lo, hi = feature['segments'][0][0], feature['segments'][-1][1]
        lane = next((i for i, end in enumerate(ends) if end <= lo), len(ends))
        if lane == len(ends): ends.append(hi)
        else: ends[lane] = hi
        feature['lane'] = lane
    return features

def draw_features(view, row, first, last, y):
    colors = ('#279572', '#dc8640', '#7567ba', '#297fbe', '#bd5683')
    c = view.canvas
    for i, feature in enumerate(row.get('features', [])):
        visible = [(max(lo, first), min(hi, last)) for lo, hi in feature['segments'] if lo < last and hi > first]
        if not visible: continue
        cy = y + feature['lane']*20
        for lo, hi in visible:
            x1, x2 = view.left+lo*view.cell, view.left+hi*view.cell
            tip = min(7, (x2-x1)/2)
            if feature['strand'] > 0:
                points = (x1,cy,x2-tip,cy,x2,cy+5,x2-tip,cy+10,x1,cy+10)
            elif feature['strand'] < 0:
                points = (x2,cy,x1+tip,cy,x1,cy+5,x1+tip,cy+10,x2,cy+10)
            else: points = (x1,cy,x2,cy,x2,cy+10,x1,cy+10)
            item=c.create_polygon(*points,fill=colors[i%len(colors)],outline='#30465c',tags='annotation')
            text=feature['name']+' · '+feature['type']+' · '+('sentido direto' if feature['strand']>0 else 'sentido reverso' if feature['strand']<0 else 'sem orientação')
            c.tag_bind(item,'<Enter>',lambda event,text=text:view.status.set(text))
        lo, hi = visible[0]
        # Names fit inside the feature; never overlap adjacent labels at low zoom.
        if (hi-lo)*view.cell >= max(50, len(feature['name'])*7):
            c.create_text(view.left+lo*view.cell+3,cy+5,text=feature['name'],anchor='w',fill='white',font=('Segoe UI',8),tags='annotation')
