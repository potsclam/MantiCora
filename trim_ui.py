# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
import tkinter as tk
from tkinter import ttk,messagebox
import copy,json
from Bio.SeqFeature import SeqFeature,SimpleLocation
from matplotlib.figure import Figure
from plot_theme import FigureCanvasTkAgg
from trimming import propose
from tooltips import Tooltip

def trim_dialog(app):
 docs=app.selected_documents()
 if not docs:
  d=app.require()
  if not d:return
  docs=[d]
 win=tk.Toplevel(app);win.title('Cortar pontas · prévia e aplicação');win.geometry('880x800');win.transient(app);values={};proposal=[];signature=[];settings=[None]
 ttk.Label(win,text=f'Corte terminal · {len(docs)} sequência(s)',font=('Segoe UI',14,'bold'),padding=10).pack(anchor='w')
 mode=tk.StringVar(value='Marcar regiões');row=ttk.Frame(win);row.pack(fill='x',padx=12)
 for text in ['Marcar regiões','Remover pontas']:ttk.Radiobutton(row,text=text,variable=mode,value=text).pack(side='left',padx=8)
 Tooltip(row,'Marcar mantém as bases visíveis e exclui essas pontas do alinhamento, árvores, montagem e identidade. Remover encurta a sequência. As duas opções podem ser desfeitas.')
 form=ttk.Frame(win,padding=10);form.pack(fill='x');quality=tk.BooleanVar(value=True);trim5=tk.BooleanVar(value=True);trim3=tk.BooleanVar(value=True)
 ttk.Checkbutton(form,text='Aplicar critério de qualidade',variable=quality).grid(row=0,column=0,sticky='w')
 method=tk.StringVar(value='Probabilidade de erro');combo=ttk.Combobox(form,textvariable=method,values=['Probabilidade de erro','Média Phred'],state='readonly',width=25);combo.grid(row=0,column=1,sticky='w');Tooltip(combo,'Probabilidade: retém o segmento com maior soma de (limite − erro estimado). Média Phred: usa janelas aprovadas; mantém baixa qualidade interna.')
 specs=[('probability','Limite de erro por base','0.05','0,05 equivale a 5%. Diminuir torna o corte mais rigoroso. Use ponto decimal.'),('q','Q mínimo / base ruim','20','Usado na média Phred e no limite de bases ruins. Q20 corresponde a erro estimado de 1%.'),('window','Janela Phred (nt)','10','Tamanho da janela para o método Média Phred. Não altera o método Probabilidade.'),('maxlow','Máximo de bases Q abaixo do limite','-1','-1 desativa. Zero exige nenhuma base abaixo do Q informado no trecho retido.'),('maxamb','Máximo de bases ambíguas','-1','-1 desativa. Conta qualquer símbolo diferente de A, C, G ou T; zero exige trecho sem ambiguidades.'),('fixed5','Cortar pelo menos em 5′ (nt)','0','Número mínimo a remover do início; só vale se Cortar 5′ estiver marcado.'),('fixed3','Cortar pelo menos em 3′ (nt)','0','Número mínimo a remover do fim; só vale se Cortar 3′ estiver marcado.'),('minimum','Comprimento mínimo retido','50','Se restarem menos bases, o documento não será cortado; revise a prévia.'),('maxlen','Comprimento máximo (0 desativa)','0','Remove o excesso pela ponta 3′; requer Cortar 3′ habilitado.'),('adapters','Primers/adaptadores exatos nas pontas','','Sequências na orientação do molde, separadas por vírgulas. Apenas correspondências exatas nas pontas; não é busca UniVec nem aceita mismatches.')]
 for i,(key,label,default,tip) in enumerate(specs,1):
  ttk.Label(form,text=label).grid(row=i,column=0,sticky='w',pady=2);v=tk.StringVar(value=default);values[key]=v;entry=ttk.Entry(form,textvariable=v,width=47);entry.grid(row=i,column=1,sticky='ew',pady=2);Tooltip(entry,tip)
 row=ttk.Frame(win);row.pack(fill='x',padx=12);ttk.Checkbutton(row,text='Cortar 5′',variable=trim5).pack(side='left');ttk.Checkbutton(row,text='Cortar 3′',variable=trim3).pack(side='left')
 summary=tk.StringVar();ttk.Label(win,textvariable=summary,wraplength=840,padding=7).pack(fill='x')
 listing=ttk.Treeview(win,columns=('name','keep','removed'),show='headings',height=3)
 for c,label in [('name','Documento'),('keep','Intervalo retido (1-based)'),('removed','Remover 5′ / 3′')]:listing.heading(c,text=label)
 listing.pack(fill='x',padx=12)
 fig=Figure(figsize=(8,2));ax=fig.add_subplot();canvas=FigureCanvasTkAgg(fig,win);canvas.get_tk_widget().pack(fill='both',expand=True,padx=10)
 def config():return dict(**{k:v.get() for k,v in values.items()},quality=quality.get(),trim5=trim5.get(),trim3=trim3.get(),method=method.get())
 def fingerprint(d):return (str(d.record.seq),tuple(d.record.letter_annotations.get('phred_quality',[])))
 def draw(event=None):
  selected=listing.selection()
  if not selected:return
  i=int(selected[0]);d=docs[i];lo,hi=proposal[i];q=d.record.letter_annotations.get('phred_quality');ax.clear()
  if q is not None:ax.plot(range(1,len(q)+1),q,color='#4985a2',lw=.8);ax.set_ylabel('Phred')
  ax.axvspan(0,lo,color='#dcae9b',alpha=.45);ax.axvspan(hi+1,len(d.record)+1,color='#dcae9b',alpha=.45);ax.set_xlim(1,len(d.record));ax.set_xlabel('Posição antes do corte');fig.tight_layout();canvas.draw_idle()
 def preview():
  proposal.clear();signature.clear();listing.delete(*listing.get_children());applybtn.configure(state='disabled')
  try:
   p=config()
   for d in docs:proposal.append(propose(d.record,p));signature.append(fingerprint(d))
   for i,(d,(lo,hi)) in enumerate(zip(docs,proposal)):listing.insert('','end',iid=str(i),values=(d.record.id,f'{lo+1}–{hi} ({hi-lo} nt)',f'{lo} / {len(d.record)-hi}'))
   settings[0]=p;listing.selection_set('0');draw();summary.set('Prévia pronta. Confira o intervalo antes de aplicar.');applybtn.configure(state='normal')
  except Exception as e:summary.set(str(e));proposal.clear()
 def apply():
  if settings[0]!=config() or any(fingerprint(d)!=s for d,s in zip(docs,signature)):
   preview();summary.set('Parâmetros ou sequências mudaram. Confira a nova prévia e aplique novamente.');return
  if len(proposal)!=len(docs):return
  for d,(lo,hi) in zip(docs,proposal):
   if mode.get()=='Remover pontas':d.trim(lo,hi);d.record.annotations.pop('seqstudio_trim',None)
   else:
    d.checkpoint(f'Corte marcado: manter nt {lo+1}–{hi}.');d.record.annotations['seqstudio_trim']=[lo,hi];d.record.features=[f for f in d.record.features if not f.qualifiers.get('seqstudio_trim')]
    for a,b in [(0,lo),(hi,len(d.record))]:
     if a<b:d.record.features.append(SeqFeature(SimpleLocation(a,b),type='misc_feature',qualifiers={'label':['Ponta excluída'],'seqstudio_trim':['true']}))
   d.history.append('Parâmetros do trimmer: '+json.dumps(settings[0],ensure_ascii=False))
  app.refresh();win.destroy()
 buttons=ttk.Frame(win,padding=9);buttons.pack(fill='x');ttk.Button(buttons,text='Atualizar prévia',command=preview).pack(side='left');applybtn=ttk.Button(buttons,text='Aplicar',command=apply);applybtn.pack(side='right');ttk.Button(buttons,text='Fechar',command=win.destroy).pack(side='right',padx=6);listing.bind('<<TreeviewSelect>>',draw);preview()
 # Favorite presets alter settings only; recompute the preview before applying.
 from conveniences import favorites
 favorites(win,app,"trim",dict(values,mode=mode,quality=quality,trim5=trim5,trim3=trim3,method=method))
