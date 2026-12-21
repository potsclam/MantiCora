# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Terminal trimming: Mott-like maximum scoring interval and optional constraints."""
import copy,hashlib,json
from core import propose_trim,clean_dna

def effective_record(record):
 bounds=record.annotations.get('seqstudio_trim')
 if not bounds:return copy.deepcopy(record)
 lo,hi=bounds;result=record[lo:hi];result.id=record.id;result.description=record.description;result.annotations=copy.deepcopy(record.annotations);result.annotations.pop('seqstudio_trim',None);return result

def propose(record,p):
 seq=str(record.seq);n=len(seq);q=record.letter_annotations.get('phred_quality');lo=0;hi=n
 if p.get('quality',True):
  if q is None:raise ValueError('Sem Phred: desative o critério de qualidade ou use AB1/FASTQ.')
  if p.get('method')=='Média Phred':lo,hi=propose_trim(q,float(p['q']),int(p['window']),1)
  else:
   limit=float(p['probability'])
   if not 0<limit<1:raise ValueError('Limite de probabilidade deve ser maior que 0 e menor que 1.')
   best=0;score=0;start=0;found=None
   for i,value in enumerate(q):
    score+=limit-10**(-value/10)
    if score>best:best=score;found=(start,i+1)
    if score<0:score=0;start=i+1
   if found is None:raise ValueError('Nenhum intervalo atende ao critério de qualidade.')
   lo,hi=found
 trim5=p.get('trim5',True);trim3=p.get('trim3',True)
 if not trim5:lo=0
 if not trim3:hi=n
 fixed5=int(p.get('fixed5',0));fixed3=int(p.get('fixed3',0))
 if min(fixed5,fixed3)<0:raise ValueError('Cortes fixos devem ser não negativos.')
 if trim5:lo=max(lo,fixed5)
 if trim3:hi=min(hi,n-fixed3)
 adapters=[clean_dna(x) for x in p.get('adapters','').replace(';',',').split(',') if x.strip()]
 for a in adapters:
  if trim5 and seq.startswith(a,lo):lo+=len(a)
  if trim3 and seq[:hi].endswith(a):hi-=len(a)
 maxlen=int(p.get('maxlen',0))
 if maxlen<0:raise ValueError('Comprimento máximo deve ser não negativo.')
 if maxlen and hi-lo>maxlen:
  if not trim3:raise ValueError('Ative corte 3′ para limitar o comprimento.')
  hi=lo+maxlen
 maxamb=int(p.get('maxamb',-1));maxlow=int(p.get('maxlow',-1));threshold=float(p.get('q',20))
 if maxlow>=0 and q is None:raise ValueError('Limite de bases ruins requer Phred.')
 if maxamb>=0 or maxlow>=0:
  left=lo;amb=low=0;best=None
  for right in range(lo,hi):
   amb+=seq[right] not in 'ACGT';low+=q is not None and q[right]<threshold
   while left<=right and ((maxamb>=0 and amb>maxamb) or (maxlow>=0 and low>maxlow)):
    amb-=seq[left] not in 'ACGT';low-=q is not None and q[left]<threshold;left+=1
   if (trim5 or left==lo) and (trim3 or right+1==hi) and (best is None or right+1-left>best[1]-best[0]):best=(left,right+1)
  if best is None:raise ValueError('Não há intervalo que cumpra os limites e as pontas preservadas.')
  lo,hi=best
 if not 0<=lo<hi<=n or hi-lo<int(p.get('minimum',50)):raise ValueError('O intervalo retido é vazio ou menor que o mínimo.')
 return lo,hi
