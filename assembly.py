# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Conservative ungapped Sanger assembly and external assembler adapters."""
import copy,json,os,subprocess
from pathlib import Path
from Bio.Seq import Seq
from Bio.SeqRecord import SeqRecord
from Bio import SeqIO
from Bio.Data.IUPACData import ambiguous_dna_values
from core import propose_trim
from engines_api import locate
BASES={k:set(v) for k,v in ambiguous_dna_values.items()};IUPAC={frozenset(v):k for k,v in BASES.items() if k!='X'}

def overlap(a,b,minimum,identity):
 best=None
 # Ungapped dovetail only; ambiguous calls do not count as identities.
 for length in range(min(len(a),len(b)),minimum-1,-1):
  x=a[-length:];y=b[:length];valid=[(u,v) for u,v in zip(x,y) if u in 'ACGT' and v in 'ACGT']
  if len(valid)<minimum:continue
  pct=100*sum(u==v for u,v in valid)/len(valid)
  if pct>=identity:return length,pct
 return best

def sanger(records,minimum=80,identity=95,log=lambda s:None,cancel=lambda:False):
 if not 10<=minimum or not 50<=identity<=100:raise ValueError('Use sobreposição ≥10 nt e identidade entre 50 e 100%.')
 if not 2<=len(records)<=100:raise ValueError('Montagem Sanger interna: de 2 a 100 leituras por execução.')
 if max(map(len,records))>5000:raise ValueError('Montagem interna limitada a leituras de até 5000 nt.')
 nodes=[{'seq':str(r.seq).upper(),'reads':[{'name':r.id,'start':0,'end':len(r),'strand':1}]} for r in records]
 while len(nodes)>1:
  if cancel():raise RuntimeError('Montagem cancelada.')
  best=None
  for i,a in enumerate(nodes):
   for j,b in enumerate(nodes):
    if i==j:continue
    if cancel():raise RuntimeError('Montagem cancelada.')
    for reverse in (False,True):
     seq=str(Seq(b['seq']).reverse_complement()) if reverse else b['seq']
     result=overlap(a['seq'],seq,minimum,identity)
     if result:
      length,pct=result;score=(length,pct)
      if best is None or score>best[0]:best=(score,i,j,reverse,seq)
  if best is None:break
  (length,pct),i,j,reverse,seq=best;a=nodes[i];b=nodes[j];offset=len(a['seq'])-length
  consensus=''.join(IUPAC.get(frozenset(BASES.get(x,set('ACGT'))|BASES.get(y,set('ACGT'))),'N') for x,y in zip(a['seq'][-length:],seq[:length]))
  reads=copy.deepcopy(a['reads'])
  for read in b['reads']:
   r=copy.deepcopy(read)
   if reverse:r['start'],r['end']=len(seq)-r['end'],len(seq)-r['start'];r['strand']*=-1
   r['start']+=offset;r['end']+=offset;reads.append(r)
  merged={'seq':a['seq'][:-length]+consensus+seq[length:],'reads':reads}
  log(f'Sobreposição {length} nt · {pct:.1f}% · {len(reads)} leituras\n');nodes=[node for k,node in enumerate(nodes) if k not in (i,j)]+[merged]
 return nodes

def assemble(runner,records,docs,p):
 if p['assembler'].startswith('Guiada'):
  from reference_assembly import assemble as guided
  return guided(runner,records,docs,p)
 if p.get('trim'):
  if len(docs)!=len(records):raise ValueError('Corte exige documentos com qualidade.')
  for d in docs:
   q=d.record.letter_annotations.get('phred_quality');lo,hi=propose_trim(q,20,10,50);d.trim(lo,hi)
  records=[d.record for d in docs]
 method=p['assembler']
 if method.startswith('Sanger'):
  records=copy.deepcopy(records);used=set()
  for i,r in enumerate(records):
   if r.id in used:r.id=r.id+f'_read{i+1}'
   used.add(r.id)
  SeqIO.write(records,runner.folder/'reads.fasta','fasta');nodes=sanger(records,int(p['overlap']),float(p['identity']),runner.log,runner.cancelled.is_set)
  contigs=[SeqRecord(Seq(node['seq']),id=f'contig_{i+1}',description=f'{len(node["reads"])} reads; ungapped conservative assembly') for i,node in enumerate(nodes)]
  output=runner.folder/'contigs.fasta';SeqIO.write(contigs,output,'fasta')
  (runner.folder/'assembly.json').write_text(json.dumps(nodes,indent=2),encoding='utf-8')
  return {'kind':'assembly','path':str(output),'method':'Sanger interno sem indels','notes':'Revisar repetições e orientação. Discordâncias usam IUPAC; sem qualidade consenso estimada.'}
 if method.startswith('CAP3'):
  runner.input(records)
  fasta=runner.folder/'input.fasta'
  fasta.write_bytes(fasta.read_bytes().replace(b'\r\n',b'\n'))
  exe=locate('cap3');runner.command([exe,'input.fasta','-o',str(int(p['overlap'])),'-p',str(int(float(p['identity'])))])
  contigs=[]
  for suffix in ['.cap.contigs','.cap.singlets']:
   path=runner.folder/('input.fasta'+suffix)
   if path.exists():contigs.extend(SeqIO.parse(path,'fasta'))
  if not contigs:raise ValueError('CAP3 não gerou contigs/singlets.')
  output=runner.folder/'contigs.fasta';SeqIO.write(contigs,output,'fasta');return {'kind':'assembly','path':str(output),'method':'CAP3'}
 def wslpath(path):
  r=subprocess.run(['wsl.exe','-d',p['distro'],'--','wslpath','-a',str(Path(path).resolve())],capture_output=True,text=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  if r.returncode:raise ValueError('WSL não está pronto: '+r.stderr+r.stdout)
  return r.stdout.strip()
 r1=p.get('r1','')
 if not r1:
  if not records or any('phred_quality' not in r.letter_annotations for r in records):raise ValueError('NGS: selecione leituras com Phred ou informe FASTQ R1.')
  r1=runner.folder/'reads.fastq';SeqIO.write(records,r1,'fastq')
 if not Path(r1).is_file():raise ValueError('FASTQ R1 não encontrado.')
 if p.get('r2') and not Path(p['r2']).is_file():raise ValueError('FASTQ R2 não encontrado.')
 if 'Windows' in method:
  from spades_native import run
  run(runner,Path(r1).resolve(),Path(p['r2']).resolve() if p.get('r2') else None,p['threads'],p.get('memory',4),p.get('phred','auto') if p.get('r1') else '33')
  output=runner.folder/'spades/contigs.fasta'
  if not output.is_file() or not output.stat().st_size:raise ValueError('SPAdes não produziu contigs.fasta válido.')
  return {'kind':'assembly','path':str(output),'method':'SPAdes Windows 4.3.0-dev (adaptação independente)'}
 runner.wsl_external=True
 executable=[p['spades']]
 if p['spades']=='spades.py':
  from spades_bundle import prepare
  executable=prepare(runner,p['distro'],wslpath)
 args=['wsl.exe','-d',p['distro'],'--',*executable,'-t',str(p['threads']),'-m',str(int(p.get('memory',4))),'-o',wslpath(runner.folder)+'/spades']
 if p.get('phred','auto') in ('33','64'):args+=['--phred-offset',p['phred']]
 args+=['-1',wslpath(r1),'-2',wslpath(p['r2'])] if p.get('r2') else ['-s',wslpath(r1)]
 runner.command(args);output=runner.folder/'spades/contigs.fasta'
 if not output.exists():raise ValueError('SPAdes não produziu contigs.fasta.')
 return {'kind':'assembly','path':str(output),'method':'SPAdes'}

