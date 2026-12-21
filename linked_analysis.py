# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Linked alignment/contig records. Column maps refer to persistent base IDs."""
import copy,json,hashlib
from pathlib import Path
from collections import Counter
from Bio import SeqIO
from Bio.Seq import Seq
from Bio.SeqRecord import SeqRecord
from Bio.Data.IUPACData import ambiguous_dna_values
from core import Document,save_project

SETS={k:set(v) for k,v in ambiguous_dna_values.items() if k!='X'}
CODES={frozenset(v):k for k,v in SETS.items()}

def prepared_sources(docs):
    prepared=[]
    for source in docs:
        d=copy.deepcopy(source);d._link_source_ids=list(source.base_ids)
        bounds=d.record.annotations.get('seqstudio_trim')
        if bounds:d.trim(*bounds)
        d._source_name=source.record.id;d.record.id='D'+d.uid;d.record.description='';prepared.append(d)
    return prepared

def row_map(doc,mapping,strand=1):
    return {'source_uid':doc.uid,'name':getattr(doc,'_source_name',doc.record.id),'map':mapping,'strand':strand,'source_orientation':doc.orientation,'source_ids':getattr(doc,'_link_source_ids',doc.base_ids)}

def create_linked(result,prepared):
    docs={'D'+d.uid:d for d in prepared};groups=[];folder=Path(result['folder'])
    if result['kind']=='alignment':
        records=list(SeqIO.parse(result['path'],'fasta'));rows=[]
        for r in records:
            d=docs.get(r.id)
            if d is None:raise ValueError('Fonte do alinhamento não identificada: '+r.id)
            text=str(r.seq).upper();plain=text.replace('-','');reverse='reverse-complemented' in r.description
            expected=str(d.record.seq.reverse_complement() if reverse else d.record.seq).upper()
            if plain!=expected:raise ValueError('MAFFT alterou bases ou a orientação não pôde ser verificada.')
            ids=iter(reversed(d.base_ids) if reverse else d.base_ids)
            rows.append(row_map(d,[None if b=='-' else next(ids) for b in text],-1 if reverse else 1))
        groups=[{'name':'Alinhamento','length':len(records[0]),'rows':rows,'baseline':''}]
    elif (folder/'reference_layout.json').exists():
        groups=json.loads((folder/'reference_layout.json').read_text(encoding='utf-8'))
        lookup={d.uid:d for d in prepared}
        for g in groups:
            for row in g['rows']:
                d=lookup[row['source_uid']]
                if len(row['map'])!=g['length'] or set(row['map'])-set(d.base_ids)-{None}:raise ValueError('Vínculo inválido na montagem guiada.')
    elif (folder/'assembly.json').exists():
        nodes=json.loads((folder/'assembly.json').read_text())
        for i,node in enumerate(nodes):
            rows=[];length=len(node['seq'])
            for read in node['reads']:
                d=docs[read['name']];ids=list(d.base_ids if read['strand']==1 else reversed(d.base_ids))
                if read['end']-read['start']!=len(ids):raise ValueError('Layout e leitura têm comprimentos diferentes.')
                mapping=[None]*length;mapping[read['start']:read['end']]=ids;rows.append(row_map(d,mapping,read['strand']))
            groups.append({'name':f'Contig {i+1}','length':length,'rows':rows,'baseline':node['seq']})
    elif (folder/'input.fasta.cap.ace').exists():
        from Bio.Sequencing import Ace
        names=json.loads((folder/'names.json').read_text())
        placed=set()
        with (folder/'input.fasta.cap.ace').open() as handle:
            for contig in Ace.parse(handle):
                af={a.name:a for a in contig.af};rows=[]
                for read in contig.reads:
                    key=names.get(read.rd.name,read.rd.name);d=docs[key];placement=af[read.rd.name];reverse=placement.coru=='C';plain=read.rd.sequence.replace('*','').upper()
                    expected=str(d.record.seq.reverse_complement() if reverse else d.record.seq).upper()
                    if plain!=expected:raise ValueError('CAP3 ACE: leitura não corresponde à fonte; vínculo não criado.')
                    ids=iter(reversed(d.base_ids) if reverse else d.base_ids);mapping=[None]*len(contig.sequence)
                    for j,b in enumerate(read.rd.sequence):
                        if b=='*':continue
                        base_id=next(ids);col=placement.padded_start-1+j
                        if 0<=col<len(mapping) and read.qa.align_clipping_start<=j+1<=read.qa.align_clipping_end:mapping[col]=base_id
                    rows.append(row_map(d,mapping,-1 if reverse else 1));placed.add(key)
                groups.append({'name':contig.name,'length':len(contig.sequence),'rows':rows,'baseline':contig.sequence.replace('*','-')})
        for key,d in docs.items():
            if key not in placed:groups.append({'name':'Leitura isolada '+key,'length':len(d.record),'rows':[row_map(d,d.base_ids[:])],'baseline':str(d.record.seq)})
    else:
        # Never invent read placements for an assembler that returned only contigs.
        for r in SeqIO.parse(result['path'],'fasta'):groups.append({'name':r.id,'length':len(r),'rows':[],'baseline':str(r.seq),'unmapped':True})
    linked={'version':1,'kind':result['kind'],'method':result.get('method','MAFFT'),'groups':groups,'sources':[d.uid for d in prepared],'history':[],'original_result':str(folder),'requires_mapping':any(g.get('unmapped') for g in groups)}
    for i,g in enumerate(groups):
        if result['kind']=='assembly' and not result.get('reference_uid'):g['name']=f'Contig {i+1} · {len(g["rows"])} sequências'
    linked['input_count']=len(prepared)
    if result.get('reference_uid'):
        linked['reference_uid']=result['reference_uid'];linked['notes']=result.get('notes','')
    record=SeqRecord(Seq('N'),id=f'{len(prepared)} sequências — '+('Alinhamento' if result['kind']=='alignment' else f'Montagem ({len(groups)} contigs)'),description='Documento vinculado MantiCora')
    doc=Document(record,folder='Análises');doc.analysis=linked;doc.dirty=True
    lookup={d.uid:d for d in prepared}
    for g in groups:
        if not g['baseline']:g['baseline']=compute_group(g,lookup)['consensus']
    return doc

def compute_group(group,lookup):
    n=group['length'];rows=[];missing=[];unplaced=[]
    for row in group['rows']:
        d=lookup.get(row['source_uid'])
        if d is None:missing.append(row['source_uid']);continue
        pos={bid:i for i,bid in enumerate(d.base_ids)};bound=d.record.annotations.get('seqstudio_trim',[0,len(d.record)])
        sign=row['strand']*d.orientation*row['source_orientation'];chars=[];indices=[]
        for bid in row['map']:
            i=pos.get(bid)
            if i is None or not bound[0]<=i<bound[1]:chars.append('-');indices.append(None)
            else:chars.append(str(d.record.seq[i]).translate(str.maketrans('ACGTRYSWKMBDHVN','TGCAYRSWMKVHDBN')) if sign==-1 else str(d.record.seq[i]));indices.append(i)
        for col,value in row.get('display_overrides',{}).items():
            if 0<=int(col)<n:chars[int(col)]=value
        if set(d.base_ids)-set(row['source_ids']):unplaced.append(d.record.id)
        active=[i for i,x in enumerate(indices) if x is not None]
        rows.append({'doc':d,'row':row,'sequence':''.join(chars),'indices':indices,'strand':sign,'span':(min(active),max(active)) if active else None})
        from assembly_edit import project_features
        rows[-1]['features']=project_features(rows[-1])
    coverage=[];consensus=[];differences=[]
    if group.get('unmapped'):
        return {'rows':rows,'consensus':group['baseline'],'coverage':[0]*n,'differences':[],'missing':missing,'unplaced':unplaced,'unmapped':True}
    evidence=[r for r in rows if not r['row'].get('is_reference')]
    for col in range(n):
        calls=[r['sequence'][col] for r in evidence if r['indices'][col] is not None];coverage.append(len(calls));votes=Counter(calls)
        useful=[x for x in calls if x!='N'] or calls
        bases=set().union(*(SETS.get(x,set('ACGT')) for x in useful)) if useful else set()
        base=CODES.get(frozenset(bases),'N') if bases else ('N' if group.get('reference_uid') else '-')
        if group.get('consensus_mode','majority')=='majority':
            canonical=Counter(x for x in useful if x in 'ACGT')
            if canonical:
                winner,count=canonical.most_common(1)[0]
                if count>len(useful)/2:base=winner
        consensus.append(base)
        gap=any(r['span'] and r['span'][0]<col<r['span'][1] and r['indices'][col] is None for r in evidence)
        conflict=len(bases)>1 or (gap and bool(calls));old=group.get('baseline','');changed=bool(old) and old[col]!=base
        if conflict or changed:differences.append({'column':col+1,'consensus':base,'original':old[col] if old else base,'coverage':len(calls),'calls':dict(votes),'internal_gap':gap,'conflict':conflict,'changed':changed})
    return {'rows':rows,'consensus':''.join(consensus),'coverage':coverage,'differences':differences,'missing':missing,'unplaced':unplaced,'unmapped':False}

def analysis_state(document,documents):
    if document.analysis.get("kind")=="phylogeny":return []
    lookup={d.uid:d for d in documents if not d.analysis};link=document.analysis
    signature=tuple((uid,str(lookup[uid].record.seq),tuple(lookup[uid].base_ids),lookup[uid].orientation,tuple(lookup[uid].record.annotations.get('seqstudio_trim',[]))) if uid in lookup else (uid,None) for uid in link['sources'])
    signature+=(tuple(repr(lookup[uid].record.features) if uid in lookup else '' for uid in link['sources']),)
    signature+=(tuple((g.get('consensus_mode','majority'),g['length'],tuple((r['source_uid'],r['strand'],tuple(r['map']),tuple(sorted(r.get('display_overrides',{}).items()))) for r in g['rows'])) for g in link['groups']),)
    if getattr(document,'_linked_signature',None)!=signature:
        document._linked_state=[compute_group(g,lookup) for g in link['groups']];document._linked_signature=signature
        consensus='N'.join(g['consensus'].replace('-','') for g in document._linked_state) or 'N'
        # Multiple contigs are separated only for the library summary; export uses separate records.
        document.record.letter_annotations={};document.record.seq=Seq(consensus);document.origins=[None]*len(consensus);document.base_ids=list(range(len(consensus)));document.next_base_id=len(consensus)
        document.dirty=True
    # Cached geometry may have been computed on a job snapshot; use live sources.
    for state in document._linked_state:
        for row in state['rows']:
            if row['doc'].uid in lookup:row['doc']=lookup[row['doc'].uid]
    return document._linked_state

def linked_sources(document,documents):
    ids=set(document.analysis['sources']);return [d for d in documents if d.uid in ids and not d.analysis]

def save_linked(document,documents,path):
    destination=Path(path).resolve()
    for source in linked_sources(document,documents):
        if source.source and Path(source.source).resolve()==destination and not destination.name.endswith('.seqstudio.json'):
            raise ValueError('Salve a montagem em um novo arquivo de projeto; o arquivo de leitura original deve ser preservado.')
    analysis_state(document,documents);save_project(linked_sources(document,documents)+[document],path)
    return str(path)

def terminal_trim_bounds(row_view,lo,hi):
    d=row_view['doc'];active=[i for i,p in enumerate(row_view['indices']) if p is not None]
    chosen=[p for p in row_view['indices'][lo:hi] if p is not None]
    if not chosen:raise ValueError('Selecione bases da leitura, não apenas gaps.')
    prefix=lo<=min(active) and hi>min(active);suffix=lo<=max(active)<hi
    if prefix and suffix:raise ValueError('O corte não pode remover a leitura inteira.')
    if not prefix and not suffix:raise ValueError('Selecione uma extremidade da leitura para cortar pontas.')
    lower=min(chosen);upper=max(chosen)+1
    # Prefix in the displayed reverse orientation is the source 3′ end.
    lo_keep,hi_keep=(upper,len(d.record)) if (prefix and row_view['strand']==1) or (suffix and row_view['strand']==-1) else (0,lower)
    if lo_keep>=hi_keep:raise ValueError('Não restariam bases na sequência.')
    return lo_keep,hi_keep


def alignment_records(document,documents,group_index=0):
    from Bio.Seq import Seq
    from Bio.SeqRecord import SeqRecord
    state=analysis_state(document,documents)[group_index]
    if state['missing'] or state['unplaced'] or state['unmapped']:raise ValueError('Resolva fontes ausentes e realinhe bases sem posição antes de exportar.')
    return [SeqRecord(Seq(row['sequence']),id=row['doc'].record.id,description='',annotations={'molecule_type':'DNA'}) for row in state['rows']]
