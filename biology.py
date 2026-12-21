# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Sequence analyses with explicit coordinates and reproducible parameters."""
from Bio.Seq import Seq
from Bio.SeqFeature import SeqFeature,SimpleLocation
from Bio.Restriction import RestrictionBatch
from Bio.Align import PairwiseAligner
from core import clean_dna

def codons(text):
 result=set(text.upper().replace(',',' ').split())
 if not result or any(len(x)!=3 or set(x)-set('ACGT') for x in result):raise ValueError('Informe códons A/C/G/T de três bases, separados por vírgula.')
 return result

def find_orfs(sequence,starts='ATG',stops='TAA TAG TGA',minimum=90,include_internal=True,allow_partial=False):
 seq=clean_dna(sequence);starts=codons(starts);stops=codons(stops)
 if starts&stops:raise ValueError('Um códon não pode ser início e parada simultaneamente.')
 if minimum<3:raise ValueError('Comprimento mínimo: 3 nt.')
 found=[];n=len(seq)
 for strand,oriented in [(1,seq),(-1,str(Seq(seq).reverse_complement()))]:
  for frame in range(3):
   pending=[];first_segment=True;end=frame+max(0,(n-frame)//3)*3
   def emit(a,b,missing_start=False,missing_stop=False):
    if b-a<minimum:return
    lo,hi=(a,b) if strand==1 else (n-b,n-a)
    found.append(dict(start=lo,end=hi,strand=strand,frame=(frame+1)*strand,length=b-a,start_codon='' if missing_start else oriented[a:a+3],stop_codon='' if missing_stop else oriented[b-3:b],ambiguous=any(x not in 'ACGT' for x in oriented[a:b]),partial_start=missing_start,partial_stop=missing_stop))
   for pos in range(frame,end,3):
    codon=oriented[pos:pos+3]
    if codon in starts and (include_internal or not pending):pending.append(pos)
    if codon in stops:
     if pending:
      for start in pending:emit(start,pos+3)
     elif allow_partial and first_segment:emit(frame,pos+3,True,False)
     pending=[];first_segment=False
   if allow_partial:
    if pending:
     for start in pending:emit(start,end,False,True)
    elif first_segment:emit(frame,end,True,True)
 return sorted(found,key=lambda r:(r['start'],r['end'],r['strand']))


def digest(sequence,enzymes,circular=False):
 seq=Seq(clean_dna(sequence));n=len(seq)
 if not n:raise ValueError('Sequência vazia.')
 names=[x.strip() for x in enzymes.replace(';',',').split(',') if x.strip()]
 if not names:raise ValueError('Informe pelo menos uma enzima.')
 batch=RestrictionBatch(names);sites=batch.search(seq,linear=not circular);cuts=set();rows=[]
 for enzyme,positions in sites.items():
  rows.append({'enzyme':str(enzyme),'recognition':str(enzyme.site),'cuts':[p for p in positions]})
  for p in positions:
   cut=p-1
   if circular:cuts.add(cut%n)
   elif 0<cut<n:cuts.add(cut)
 ordered=sorted(cuts)
 if not ordered:fragments=[n]
 elif circular:fragments=[(ordered[(i+1)%len(ordered)]-x)%n or n for i,x in enumerate(ordered)]
 else:points=[0]+ordered+[n];fragments=[b-a for a,b in zip(points,points[1:])]
 return {'sites':rows,'fragments':sorted(fragments,reverse=True),'uncut_circular':circular and not ordered,'length':n,'circular':circular}

def pcr_products(sequence,forward,reverse,circular=False,max_product=10000):
 seq=clean_dna(sequence);f=clean_dna(forward);r=clean_dna(reverse)
 if not f or not r or set(f+r)-set('ACGT'):raise ValueError('PCR exata exige primers A/C/G/T, escritos 5′→3′.')
 n=len(seq);search=seq+seq if circular else seq;rc=str(Seq(r).reverse_complement())
 left=[i for i in range(n) if search.startswith(f,i)];right=[i for i in range(len(search)) if search.startswith(rc,i)]
 result=[]
 for a in left:
  for b in right:
   end=b+len(rc)
   if b>=a+len(f) and end-a<=min(max_product,n if circular else len(seq)) and end<=len(search):result.append({'start':a,'end':end,'length':end-a,'wraps':end>n,'sequence':search[a:end]})
 return result

def design_primers(sequence,product_min=100,product_max=500,tm=60,count=5):
 import primer3
 seq=clean_dna(sequence)
 if set(seq)-set('ACGT'):raise ValueError('Nesta versão, o desenho Primer3 exige um molde sem bases ambíguas.')
 if not 1<=product_min<=product_max<=len(seq):raise ValueError('A faixa do produto deve caber no molde.')
 params={'PRIMER_TASK':'generic','PRIMER_PICK_LEFT_PRIMER':1,'PRIMER_PICK_RIGHT_PRIMER':1,'PRIMER_NUM_RETURN':count,'PRIMER_OPT_SIZE':20,'PRIMER_MIN_SIZE':18,'PRIMER_MAX_SIZE':25,'PRIMER_OPT_TM':tm,'PRIMER_MIN_TM':tm-3,'PRIMER_MAX_TM':tm+3,'PRIMER_PRODUCT_SIZE_RANGE':[[product_min,product_max]],'PRIMER_EXPLAIN_FLAG':1}
 raw=primer3.bindings.design_primers({'SEQUENCE_TEMPLATE':seq},params);pairs=[]
 for i in range(raw.get('PRIMER_PAIR_NUM_RETURNED',0)):
  left=raw[f'PRIMER_LEFT_{i}'];right=raw[f'PRIMER_RIGHT_{i}']
  pairs.append(dict(index=i+1,forward=raw[f'PRIMER_LEFT_{i}_SEQUENCE'],reverse=raw[f'PRIMER_RIGHT_{i}_SEQUENCE'],left_start=left[0],left_end=left[0]+left[1],right_start=right[0]-right[1]+1,right_end=right[0]+1,tm_forward=raw[f'PRIMER_LEFT_{i}_TM'],tm_reverse=raw[f'PRIMER_RIGHT_{i}_TM'],product=raw[f'PRIMER_PAIR_{i}_PRODUCT_SIZE'],penalty=raw[f'PRIMER_PAIR_{i}_PENALTY']))
 return {'pairs':pairs,'parameters':params,'explain':{k:v for k,v in raw.items() if 'EXPLAIN' in k or 'ERROR' in k},'engine':'primer3-py '+primer3.__version__}

def pairwise_variants(reference,query):
 aligner=PairwiseAligner(scoring='blastn');aln=aligner.align(reference,query)[0];a,b=aln[0],aln[1];ri=qi=0;rows=[]
 for x,y in zip(a,b):
  if x!=y:rows.append({'reference_pos':ri+1 if x!='-' else ri,'query_pos':qi+1 if y!='-' else qi,'reference':x,'query':y,'type':'insertion' if x=='-' else 'deletion' if y=='-' else 'substitution'})
  ri+=x!='-';qi+=y!='-'
 return rows
