# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Local BLAST queries, annotation transfer, and transparent mapping summaries."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import copy,json,threading,queue,uuid
from pathlib import Path
from Bio import SeqIO
from Bio.Seq import Seq
from Bio.Align import PairwiseAligner
from Bio.SeqFeature import SimpleLocation,CompoundLocation
from core import revised
from engines_api import Runner,locate
from app_paths import DATA_ROOT as ROOT
from extras_ui import table_window
from trimming import effective_record
from tooltips import Tooltip

def run_blast(runner,queries,subjects,evalue=.001):
 def renamed(records,prefix):
  result=[];mapping={}
  for i,r in enumerate(records):
   item=copy.deepcopy(r);item.id=prefix+str(i+1);item.description='';mapping[item.id]=r.id;result.append(item)
  return result,mapping
 query,qnames=renamed(queries,'Q');subject,snames=renamed(subjects,'S');SeqIO.write(query,runner.folder/'query.fasta','fasta');SeqIO.write(subject,runner.folder/'subject.fasta','fasta')
 runner.command([locate('blast'),'-query','query.fasta','-subject','subject.fasta','-task','blastn','-evalue',str(evalue),'-outfmt','6 qseqid sseqid pident length qstart qend sstart send evalue bitscore','-out','hits.tsv'])
 rows=[]
 for line in (runner.folder/'hits.tsv').read_text().splitlines():
  q,s,pct,length,qs,qe,ss,se,e,bits=line.split('\t');rows.append({'consulta':qnames[q],'referência':snames[s],'identidade_%':float(pct),'alinhamento_nt':int(length),'consulta_início':int(qs),'consulta_fim':int(qe),'referência_início':int(ss),'referência_fim':int(se),'E_value':float(e),'bit_score':float(bits)})
 return rows

def blast_dialog(app):
 docs=app.selected_documents()
 if not docs:app.error('Selecione pelo menos uma sequência consulta.');return
 win=tk.Toplevel(app);win.title('BLASTn local · dados permanecem no computador');win.geometry('720x500');ttk.Label(win,text='Consulta: primeiro documento selecionado. Alvos: demais selecionados ou FASTA abaixo.',padding=10,wraplength=680).pack(anchor='w')
 subject=tk.StringVar();row=ttk.Frame(win,padding=7);row.pack(fill='x');entry=ttk.Entry(row,textvariable=subject,width=60);entry.pack(side='left',fill='x',expand=True);Tooltip(entry,'Opcional: FASTA com sequências alvo. Se vazio, usa todos os documentos selecionados exceto o primeiro.')
 def choose():
  p=filedialog.askopenfilename(parent=win,filetypes=[('FASTA','*.fasta *.fa *.fna')])
  if p:subject.set(p)
 ttk.Button(row,text='FASTA alvo…',command=choose).pack(side='left');value=tk.StringVar(value='0.001');row=ttk.Frame(win,padding=7);row.pack(fill='x');ttk.Label(row,text='E-value máximo').pack(side='left');entry=ttk.Entry(row,textvariable=value,width=15);entry.pack(side='left',padx=10);Tooltip(entry,'Quanto menor, mais rigoroso o filtro de correspondências. 0.001 é um ponto de partida; depende do tamanho e da finalidade da busca.')
 log=tk.Text(win,height=12);log.pack(fill='both',expand=True,padx=10);events=queue.Queue();state={'running':False,'runner':None}
 def execute():
  if state['running'] or app.busy:return
  try:
   e=float(value.get())
   if e<=0:raise ValueError('E-value deve ser positivo.')
   targets=list(SeqIO.parse(subject.get(),'fasta')) if subject.get() else [effective_record(d.record) for d in docs[1:]]
   if not targets:raise ValueError('Selecione ao menos dois documentos ou informe um FASTA alvo.')
   runner=Runner(ROOT/'analyses'/uuid.uuid4().hex[:12],lambda s:events.put(('log',s)));state.update(running=True,runner=runner);app.busy=True
   def worker():
    try:
     rows=run_blast(runner,[effective_record(docs[0].record)],targets,e);(runner.folder/'hits.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False),encoding='utf-8');events.put(('done',rows))
    except Exception as exc:events.put(('error',str(exc)))
   threading.Thread(target=worker,daemon=True).start()
  except Exception as e:app.error(e)
 def poll():
  try:
   while True:
    kind,data=events.get_nowait()
    if kind=='log':log.insert('end',data);log.see('end')
    else:
     state['running']=False;app.busy=False
     if kind=='error':app.error(data)
     else:table_window(app,'Correspondências BLASTn locais',data)
  except queue.Empty:pass
  if win.winfo_exists():win.after(100,poll)
 def close():
  if state['running']:messagebox.showinfo('Em execução','Cancele ou aguarde o resultado.',parent=win)
  else:win.destroy()
 ttk.Button(win,text='Executar BLAST local',command=execute).pack(pady=8);ttk.Button(win,text='Cancelar execução',command=lambda:state['runner'].cancel() if state['runner'] else None).pack(pady=3);win.protocol('WM_DELETE_WINDOW',close);poll()

def transfer_features(source,target,minimum_identity=90,minimum_coverage=90):
 if len(source)*len(target)>100_000_000:raise ValueError('Transferência limitada a 100 milhões de células.')
 aligner=PairwiseAligner(scoring='blastn');a=str(source.seq);b=str(target.seq);forward=aligner.align(a,b)[0];reverse=aligner.align(a,str(Seq(b).reverse_complement()))[0];aln=forward if forward.score>=reverse.score else reverse;orientation=1 if aln is forward else -1
 mapping={};matches={};i=j=0
 for x,y in zip(aln[0],aln[1]):
  if x!='-' and y!='-':mapping[i]=j if orientation==1 else len(target)-1-j;matches[i]=x==y and x in 'ACGT'
  i+=x!='-';j+=y!='-'
 result=[]
 for original in source.features:
  if original.type=='source' or original.location is None:continue
  positions=list(original.location);mapped=[p for p in positions if p in mapping]
  if not mapped:continue
  coverage=100*len(mapped)/len(positions);identity=100*sum(matches[p] for p in mapped)/len(mapped)
  if coverage<minimum_coverage or identity<minimum_identity:continue
  # Boundaries are transferred per original part; indels are retained inside the interval.
  parts=[]
  for part in original.location.parts:
   coordinates=[mapping[p] for p in range(int(part.start),int(part.end)) if p in mapping]
   if coordinates:parts.append(SimpleLocation(min(coordinates),max(coordinates)+1,strand=(part.strand or 1)*orientation))
  f=copy.deepcopy(original);f.location=parts[0] if len(parts)==1 else CompoundLocation(parts,operator=getattr(original.location,'operator','join'));revised(f,'anotação transferida por alinhamento; limites exigem revisão');result.append((f,coverage,identity))
 return result

def transfer_dialog(app):
 docs=app.selected_documents()
 if len(docs)<2:app.error('Selecione fonte anotada primeiro e depois os documentos de destino.');return
 source=docs[0];proposals=[];rows=[]
 try:
  for d in docs[1:]:
   for f,c,i in transfer_features(source.record,d.record):
    proposals.append((d,f));rows.append({'destino':d.record.id,'tipo':f.type,'nome':f.qualifiers.get('label',f.qualifiers.get('gene',['']))[0],'início':int(f.location.start)+1,'fim':int(f.location.end),'cobertura_%':round(c,2),'identidade_%':round(i,2)})
  win,tree=table_window(app,'Prévia de transferência · mínimo 90% identidade / cobertura',rows)
  if tree:
   def apply():
    touched=set()
    for item in tree.selection():
     d,f=proposals[int(item)]
     if id(d) not in touched:d.checkpoint('Transferência de anotações de '+source.record.id);touched.add(id(d))
     d.record.features.append(copy.deepcopy(f))
    app.refresh();win.destroy()
   ttk.Button(win,text='Aplicar anotações selecionadas (revisar CDS)',command=apply).pack(pady=8)
 except Exception as e:app.error(e)
