# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
from appearance import Canvas
"""Floating analysis dialogs consuming live in-memory library documents."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from pathlib import Path
import copy,json,queue,threading,uuid,os,time
from Bio import SeqIO,Phylo
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import NavigationToolbar2Tk
from plot_theme import FigureCanvasTkAgg
from engines_api import Runner,read_tree
from app_paths import DATA_ROOT as ROOT
from tooltips import Tooltip,TIPS
from trimming import effective_record

class AnalysisWindow(tk.Toplevel):
 def __init__(self,app,kind='alignment',records=None,source_documents=None,method='ML',alignment_name=None):
  if kind=='automation':kind='tree' # Old analysis cards open only the reviewable tree form.
  super().__init__(app);self.app=app;self.kind=kind;self.runner=None;self.running=False;self.events=queue.Queue();self.title({'alignment':'Alinhamento · MAFFT','tree':'Árvore · IQ-TREE / MrBayes','assembly':'Montagem','automation':'Automação · MAFFT → árvore'}[kind]);self.geometry('870x720');self.minsize(730,580);self.transient(app)
  self.fixed_method=method
  if kind in ('tree','automation'):self.title({'ML':'IQ-TREE · máxima verossimilhança','MrBayes':'MrBayes · inferência bayesiana','ModelFinder':'ModelFinder · seleção de modelo'}[method])
  sources=source_documents if source_documents is not None else app.selected_documents()
  if kind in ('tree','automation') and records is None and len(sources)==1 and sources[0].analysis:
   from linked_analysis import analysis_state
   states=analysis_state(sources[0],app.docs)
   if len(states)!=1 or states[0]['missing'] or states[0]['unplaced'] or states[0]['unmapped']:
    self.destroy();messagebox.showerror('Alinhamento','Abra o documento e escolha um contig válido antes da análise.',parent=app);return
   from Bio.Seq import Seq
   from Bio.SeqRecord import SeqRecord
   records=[SeqRecord(Seq(r['sequence']),id=r['doc'].record.id,description='') for r in states[0]['rows']]
  self.alignment_name=alignment_name or (sources[0].record.id if len(sources)==1 and sources[0].analysis else 'Alinhamento')
  sources=[d for d in sources if not d.analysis]
  self.records=copy.deepcopy(records if records is not None else [d.record for d in sources]);self.docs=copy.deepcopy(sources) if records is None else []
  compact=kind!='assembly'
  if compact:self.geometry('710x760');self.minsize(620,650)
  # Reserve the action/status area before the expandable settings consume space.
  footer=ttk.Frame(self);footer.pack(side='bottom',fill='x')
  ttk.Label(self,text=self.title(),font=('Segoe UI',11,'bold'),padding=10).pack(anchor='w')
  self.list=None
  if not compact:
   data=ttk.LabelFrame(self,text='Sequências da biblioteca',padding=8);data.pack(fill='x',padx=12)
   self.list=tk.Listbox(data,selectmode='extended',height=5,exportselection=False)
   for r in self.records:self.list.insert('end',f'{r.id}  ·  {len(r):,} nt')
   self.list.selection_set(0,'end');self.list.pack(fill='x')
  options_parent=self;preferences_parent=self
  if kind in ('tree','automation') and method=='MrBayes':
   notebook=ttk.Notebook(self);notebook.pack(fill='both',expand=True,padx=8)
   preferences_parent=ttk.Frame(notebook);code_parent=ttk.Frame(notebook);notebook.add(preferences_parent,text='Configurações');notebook.add(code_parent,text='Código MrBayes')
  if kind in ('tree','automation'):
   holder=ttk.Frame(preferences_parent);holder.pack(fill='both',expand=True,padx=10)
   canvas=Canvas(holder,highlightthickness=0,height=430);scroll=ttk.Scrollbar(holder,command=canvas.yview);scroll.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True);canvas.configure(yscrollcommand=scroll.set)
   options_parent=ttk.Frame(canvas);item=canvas.create_window(0,0,window=options_parent,anchor='nw')
   options_parent.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
   canvas.bind('<Configure>',lambda e:canvas.itemconfigure(item,width=e.width))
   self.options_canvas=canvas
  options=tk.Frame(options_parent,bg='#f8f8f8',bd=1,relief='solid');options.pack(fill='x',padx=10,pady=4)
  if compact:
   heading=tk.Frame(options,bg='#b8b8b8');heading.pack(fill='x')
   for text in ('Opção','Configuração'):tk.Label(heading,text=text,bg='#b8b8b8',font=('Segoe UI',9,'bold')).pack(side='left',fill='x',expand=True,pady=5)
  self.strategy=tk.StringVar(value='auto');self.direction=tk.BooleanVar(value=False);self.threads=tk.IntVar(value=2);self.prealign=tk.BooleanVar(value=False);self.method=tk.StringVar(value=method);self.criterion=tk.StringVar(value='BIC');self.boot=tk.IntVar(value=1000);self.generations=tk.IntVar(value=1000000);self.burnin=tk.DoubleVar(value=.25);self.seed=tk.IntVar(value=1729)
  self.values={}
  self.option_widgets={}
  def section(text):
   tk.Label(options,text=text.upper(),bg='#e6e6e6',fg='#079ba5',font=('Segoe UI',9,'bold'),anchor='center',pady=4).pack(fill='x')
  def row(label,var,choices=None):
   line=tk.Frame(options,bg='#f8f8f8');line.pack(fill='x')
   tk.Label(line,text=label+'  →',bg='#f8f8f8',fg='#304d65',anchor='e',width=34,pady=4).pack(side='left')
   entry=ttk.Combobox(line,textvariable=var,values=choices,state='readonly',width=26) if choices else ttk.Entry(line,textvariable=var,width=28)
   entry.pack(side='left',fill='x',expand=True,padx=(4,1));self.option_widgets[label]=entry
   Tooltip(entry,TIPS.get(label,'Configure esta opção conforme o tipo de análise.'));return line
  def check(label,var):
   line=tk.Frame(options,bg='#f8f8f8');line.pack(fill='x')
   tk.Label(line,text=label+'  →',bg='#f8f8f8',fg='#304d65',anchor='e',width=34,pady=4).pack(side='left')
   ttk.Checkbutton(line,variable=var).pack(side='left',padx=4)
  if kind=='alignment':
   section('Alinhamento · MAFFT')
   row('Estratégia MAFFT',self.strategy,['auto','L-INS-i','G-INS-i','FFT-NS-2']);check('Detectar orientação',self.direction)
  if kind=='tree':
   ttk.Label(options,text='Use um alinhamento revisado e corte as pontas antes de executar.',padding=6).pack(fill='x')
  if kind in ('tree','automation'):
   from phylo_preferences import populate
   populate(self,method,section,row,check)
   if method=='MrBayes':
    from mrbayes_editor import build_editor
    build_editor(self,code_parent)
  if kind=='assembly':
   self.assembler=tk.StringVar(value='Sanger — sobreposição conservadora');row('Montador',self.assembler,['Sanger — sobreposição conservadora','CAP3 externo','Guiada por referência · BLASTn','SPAdes / Windows (experimental)','SPAdes / WSL'])
   assembly_lines={}
   self.reference_choices={f'{i+1}: {d.record.id}':d.uid for i,d in enumerate(self.docs)}
   self.reference_choice=tk.StringVar(value='')
   assembly_lines['reference']=row('Referência (selecione)',self.reference_choice,list(self.reference_choices) or [''])
   self.values['reference_coverage']=tk.StringVar(value='70')
   assembly_lines['reference_coverage']=row('Cobertura mínima da leitura (%)',self.values['reference_coverage'])
   for key,label,default in [('overlap','Sobreposição mínima (nt)','80'),('identity','Identidade mínima (%)','95'),('r1','FASTQ R1 (NGS, opcional)',''),('r2','FASTQ R2 (NGS, opcional)',''),('memory','Memória SPAdes (GB)','4'),('distro','Distribuição WSL','Ubuntu'),('spades','Executável Linux SPAdes','spades.py')]:
    v=tk.StringVar(value=default);self.values[key]=v;line=row(label,v)
    assembly_lines[key]=line
    if key in ('r1','r2'):ttk.Button(line,text='Arquivo…',command=lambda k=key:self.choose_read(k)).pack(side='left',padx=4)
   self.values['phred']=tk.StringVar(value='auto');assembly_lines['phred']=row('Codificação Phred',self.values['phred'],['auto','33','64'])
   def assembly_options(*_):
    method=self.assembler.get();ngs=method.startswith('SPAdes')
    previous=self.option_widgets['Montador'].master
    for key,line in assembly_lines.items():
     enabled=(method.startswith('Guiada') if key in ('reference','reference_coverage') else ngs if key in ('r1','r2','memory','phred') else 'WSL' in method if key in ('distro','spades') else not ngs)
     line.pack_forget()
     if enabled:line.pack(fill='x',after=previous);previous=line
     for widget in line.winfo_children():
      if isinstance(widget,(ttk.Entry,ttk.Button)):widget.configure(state=('readonly' if isinstance(widget,ttk.Combobox) else 'normal') if enabled else 'disabled')
   self.assembler.trace_add('write',assembly_options);assembly_options()
   self.trim=tk.BooleanVar(value=False);ttk.Checkbutton(options,text='Cortar cópias das leituras Sanger por Phred Q20 / janela 10',variable=self.trim).pack(anchor='w')
  if kind not in ('tree','automation'):section('Recursos do sistema');row('CPUs',self.threads)
  if hasattr(self,'options_canvas'):
   def bind_scroll(widget):
    widget.bind('<MouseWheel>',lambda e:(self.options_canvas.yview_scroll(-1 if e.delta>0 else 1,'units'),'break')[1])
    for child in widget.winfo_children():bind_scroll(child)
   bind_scroll(options_parent)
  from conveniences import favorites
  variables={k:v for k,v in vars(self).items() if isinstance(v,tk.Variable)};variables.pop('method',None);variables.update(getattr(self,'phylo_vars',{}));variables.update({k:v for k,v in self.values.items() if k not in ('r1','r2')});favorites(footer,app,'analysis_'+kind+('_'+method if kind in ('tree','automation') else ''),variables)
  self.activity=tk.StringVar(value='Pronto para executar');self.started=None
  ttk.Label(footer,textvariable=self.activity,padding=(12,2)).pack(fill='x')
  self.progress=ttk.Progressbar(footer,mode='indeterminate');self.progress.pack(fill='x',padx=12,pady=3)
  self.log=tk.Text(footer,height=3,font=('Consolas',9),wrap='word');self.log.pack(fill='x',padx=12,pady=5)
  bar=ttk.Frame(footer,padding=10);bar.pack(fill='x');self.runbutton=ttk.Button(bar,text='Executar',command=self.start);self.runbutton.pack(side='right');ttk.Button(bar,text='Cancelar execução',command=self.cancel).pack(side='right',padx=6)
  ttk.Button(bar,text='Configurar ferramentas',command=lambda:configure_engines(app)).pack(side='left');self.protocol('WM_DELETE_WINDOW',self.close);self.after(100,self.poll)
 def choose_read(self,key):
  p=filedialog.askopenfilename(parent=self,filetypes=[('FASTQ','*.fastq *.fq *.gz')])
  if p:self.values[key].set(p)
 def cancel(self):
  from analysis_queue import queue_for
  queue_for(self.app).cancel(self)
 def close(self):
  if self.running:messagebox.showinfo('Em execução','Cancele a execução ou aguarde o resultado.',parent=self);return
  self.destroy()
 def start(self):
  if self.running:return
  try:
   indices=list(self.list.curselection()) if self.list is not None else list(range(len(self.records)));records=[self.records[i] for i in indices]
   custom=self.fixed_method=='MrBayes' and hasattr(self,'use_custom_code') and self.use_custom_code.get()
   params=dict(strategy=self.strategy.get(),direction=self.direction.get(),threads=self.threads.get(),method=self.method.get(),criterion=self.criterion.get(),bootstrap=self.boot.get(),generations=1000 if custom else self.generations.get(),burnin=.25 if custom else self.burnin.get(),seed=self.seed.get(),prealign=False)
   if not 1<=params['threads']<=64:raise ValueError('Informe entre 1 e 64 CPUs.')
   if self.kind!='assembly' and len(records)<2:raise ValueError('Selecione pelo menos duas sequências na biblioteca antes de abrir esta janela.')
   if self.kind in ('tree','automation'):
    if len(records)<4:raise ValueError('Selecione pelo menos quatro sequências alinhadas.')
    from phylo_engine import validate
    params['method']=self.fixed_method
    if custom:params['phylo_options']={'seed':self.seed.get(),'gap_mode':'Manter','custom_code':self.custom_code.get('1.0','end')}
    else:params['phylo_options']={k:v.get() for k,v in self.phylo_vars.items()}
    if custom and params['prealign']:raise ValueError('Desmarque Alinhar antes da filogenia: o código usa as coordenadas do alinhamento atual.')
    params['phylo_options']['alignment_name']=self.alignment_name
    validate(self.fixed_method,params['phylo_options'])
   if self.kind=='assembly':params.update({k:v.get() for k,v in self.values.items()});params.update(assembler=self.assembler.get(),trim=self.trim.get())
   if self.kind=='assembly' and self.assembler.get().startswith('Guiada'):
    params['reference_uid']=self.reference_choices.get(self.reference_choice.get())
    if params['reference_uid'] not in [self.docs[i].uid for i in indices]:raise ValueError('Escolha uma referência e mantenha-a selecionada na lista de entrada.')
    if params['trim']:raise ValueError('A montagem guiada usa os cortes já salvos nas leituras. Desmarque o corte automático por Phred.')
   folder=ROOT/'analyses'/uuid.uuid4().hex[:12];folder.mkdir(parents=True);self.runner=Runner(folder,lambda s:self.events.put(('log',s)))
   from job_status import state
   state(self.runner,'queued','Aguardando na fila.')
   (folder/'parameters.json').write_text(json.dumps(params,indent=2),encoding='utf-8')
   self.running=True;self.app.busy=True;self.runbutton.configure(state='disabled');self.log.delete('1.0','end')
   self.started=time.monotonic();self.phase='Na fila';self.progress.start(25)
   from analysis_queue import queue_for
   queue_for(self.app).submit(self,lambda:self.prepare_and_run(indices,params))
  except Exception as e:
   self.running=False;self.progress.stop();self.runbutton.configure(state='normal')
   messagebox.showerror('MantiCora',str(e),parent=self)
 def stage(self,text):
  if self.runner.cancelled.is_set():raise RuntimeError('Execução cancelada.')
  from job_status import state
  state(self.runner,'running',text)
  self.events.put(('stage',text))
 def prepare_and_run(self,indices,params):
  try:
   self.stage('Preparando leituras')
   from analysis_card import begin
   begin(self,indices,params)
   self.run_sources=[copy.deepcopy(self.docs[i]) for i in indices] if self.docs else []
   from linked_analysis import prepared_sources
   docs=prepared_sources(self.run_sources)
   if self.kind in ('tree','automation'):
    for d,source in zip(docs,self.run_sources):d.record.id=source.record.id
   records=[d.record for d in docs] if docs else [effective_record(self.records[i]) for i in indices]
   self.runner.card['effective_inputs']=[{'name':r.id,'length':len(r),'sha256':__import__('hashlib').sha256(str(r.seq).encode()).hexdigest()} for r in records]
   self.worker(records,docs,params)
  except Exception as e:self.failed(e)
 def worker(self,records,docs,p):
  try:
   self.stage('Executando '+(p.get('assembler','montador') if self.kind=='assembly' else 'MAFFT' if self.kind=='alignment' else 'análise de árvore'))
   if self.kind=='alignment':
    self.runner.mafft(records,p['strategy'],p['threads'],p['direction']);result={'kind':'alignment','path':str(self.runner.folder/'alignment.fasta')}
   elif self.kind in ('tree','automation'):
    from phylo_engine import run
    result=run(self.runner,records,p['method'],p['phylo_options']);result['kind']='report' if p['method']=='ModelFinder' else 'tree'
   else:
    from assembly import assemble
    result=assemble(self.runner,records,docs,p)
   result['folder']=str(self.runner.folder)
   if result['kind']=='alignment':result['expected_sequences']=len(records)
   if result['kind']=='tree':result['expected_taxa']=len(records)
   from job_status import validate
   validate(result)
   from analysis_card import save
   save(self.runner)
   self.runner.card['outputs']={k:result[k] for k in ('kind','path','tree','report','model','support') if k in result}
   result['provenance']=copy.deepcopy(self.runner.card)
   result['provenance']['status']={'state':'outputs_validated','detail':'Ficha preservada junto ao resultado; estado da execução na pasta original.'}
   if self.kind in ('alignment','assembly') and docs:
    from linked_analysis import create_linked
    from core import save_project
    self.stage('Organizando alinhamento e contigs')
    linked=create_linked(result,docs);result.update(linked=linked.analysis,linked_uid=linked.uid,linked_name=linked.record.id)
    linked.analysis['provenance']=result['provenance']
    save_project(self.run_sources,self.runner.folder/'source_snapshots.seqstudio.json')
   if result.get('linked'):
    self.stage('Salvando contigs e leituras vinculadas')
    from linked_view import prepare_result_documents
    result['_source_documents']=self.run_sources
    result['_prepared_documents']=prepare_result_documents(result,self.run_sources,lambda:self.stage('Salvando contigs e leituras vinculadas'))
   if result['kind'] in ('tree','report'):
    from phylo_results import bundle
    result['_archive']=bundle(result)
   self.stage('Atualizando biblioteca')
   from job_status import publish
   publish(self.runner,result)
   save(self.runner)
   self.events.put(('done',result))
  except Exception as e:self.failed(e)
 def failed(self,error):
  from job_status import state
  try:state(self.runner,'cancelled' if self.runner.cancelled.is_set() else 'failed',str(error))
  except Exception as status_error:self.events.put(('log','Falha ao registrar estado: '+str(status_error)+'\n'))
  self.events.put(('error',str(error)))
 def poll(self):
  try:
   for _ in range(80):
    kind,value=self.events.get_nowait()
    if kind=='stage':
     self.phase=value
     if hasattr(self,'_queue_job'):self._queue_job['last']=value
     continue
    if kind=='log':
     self.log.insert('end',value);self.log.see('end')
     if hasattr(self,'_queue_job'):self._queue_job['last']=value.strip()
    else:
     self.running=False;self.progress.stop();self.runbutton.configure(state='normal');self.phase='Concluído' if kind=='done' else 'Cancelado' if self.runner.cancelled.is_set() else 'Falhou'
     from analysis_queue import queue_for
     queue_for(self.app).finish(self,'Concluído' if kind=='done' else 'Cancelado' if self.runner.cancelled.is_set() else 'Falhou')
     if kind=='error':
      self.log.insert('end','\n'+self.phase+': '+value+'\nArquivos parciais preservados em '+str(self.runner.folder))
      if not self.runner.cancelled.is_set():messagebox.showerror('Análise não concluída',value,parent=self)
     else:self.log.insert('end','\nAnálise concluída.\n');show_result(self.app,value)
  except queue.Empty:pass
  if self.winfo_exists():
   if self.started is not None:
    if not self.running:self.progress.stop()
    self.activity.set(f'{self.phase} · {int(time.monotonic()-self.started)} s' if self.running else self.phase)
   self.after(100,self.poll)

def configure_engines(app):
 from engines_api import locate
 win=tk.Toplevel(app);win.title('Ferramentas externas');win.transient(app);values={}
 for name in ['mafft','iqtree','mrbayes','cap3','blast']:
  row=ttk.Frame(win,padding=6);row.pack(fill='x');ttk.Label(row,text=name,width=10).pack(side='left')
  try:value=str(locate(name))
  except ValueError:value=''
  var=tk.StringVar(value=value);values[name]=var;ttk.Entry(row,textvariable=var,width=75).pack(side='left')
  def choose(v=var):
   p=filedialog.askopenfilename(parent=win)
   if p:v.set(p)
  ttk.Button(row,text='Escolher',command=choose).pack(side='left')
 def save():
  ROOT.mkdir(parents=True,exist_ok=True)
  (ROOT/'engines.json').write_text(json.dumps({k:v.get() for k,v in values.items()},indent=2),encoding='utf-8');win.destroy()
 ttk.Button(win,text='Salvar caminhos',command=save).pack(pady=8)

def show_result(app,result):
 if result.get('kind') in ('tree','report'):
  from phylo_results import attach,open_files
  doc=attach(app,result)
  if result.get('primary_files'):open_files(app,doc)
  if result['kind']=='report':return __import__('model_results').show(app,doc)
 if result.get('linked'):
  from linked_view import attach_result
  return attach_result(app,result)
 win=tk.Toplevel(app);win.title('MantiCora · resultado');win.geometry('1100x720');bar=ttk.Frame(win,padding=8);bar.pack(fill='x')
 if result.get('kind')=='tree':ttk.Button(bar,text='Arquivos da análise / exportar…',command=lambda:open_files(app,doc)).pack(side='left')
 ttk.Button(bar,text='Abrir pasta e relatórios',command=lambda:os.startfile(result['folder'])).pack(side='left')
 if result['kind']=='tree':
  tree=read_tree(result['tree'],result['format']);mapping=json.loads((Path(result['folder'])/'names.json').read_text(encoding='utf-8'))
  for leaf in tree.get_terminals():leaf.name=mapping.get(leaf.name,leaf.name)
  ttk.Label(bar,text=f'Modelo: {result["model"]} · Suporte: {result["support"]}').pack(side='left',padx=12)
  fig=Figure(figsize=(10,5));ax=fig.add_subplot();Phylo.draw(tree,axes=ax,do_show=False);fig.tight_layout();canvas=FigureCanvasTkAgg(fig,win);canvas.get_tk_widget().pack(fill='both',expand=True);NavigationToolbar2Tk(canvas,win)
  def export_tree():
   p=filedialog.asksaveasfilename(parent=win,defaultextension='.nwk',filetypes=[('Newick','*.nwk')])
   if p:Phylo.write(tree,p,'newick')
  ttk.Button(bar,text='Exportar árvore',command=export_tree).pack(side='right')
  if 'convergence' in result:ttk.Label(win,text=result['convergence'],padding=7).pack(fill='x')
 elif result['kind'] in ('alignment','assembly'):
  records=list(SeqIO.parse(result['path'],'fasta'))
  def export_alignment():
   p=filedialog.asksaveasfilename(parent=win,defaultextension='.fasta')
   if p:SeqIO.write(records,p,'fasta')
  ttk.Button(bar,text='Exportar FASTA',command=export_alignment).pack(side='right')
  if result['kind']=='alignment':ttk.Button(bar,text='Construir árvore deste alinhamento…',command=lambda:choose_phylogeny(app,records)).pack(side='left',padx=7)
  else:
   ttk.Button(bar,text='Importar contigs na biblioteca',command=lambda:app.import_paths([result['path']])).pack(side='left',padx=7)
   ttk.Button(bar,text='Inspecionar leituras / cobertura',command=lambda:inspect_contigs(app,result)).pack(side='left',padx=7)
  holder=ttk.Frame(win);holder.pack(fill='both',expand=True);text=tk.Text(holder,font=('Consolas',10),wrap='none');ys=ttk.Scrollbar(holder,command=text.yview);ys.pack(side='right',fill='y');xs=ttk.Scrollbar(win,orient='horizontal',command=text.xview);xs.pack(fill='x');text.configure(yscrollcommand=ys.set,xscrollcommand=xs.set);text.pack(fill='both',expand=True)
  for start in range(0,max(map(len,records),default=0),100):
   text.insert('end',f'\nColunas {start+1}–{min(start+100,max(map(len,records)))}\n')
   for r in records:text.insert('end',r.id[:25].ljust(26)+str(r.seq[start:start+100])+'\n')
  text.configure(state='disabled')
 else:
  text=tk.Text(win,wrap='word',font=('Consolas',10));text.pack(fill='both',expand=True);text.insert('end',Path(result['report']).read_text(errors='replace'));text.configure(state='disabled')

def result_library(app):
 from job_status import inspect
 win=tk.Toplevel(app);win.title('Resultados e execuções incompletas');win.geometry('850x470');listing=tk.Listbox(win,font=('Segoe UI',10));listing.pack(fill='both',expand=True);items=[]
 labels={'completed':'Concluído','legacy':'Anterior · validado','cancelled':'Cancelado · arquivos parciais','failed':'Falhou · arquivos parciais','queued':'Não concluído · aguardava execução','running':'Em execução ou interrompido · não finalizado','cancelling':'Cancelamento solicitado · não finalizado','incomplete':'Incompleto / saída inválida'}
 from app_paths import ROOT as resources
 folders=set((ROOT/'analyses').glob('*'))|set((resources/'analyses').glob('*'))
 for folder in sorted(folders,key=lambda p:p.stat().st_mtime,reverse=True):
  if not folder.is_dir():continue
  status,result=inspect(folder);items.append((folder,status,result));listing.insert('end',f'{labels.get(status["state"],status["state"])} · {folder.name} · {(result or {}).get("model","")}')
 def show():
  if not listing.curselection():return
  folder,status,result=items[listing.curselection()[0]]
  if result is None:messagebox.showinfo('Resultado indisponível',labels.get(status['state'],status['state'])+'\n'+status.get('detail','')+'\nOs arquivos desta pasta não foram liberados como resultado concluído.',parent=win);return
  show_result(app,result)
 def folder():
  if listing.curselection():os.startfile(str(items[listing.curselection()[0]][0]))
 bar=ttk.Frame(win,padding=6);bar.pack(fill='x');ttk.Button(bar,text='Ficha / repetir…',command=lambda:__import__('analysis_card').show(app,folder=items[listing.curselection()[0]][0]) if listing.curselection() else None).pack(side='left');ttk.Button(bar,text='Abrir resultado validado',command=show).pack(side='left');ttk.Button(bar,text='Abrir pasta / logs',command=folder).pack(side='left',padx=5);listing.bind('<Double-1>',lambda e:show())

def inspect_contigs(app,result):
 path=Path(result['folder'])/'assembly.json'
 if not path.exists():messagebox.showinfo('Contigs','Este montador não forneceu um layout interno de leituras. Consulte os arquivos nativos na pasta do resultado.',parent=app);return
 nodes=json.loads(path.read_text(encoding='utf-8'));reads={r.id:str(r.seq) for r in SeqIO.parse(Path(result['folder'])/'reads.fasta','fasta')}
 from Bio.Seq import Seq
 win=tk.Toplevel(app);win.title('Contigs · leituras, consenso e cobertura');win.geometry('1100x720');choice=tk.StringVar(value='1');bar=ttk.Frame(win,padding=8);bar.pack(fill='x');ttk.Label(bar,text='Contig').pack(side='left');combo=ttk.Combobox(bar,textvariable=choice,values=[str(i+1) for i in range(len(nodes))],width=6,state='readonly');combo.pack(side='left')
 fig=Figure(figsize=(9,2));ax=fig.add_subplot();canvas=FigureCanvasTkAgg(fig,win);canvas.get_tk_widget().pack(fill='x');text=tk.Text(win,font=('Consolas',10),wrap='none');ys=ttk.Scrollbar(win,command=text.yview);ys.pack(side='right',fill='y');xs=ttk.Scrollbar(win,orient='horizontal',command=text.xview);xs.pack(side='bottom',fill='x');text.configure(yscrollcommand=ys.set,xscrollcommand=xs.set);text.pack(fill='both',expand=True);text.tag_configure('conflict',background='#ffd8cf')
 def draw(event=None):
  node=nodes[int(choice.get())-1];n=len(node['seq']);coverage=[0]*n;lines=[('Consenso',node['seq'])]
  for r in node['reads']:
   for i in range(r['start'],r['end']):coverage[i]+=1
   sequence=reads[r['name']];sequence=str(Seq(sequence).reverse_complement()) if r['strand']==-1 else sequence;lines.append((r['name']+(' (−)' if r['strand']==-1 else ' (+)'),'-'*r['start']+sequence))
  ax.clear();ax.fill_between(range(1,n+1),coverage,color='#add7ce');ax.set_ylabel('Leituras');ax.set_xlabel('Posição no consenso');fig.tight_layout();canvas.draw_idle();text.configure(state='normal');text.delete('1.0','end')
  for start in range(0,n,100):
   text.insert('end',f'\n{start+1}–{min(n,start+100)}\n')
   for name,seq in lines:
    text.insert('end',name[:24].ljust(25));chunk=seq[start:start+100]
    for j,base in enumerate(chunk):text.insert('end',base,('conflict',) if base!='-' and base!=node['seq'][start+j] else ())
    text.insert('end','\n')
  text.configure(state='disabled')
 combo.bind('<<ComboboxSelected>>',draw);draw()


def choose_phylogeny(app,records=None,alignment_name=None):
 win=tk.Toplevel(app);win.title('Escolher análise filogenética');win.transient(app)
 ttk.Label(win,text='Cada ferramenta possui suas próprias configurações.',padding=12).pack()
 def choose(method):
  win.destroy();AnalysisWindow(app,'tree',records=records,method=method,alignment_name=alignment_name)
 for label,method in [('ModelFinder · selecionar modelo','ModelFinder'),('IQ-TREE · máxima verossimilhança','ML'),('MrBayes · inferência bayesiana','MrBayes')]:ttk.Button(win,text=label,command=lambda m=method:choose(m)).pack(fill='x',padx=12,pady=5)
