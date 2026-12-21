# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from pathlib import Path
import json,copy,math
from Bio.Seq import Seq
from Bio.SeqRecord import SeqRecord
from Bio.SeqFeature import SeqFeature,SimpleLocation
from Bio import SeqIO
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import NavigationToolbar2Tk
from plot_theme import FigureCanvasTkAgg
from biology import find_orfs,digest,design_primers,pcr_products,pairwise_variants
from core import Document
from tooltips import Tooltip,TIPS

AA_COLORS=dict(zip('ACDEFGHIKLMNPQRSTVWY*X',['#cfebd1','#ffe2ad','#f6c3bb','#ebc0d0','#d8c9ef','#cee6ed','#e2d0ac','#c6e5c0','#bccff0','#dce7b4','#d8cfaa','#e8c7df','#dfc8ee','#d5e0f5','#c9d7ff','#f5d1be','#e8e3b2','#c3e1d5','#ddc8e3','#c5dce5','#f0a9b3','#e0e0e0']))

def table_window(app,title,rows):
 win=tk.Toplevel(app);win.title(title);win.geometry('1000x550')
 if not rows:ttk.Label(win,text='Nenhum resultado encontrado.',padding=20).pack();return win,None
 columns=list(rows[0]);tree=ttk.Treeview(win,columns=columns,show='headings',selectmode='extended')
 for col in columns:tree.heading(col,text=col);tree.column(col,width=120)
 sy=ttk.Scrollbar(win,command=tree.yview);sy.pack(side='right',fill='y');tree.configure(yscrollcommand=sy.set);tree.pack(fill='both',expand=True)
 for i,row in enumerate(rows):tree.insert('','end',iid=str(i),values=[row[k] for k in columns])
 def export():
  p=filedialog.asksaveasfilename(parent=win,defaultextension='.json')
  if p:Path(p).write_text(json.dumps(rows,indent=2,ensure_ascii=False),encoding='utf-8')
 ttk.Button(win,text='Exportar resultados JSON',command=export).pack(pady=6);return win,tree

def orf_dialog(app):
 d=app.require()
 if not d:return
 win=tk.Toplevel(app);win.title('Identificar ORFs');win.transient(app);params={}
 for key,label,default in [('starts','Códons de início','ATG'),('stops','Códons de parada','TAA, TAG, TGA'),('minimum','Comprimento mínimo (nt, inclui parada)','90')]:
  row=ttk.Frame(win,padding=8);row.pack(fill='x');ttk.Label(row,text=label,width=44).pack(side='left');v=tk.StringVar(value=default);params[key]=v;entry=ttk.Entry(row,textvariable=v,width=30);entry.pack(side='left');Tooltip(entry,TIPS[label])
 selected=tk.BooleanVar(value=False);ttk.Checkbutton(win,text='Somente intervalo selecionado no editor',variable=selected).pack(anchor='w',padx=8)
 ttk.Label(win,text='Busca nas seis fases; apenas ORFs completas. ORF prevista não comprova gene funcional.',padding=8).pack()
 def run():
  try:
   if app.current is None or app.docs[app.current] is not d:raise ValueError('Selecione novamente o documento original para buscar ORFs.')
   original_sequence=str(d.record.seq)
   lo,hi=app.sequence_editor.selection() if selected.get() else (0,len(d.record))
   if lo==hi:raise ValueError('Selecione um intervalo de bases.')
   found=find_orfs(str(d.record.seq[lo:hi]),params['starts'].get(),params['stops'].get(),int(params['minimum'].get()))
   rows=[{'início':r['start']+lo+1,'fim':r['end']+lo,'fita':r['strand'],'fase_no_trecho':r['frame'],'nt':r['length'],'início_códon':r['start_codon'],'parada':r['stop_codon'],'ambígua':r['ambiguous']} for r in found]
   d._orf_preview=[SeqFeature(SimpleLocation(lo+r['start'],lo+r['end'],strand=r['strand']),type='ORF',qualifiers={'label':[f'ORF {i+1} ({lo+r["start"]+1}–{lo+r["end"]})']}) for i,r in enumerate(found)]
   d._orf_sequence=original_sequence
   app.sequence_editor.show_features.set(True);app.sequence_editor.redraw()
   if found:app.sequence_editor.select(lo+found[0]['start'],lo+found[0]['end'])
   result,tree=table_window(app,'ORFs completas · prévia na sequência',rows)
   ttk.Label(result,text='As ORFs estão destacadas na sequência. Fechar esta lista mantém a prévia; editar bases a invalida.').pack()
   def clear_preview():
    d._orf_preview=[];app.render()
   ttk.Button(result,text='Limpar prévia na sequência',command=clear_preview).pack(pady=4)
   if tree:
    def annotate():
     ids=tree.selection()
     if not ids:return
     if str(d.record.seq)!=original_sequence:app.error('A sequência mudou. Busque as ORFs novamente.');return
     d.checkpoint(f'Anotadas {len(ids)} ORFs previstas.')
     for item in ids:
      r=found[int(item)];d.record.features.append(SeqFeature(SimpleLocation(lo+r['start'],lo+r['end'],strand=r['strand']),type='ORF',qualifiers={'label':[f'ORF_{lo+r["start"]+1}_{lo+r["end"]}'],'note':['Previsão por códons configurados; validar biologicamente.']}))
     d._orf_preview=[];app.refresh()
    ttk.Button(result,text='Anotar ORFs selecionadas',command=annotate).pack(pady=5)
    tree.bind('<<TreeviewSelect>>',lambda e:app.sequence_editor.select(rows[int(tree.selection()[0])]['início']-1,rows[int(tree.selection()[0])]['fim']) if tree.selection() and app.current is not None and app.docs[app.current] is d and str(d.record.seq)==original_sequence else None)
  except Exception as e:app.error(e)
 ttk.Button(win,text='Buscar ORFs',command=run).pack(pady=12)

def restriction_dialog(app):
 from restriction_gel import restriction_dialog as dialog
 return dialog(app)

def primer_dialog(app):
 from primer_ui import primer_dialog as dialog
 return dialog(app)


def pcr_dialog(app):
 d=app.require()
 if not d:return
 win=tk.Toplevel(app);win.title('PCR in silico · correspondência exata');values=[]
 for label in ['Primer forward (5′→3′)','Primer reverse (5′→3′)']:
  ttk.Label(win,text=label,padding=6).pack(anchor='w');v=tk.StringVar();values.append(v);line=ttk.Frame(win);line.pack(fill='x',padx=10);ttk.Entry(line,textvariable=v,width=60).pack(side='left')
  def choose(var=v):
   from oligo_ui import OligoWindow
   def pick(rows):
    if len(rows)!=1:messagebox.showinfo('PCR','Selecione apenas um oligo para este campo.',parent=win);return
    var.set(rows[0]['sequence'])
   OligoWindow(app,on_pick=pick)
  ttk.Button(line,text='Escolher do banco…',command=choose).pack(side='left',padx=4)
 ttk.Label(win,text='Pesquisa exata no molde selecionado; não prevê eficiência de PCR nem tolerância a mismatches.',padding=10).pack()
 def run():
  try:
   products=pcr_products(str(d.record.seq),values[0].get(),values[1].get(),d.record.annotations.get('topology')=='circular');result,tree=table_window(app,'Produtos PCR previstos',[{k:v for k,v in r.items() if k!='sequence'} for r in products])
   if tree:
    def extract():
     for item in tree.selection():
      r=products[int(item)];record=SeqRecord(Seq(r['sequence']),id=d.record.id+'_PCR_'+str(int(item)+1),description='Produto previsto por correspondência exata');new=Document(record,folder=d.folder);new.dirty=True;app.docs.append(new)
     app.library_dirty=True;app.refresh(len(app.docs)-1)
    ttk.Button(result,text='Adicionar produtos selecionados à biblioteca',command=extract).pack(pady=6)
  except Exception as e:app.error(e)
 ttk.Button(win,text='Localizar produtos',command=run).pack(pady=10)

def variants_dialog(app):
 docs=app.selected_documents()
 if len(docs)!=2:app.error('Selecione duas sequências: a primeira será a referência.');return
 if len(docs[0].record)*len(docs[1].record)>100_000_000:app.error('Comparação limitada a 100 milhões de células nesta versão.');return
 table_window(app,'Diferenças por alinhamento global · sem chamada estatística de variantes',pairwise_variants(str(docs[0].record.seq),str(docs[1].record.seq)))
