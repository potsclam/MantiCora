# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Explicit Primer3 settings, coordinates and oligo/annealing distinction."""
from core import clean_dna
from Bio.Seq import Seq

DEFAULTS=dict(product_min=100,product_max=500,product_opt=0,count=5,size_min=18,size_opt=20,size_max=25,tm_min=57,tm_opt=60,tm_max=63,tm_difference=3,gc_min=20,gc_max=80,gc_clamp=0,max_poly=5,spacing=-1,mono=50,divalent=1.5,dntp=.6,dna=50,tm_formula=1,salt_formula=1,hairpin=47,self_any=47,self_end=47,pair_any=47,pair_end=47,probe=False,probe_size_min=18,probe_size_opt=20,probe_size_max=27,probe_tm_min=65,probe_tm_opt=68,probe_tm_max=72,included='',target='',excluded='',existing_forward='',existing_reverse='',tail_forward='',tail_reverse='')

def interval(text,n):
    if not text.strip():return None
    parts=text.replace('–','-').split('-')
    if len(parts)!=2:raise ValueError('Use início-fim nas regiões, com coordenadas começando em 1.')
    a,b=map(int,parts)
    if not 1<=a<=b<=n:raise ValueError('Região fora da sequência.')
    return [a-1,b-a+1]

def normalize_template(sequence):
    seq=''.join(str(sequence).split()).upper().replace('U','T')
    clean_dna(seq.replace('-',''))
    return seq

def template_info(sequence):
    from collections import Counter
    seq=normalize_template(sequence);counts=Counter(c for c in seq if c not in 'ACGT')
    positions=[f'{i+1}:{c}' for i,c in enumerate(seq) if c not in 'ACGT']
    summary='somente A/C/G/T' if not counts else ', '.join(f'{c} × {n}' for c,n in sorted(counts.items()))+' · posições '+', '.join(positions[:16])+('…' if len(positions)>16 else '')
    return dict(length=len(seq),counts=dict(counts),positions=positions,summary=summary)

def design(sequence,options):
    import primer3
    seq=normalize_template(sequence);n=len(seq);o=dict(DEFAULTS,**options)
    info=template_info(seq)
    if not seq:raise ValueError('O molde está vazio.')
    if '-' in seq:raise ValueError('O molde contém gaps (-), não apenas bases ambíguas. '+info['summary']+' · Use uma sequência/consenso sem gaps para manter coordenadas corretas.')
    seq=''.join(c if c in 'ACGT' else 'N' for c in seq)
    ints=['product_min','product_max','product_opt','count','size_min','size_opt','size_max','gc_clamp','max_poly','spacing','tm_formula','salt_formula','probe_size_min','probe_size_opt','probe_size_max']
    for k in ints:o[k]=int(o[k])
    for k in ['tm_min','tm_opt','tm_max','tm_difference','gc_min','gc_max','mono','divalent','dntp','dna','hairpin','self_any','self_end','pair_any','pair_end','probe_tm_min','probe_tm_opt','probe_tm_max']:o[k]=float(o[k])
    if not 1<=o['count']<=100:raise ValueError('Informe de 1 a 100 pares.')
    if not 1<=o['product_min']<=o['product_max']<=n:raise ValueError('A faixa de produto deve caber no molde.')
    if o['product_opt'] and not o['product_min']<=o['product_opt']<=o['product_max']:raise ValueError('Produto ótimo deve estar dentro da faixa ou ser 0 para desativar.')
    for prefix,low,high in [('size',1,36),('tm',0,100),('probe_size',1,36),('probe_tm',0,100)]:
        if not low<=o[prefix+'_min']<=o[prefix+'_opt']<=o[prefix+'_max']<=high:raise ValueError('Revise mínimo, ótimo e máximo de '+prefix)
    if not 0<=o['gc_min']<=o['gc_max']<=100:raise ValueError('GC deve estar entre 0 e 100%.')
    if any(o[k]<0 for k in ['tm_difference','mono','divalent','dntp','hairpin','self_any','self_end','pair_any','pair_end']) or o['dna']<=0:raise ValueError('Concentrações e limites devem ser não negativos; DNA deve ser positivo.')
    if not 0<=o['gc_clamp']<=o['size_min'] or o['max_poly']<1 or o['spacing']< -1:raise ValueError('Revise GC terminal, homopolímeros e distância mínima.')
    if o['tm_formula'] not in (0,1) or o['salt_formula'] not in (0,1,2):raise ValueError('Método de Tm/correção salina inválido.')
    seq_args={'SEQUENCE_TEMPLATE':seq};included=interval(o['included'],n);target=interval(o['target'],n)
    if included:seq_args['SEQUENCE_INCLUDED_REGION']=included
    if included and included[1]<o['product_min']:raise ValueError('A região permitida é menor que o produto mínimo. Revise os limites do produto.')
    if target:
        if target[1]>=o['product_max']:raise ValueError('A região alvo não cabe no produto máximo com primers flanqueadores. Para buscar primers dentro da seleção, use Região permitida e deixe Região alvo vazia.')
        if included and not included[0]<=target[0]<target[0]+target[1]<=included[0]+included[1]:raise ValueError('O alvo deve estar dentro da região permitida.')
        seq_args['SEQUENCE_TARGET']=[target]
    if o['excluded'].strip():seq_args['SEQUENCE_EXCLUDED_REGION']=[interval(t,n) for t in o['excluded'].split(';') if t.strip()]
    for field,tag in [('existing_forward','SEQUENCE_PRIMER'),('existing_reverse','SEQUENCE_PRIMER_REVCOMP'),('tail_forward','SEQUENCE_OVERHANG_LEFT'),('tail_reverse','SEQUENCE_OVERHANG_RIGHT')]:
        text=clean_dna(o[field])
        if set(text)-set('ACGT'):raise ValueError('Primers e extensões devem conter apenas A/C/G/T.')
        if len(text)>60:raise ValueError('Primer/extensão limitado a 60 nt nesta interface.')
        if text:seq_args[tag]=text
    if o['existing_forward'] and clean_dna(o['existing_forward']) not in seq:raise ValueError('Primer forward existente não corresponde exatamente ao molde.')
    if o['existing_reverse'] and str(Seq(clean_dna(o['existing_reverse'])).reverse_complement()) not in seq:raise ValueError('Primer reverse existente não corresponde exatamente ao molde.')
    p={'PRIMER_TASK':'generic','PRIMER_PICK_LEFT_PRIMER':1,'PRIMER_PICK_RIGHT_PRIMER':1,'PRIMER_PICK_INTERNAL_OLIGO':int(bool(o['probe'])),'PRIMER_NUM_RETURN':o['count'],'PRIMER_PRODUCT_SIZE_RANGE':[[o['product_min'],o['product_max']]],'PRIMER_EXPLAIN_FLAG':1,'PRIMER_THERMODYNAMIC_OLIGO_ALIGNMENT':1,'PRIMER_PICK_ANYWAY':0,'PRIMER_MAX_NS_ACCEPTED':0,'PRIMER_INTERNAL_MAX_NS_ACCEPTED':0}
    mapping={'size_min':'PRIMER_MIN_SIZE','size_opt':'PRIMER_OPT_SIZE','size_max':'PRIMER_MAX_SIZE','tm_min':'PRIMER_MIN_TM','tm_opt':'PRIMER_OPT_TM','tm_max':'PRIMER_MAX_TM','tm_difference':'PRIMER_PAIR_MAX_DIFF_TM','gc_min':'PRIMER_MIN_GC','gc_max':'PRIMER_MAX_GC','gc_clamp':'PRIMER_GC_CLAMP','max_poly':'PRIMER_MAX_POLY_X','spacing':'PRIMER_MIN_THREE_PRIME_DISTANCE','mono':'PRIMER_SALT_MONOVALENT','divalent':'PRIMER_SALT_DIVALENT','dntp':'PRIMER_DNTP_CONC','dna':'PRIMER_DNA_CONC','tm_formula':'PRIMER_TM_FORMULA','salt_formula':'PRIMER_SALT_CORRECTIONS','hairpin':'PRIMER_MAX_HAIRPIN_TH','self_any':'PRIMER_MAX_SELF_ANY_TH','self_end':'PRIMER_MAX_SELF_END_TH','pair_any':'PRIMER_PAIR_MAX_COMPL_ANY_TH','pair_end':'PRIMER_PAIR_MAX_COMPL_END_TH'}
    for key,tag in mapping.items():p[tag]=o[key]
    if o['product_opt']:p.update(PRIMER_PRODUCT_OPT_SIZE=o['product_opt'],PRIMER_PAIR_WT_PRODUCT_SIZE_LT=1.,PRIMER_PAIR_WT_PRODUCT_SIZE_GT=1.)
    for part in ['MIN','OPT','MAX']:
        p['PRIMER_INTERNAL_'+part+'_SIZE']=o['probe_size_'+part.lower()];p['PRIMER_INTERNAL_'+part+'_TM']=o['probe_tm_'+part.lower()]
    for suffix,key in [('SALT_MONOVALENT','mono'),('SALT_DIVALENT','divalent'),('DNTP_CONC','dntp'),('DNA_CONC','dna')]:p['PRIMER_INTERNAL_'+suffix]=o[key]
    raw=primer3.bindings.design_primers(seq_args,p)
    if raw.get('PRIMER_ERROR'):raise ValueError(raw['PRIMER_ERROR'])
    pairs=[]
    for i in range(raw.get('PRIMER_PAIR_NUM_RETURNED',0)):
        l=raw[f'PRIMER_LEFT_{i}'];r=raw[f'PRIMER_RIGHT_{i}'];forward=seq[l[0]:l[0]+l[1]];reverse=str(Seq(seq[r[0]-r[1]+1:r[0]+1]).reverse_complement())
        row=dict(index=i+1,forward=clean_dna(o['tail_forward'])+forward,reverse=clean_dna(o['tail_reverse'])+reverse,forward_binding=forward,reverse_binding=reverse,left_start=l[0],left_end=l[0]+l[1],right_start=r[0]-r[1]+1,right_end=r[0]+1,tm_forward=raw[f'PRIMER_LEFT_{i}_TM'],tm_reverse=raw[f'PRIMER_RIGHT_{i}_TM'],gc_forward=raw[f'PRIMER_LEFT_{i}_GC_PERCENT'],gc_reverse=raw[f'PRIMER_RIGHT_{i}_GC_PERCENT'],product_binding=r[0]+1-l[0],product=raw[f'PRIMER_PAIR_{i}_PRODUCT_SIZE'],penalty=raw[f'PRIMER_PAIR_{i}_PENALTY'])
        for side in ['LEFT','RIGHT']:
            for metric in ['SELF_ANY_TH','SELF_END_TH','HAIRPIN_TH']:row[side.lower()+'_'+metric.lower()]=raw.get(f'PRIMER_{side}_{i}_{metric}')
        for metric in ['COMPL_ANY_TH','COMPL_END_TH']:row[metric.lower()]=raw.get(f'PRIMER_PAIR_{i}_{metric}')
        if f'PRIMER_INTERNAL_{i}' in raw:
            probe=raw[f'PRIMER_INTERNAL_{i}'];row.update(probe=raw[f'PRIMER_INTERNAL_{i}_SEQUENCE'],probe_start=probe[0],probe_end=probe[0]+probe[1],probe_tm=raw[f'PRIMER_INTERNAL_{i}_TM'])
        pairs.append(row)
    return {'template_info':info,'pairs':pairs,'parameters':p,'sequence_parameters':{k:v for k,v in seq_args.items() if k!='SEQUENCE_TEMPLATE'},'options':o,'explain':{k:v for k,v in raw.items() if 'EXPLAIN' in k or 'ERROR' in k or 'WARNING' in k},'engine':'primer3-py '+primer3.__version__}
