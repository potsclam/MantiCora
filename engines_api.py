# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Local reproducible execution of independently distributed bioinformatics tools."""
from pathlib import Path
import os,sys,json,subprocess,threading,hashlib,re,copy
from Bio import SeqIO

from app_paths import ROOT,DATA_ROOT,engine_settings

def locate(name):
 patterns={'mafft':'mafft.bat','iqtree':'iqtree2.exe','mrbayes':'mb.3.2.7-win64.exe','cap3':'cap3.exe','blast':'blastn.exe'}
 config=engine_settings()
 if not config.exists():config=ROOT/'engines.json'
 settings=json.loads(config.read_text(encoding='utf-8')) if config.exists() else {}
 if settings.get(name) and Path(settings[name]).is_file():return Path(settings[name]).resolve()
 matches=list((DATA_ROOT/'engines').rglob(patterns[name]))
 if DATA_ROOT!=ROOT:matches+=list((ROOT/'engines').rglob(patterns[name]))
 if not matches:raise ValueError(f'{name}: ferramenta não instalada. Configure em Ferramentas externas.')
 return matches[0].resolve()

class Runner:
 def __init__(self,folder,log=lambda s:None):
  self.folder=Path(folder).resolve();self.folder.mkdir(parents=True,exist_ok=True);self.log=log;self.cancelled=threading.Event();self.process=None;self._process_lock=threading.RLock();self._tree=None;self.run_state={}
 def cancel(self):
  with self._process_lock:
   if self.run_state.get('state')=='completed':return False
   self.cancelled.set()
   if self._tree:self._tree.terminate()
   elif self.process and self.process.poll() is None:self.process.terminate()
  return True
 def command(self,args,env=None):
  if self.cancelled.is_set():raise RuntimeError('Análise cancelada.')
  args=[str(a) for a in args];self.log(subprocess.list2cmdline(args)+'\n')
  with (self.folder/'commands.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(args,ensure_ascii=False)+'\n')
  with (self.folder/'console.log').open('a',encoding='utf-8') as log:
   try:
    with self._process_lock:
     if self.cancelled.is_set():raise RuntimeError('Análise cancelada.')
     flags=getattr(subprocess,'CREATE_NO_WINDOW',0)
     if os.name=='nt':
      from process_tree import ProcessTree
      self._tree=ProcessTree();flags|=4
     self.process=subprocess.Popen(args,cwd=self.folder,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace',creationflags=flags)
     if self._tree:
      try:self._tree.attach_resume(self.process)
      except Exception:self.process.kill();self.process.wait();raise
    for line in self.process.stdout:log.write(line);log.flush();self.log(line)
    code=self.process.wait()
   finally:
    with self._process_lock:
     if self._tree:self._tree.close();self._tree=None
    if self.process and self.process.stdout:self.process.stdout.close()
  if self.cancelled.is_set():raise RuntimeError('Análise cancelada; arquivos parciais não são resultados concluídos.')
  if code:raise RuntimeError(f'Ferramenta terminou com código {code}. Consulte console.log; saída não validada.')
 def input(self,records):
  if len(records)<2:raise ValueError('Selecione pelo menos duas sequências.')
  names={};data=[]
  for i,r in enumerate(records):
   s=str(r.seq).upper()
   if not s or set(s)-set('ACGTRYSWKMBDHVN-'):raise ValueError('Este fluxo requer DNA/IUPAC.')
   item=copy.deepcopy(r);item.id=f'T{i+1:04d}';item.description='';names[item.id]=r.id;data.append(item)
  SeqIO.write(data,self.folder/'input.fasta','fasta');self.names=names
  (self.folder/'names.json').write_text(json.dumps(names,ensure_ascii=False,indent=2),encoding='utf-8')
  (self.folder/'input.sha256').write_text(hashlib.sha256((self.folder/'input.fasta').read_bytes()).hexdigest())
  return data
 def mafft(self,records,strategy='auto',threads=2,direction=False):
  data=self.input(records)
  if any('-' in str(r.seq) for r in data):
   for r in data:r.letter_annotations={};r.seq=r.seq.replace('-','')
   SeqIO.write(data,self.folder/'input.fasta','fasta')
  exe=locate('mafft');env=os.environ.copy();env['MAFFT_BINARIES']='/usr/lib/mafft';env['PATH']=str(exe.parent/'usr/bin')+os.pathsep+env.get('PATH','')
  flags={'auto':['--auto'],'L-INS-i':['--localpair','--maxiterate','1000'],'G-INS-i':['--globalpair','--maxiterate','1000'],'FFT-NS-2':['--retree','2','--maxiterate','0']}[strategy]
  args=[exe.parent/'usr/bin/bash.exe','/usr/bin/mafft','--thread',str(threads),*flags]
  if direction:args+=['--adjustdirectionaccurately']
  args+=['--out','alignment.internal.fasta','input.fasta'];self.command(args,env)
  alignment=list(SeqIO.parse(self.folder/'alignment.internal.fasta','fasta'))
  if len(alignment)!=len(records) or len({len(r) for r in alignment})!=1:raise ValueError('MAFFT não gerou um alinhamento completo.')
  self.reversed=[]
  for r in alignment:
   reverse=r.id.startswith('_R_');key=r.id[3:] if reverse else r.id
   if reverse:self.reversed.append(self.names[key])
   r.id=self.names[key];r.description='reverse-complemented' if reverse else ''
  SeqIO.write(alignment,self.folder/'alignment.fasta','fasta')
  self.log('Orientações invertidas: '+(', '.join(self.reversed) or 'nenhuma')+'\n')
  return alignment
 def phylogeny(self,records,method='ML',criterion='BIC',threads=2,bootstrap=1000,generations=1000000,burnin=.25,seed=1729):
  if len(records)<4 or len({len(r) for r in records})!=1:raise ValueError('Árvore requer ao menos quatro sequências alinhadas, com o mesmo comprimento.')
  if len({str(r.seq) for r in records})<4:raise ValueError('Use pelo menos quatro sequências distintas.')
  if bootstrap and bootstrap<1000:raise ValueError('Bootstrap ultrarrápido: 0 ou pelo menos 1000.')
  data=self.input(records);args=[locate('iqtree'),'-s','input.fasta','-st','DNA','-m','MFP' if method=='ML' else 'MF','-mset','JC,F81,K80,HKY,SYM,GTR','-mrate','E,I,G,I+G','-merit',criterion,'-nt',str(threads),'-seed',str(seed),'-keep-ident','-pre','model']
  if method=='ML' and bootstrap:args+=['-B',str(bootstrap)]
  self.command(args)
  report=(self.folder/'model.iqtree').read_text(errors='replace');match=re.search(r'Best-fit model according to\s+[^:]+:\s*(\S+)',report)
  if not match:raise ValueError('Não foi possível identificar o modelo no relatório IQ-TREE.')
  model=match.group(1);self.log('Modelo selecionado: '+model+'\n')
  if method=='ModelFinder':return {'model':model,'report':str(self.folder/'model.iqtree')}
  if method=='ML':return {'model':model,'tree':str(self.folder/'model.treefile'),'format':'newick','support':'bootstrap ultrarrápido' if bootstrap else 'sem suporte calculado'}
  lset,prset=mb_model(model)
  matrix='\n'.join(r.id+' '+str(r.seq) for r in data)
  script=f'#NEXUS\nbegin data; dimensions ntax={len(data)} nchar={len(data[0])}; format datatype=dna missing=? gap=-; matrix\n{matrix}\n; end;\nbegin mrbayes; set autoclose=yes nowarn=yes seed={seed} swapseed={seed+1};\nlset {lset}; prset {prset};\nmcmcp ngen={generations} nruns=2 nchains=4 samplefreq=100 printfreq=1000 diagnfreq=1000 filename=bayes; mcmc;\nsump relburnin=yes burninfrac={burnin}; sumt relburnin=yes burninfrac={burnin}; end;\n'
  (self.folder/'analysis.nex').write_text(script,encoding='ascii');self.command([locate('mrbayes'),'analysis.nex'])
  tree=self.folder/'bayes.con.tre'
  if not tree.exists():raise ValueError('MrBayes não gerou a árvore consenso esperada.')
  return {'model':model,'tree':str(tree),'format':'nexus','support':'probabilidade posterior','convergence':'Revisar ASDSF, PSRF, ESS e estacionariedade; conclusão não comprova convergência.'}

def mb_model(model):
 parts=model.split('+');base=parts[0];nst={'JC':1,'JC69':1,'F81':1,'K80':2,'K2P':2,'HKY':2,'SYM':6,'GTR':6}
 if base not in nst or any(p not in ('F','FO','FQ','I','G4','G') for p in parts[1:]):raise ValueError('Modelo não suportado no MrBayes: '+model)
 gamma=any(p in parts for p in ['G','G4']);inv='I' in parts;rate='invgamma' if gamma and inv else 'gamma' if gamma else 'propinv' if inv else 'equal'
 freq='fixed(equal)' if base in ('JC','JC69','K80','K2P','SYM') else 'dirichlet(1,1,1,1)'
 return f'nst={nst[base]} rates={rate} ngammacat=4',f'statefreqpr={freq}'


def read_tree(path,format):
 from Bio import Phylo
 import io
 if format!='nexus':return Phylo.read(path,format)
 text=Path(path).read_text(errors='replace');match=re.search(r'\btree\s+\S+\s*=\s*(.*?;)',text,re.I|re.S)
 if not match:raise ValueError('Árvore não encontrada no arquivo NEXUS.')
 newick=match.group(1)
 def support(m):
  found=re.search(r'(?:^|[,&])prob=([0-9.eE+-]+)',m.group(1))
  return ')'+(found.group(1) if found else '')
 newick=re.sub(r'\)\[([^\]]*)\]',support,newick)
 newick=re.sub(r'\[[^\]]*\]','',newick)
 tree=Phylo.read(io.StringIO(newick),'newick');names={}
 translation=re.search(r'\btranslate\s+(.*?);',text,re.I|re.S)
 if translation:
  for entry in translation.group(1).split(','):
   item=entry.strip().split(None,1)
   if len(item)==2:names[item[0]]=item[1].strip().strip("'")
 for node in tree.find_clades():
  if node.is_terminal():node.name=names.get(node.name,node.name)
  if getattr(node,'comment',None):
   prob=re.search(r'(?:^|[,&])prob=([0-9.eE+-]+)',node.comment)
   if prob:node.confidence=float(prob.group(1))
 return tree
