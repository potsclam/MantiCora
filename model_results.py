# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""ModelFinder ranking from the original, portable IQ-TREE report."""
import re,csv,math
import tkinter as tk
from tkinter import ttk,filedialog,messagebox

FIELDS=('Model','LogL','AIC','w-AIC','AICc','w-AICc','BIC','w-BIC')

def parse(text):
    best=re.search(r'Best-fit model according to\s+(AICc|AIC|BIC):\s*(\S+)',text)
    rows=[];inside=False
    for line in text.splitlines():
        tokens=line.split()
        if tuple(tokens)==FIELDS:inside=True;continue
        if not inside:continue
        if not tokens:
            if rows:break
            continue
        tokens=[t for t in tokens if t not in ('+','-')]
        if len(tokens)!=8:
            if rows:break
            continue
        try:values=[float(v) for v in tokens[1:]]
        except ValueError:
            if rows:break
            continue
        rows.append(dict(zip(FIELDS,[tokens[0],*values])))
    return {'criterion':best.group(1) if best else 'BIC','best':best.group(2) if best else '', 'rows':rows}

def ranking(rows,criterion):
    ordered=sorted(rows,key=lambda r:r[criterion] if math.isfinite(r[criterion]) else float('inf'))
    best=ordered[0][criterion] if ordered else 0
    return [dict(r,Delta=r[criterion]-best) for r in ordered]

def show(app,doc):
    from phylo_results import data,open_files
    meta=doc.analysis;name=next((n for n in meta['files'] if n.endswith('.iqtree')),None)
    if not name:return open_files(app,doc)
    result=parse(data(meta,name).decode('utf-8',errors='replace'))
    if not result['rows']:
        messagebox.showinfo('ModelFinder','Não foi encontrada uma tabela de modelos neste relatório. Os arquivos originais continuam disponíveis.',parent=app)
        return open_files(app,doc)
    win=tk.Toplevel(app);win.title('ModelFinder · comparação de modelos');win.geometry('1050x590');win.minsize(760,400)
    ttk.Label(win,text=f"Melhor modelo no relatório: {result['best'] or 'não informado'} · Critério: {result['criterion']}\nMenores valores de AIC, AICc ou BIC são preferíveis. Δ é a diferença para o menor valor do critério selecionado.",padding=10).pack(fill='x')
    bar=ttk.Frame(win,padding=(10,0));bar.pack(fill='x');criterion=tk.StringVar(value=result['criterion']);ttk.Label(bar,text='Ordenar por:').pack(side='left')
    box=ttk.Combobox(bar,textvariable=criterion,values=['BIC','AIC','AICc'],state='readonly',width=9);box.pack(side='left',padx=6)
    holder=ttk.Frame(win,padding=8);holder.pack(fill='both',expand=True)
    columns=('Rank',*FIELDS,'Delta');tree=ttk.Treeview(holder,columns=columns,show='headings')
    sy=ttk.Scrollbar(holder,command=tree.yview);sy.pack(side='right',fill='y');sx=ttk.Scrollbar(holder,orient='horizontal',command=tree.xview);sx.pack(side='bottom',fill='x');tree.configure(yscrollcommand=sy.set,xscrollcommand=sx.set);tree.pack(fill='both',expand=True)
    for key in columns:tree.heading(key,text={'Rank':'Posição','Model':'Modelo','Delta':'Δ critério'}.get(key,key));tree.column(key,width=145 if key=='Model' else 85,minwidth=65,anchor='w' if key=='Model' else 'e')
    def refresh(*_):
        tree.delete(*tree.get_children());win.model_rows=ranking(result['rows'],criterion.get())
        for i,r in enumerate(win.model_rows):tree.insert('','end',values=(i+1,r['Model'],*[f'{r[k]:.6g}' for k in FIELDS[1:]],f"{r['Delta']:.6g}"))
        if tree.get_children():tree.selection_set(tree.get_children()[0])
    def export():
        path=filedialog.asksaveasfilename(parent=win,defaultextension='.csv',initialfile='ModelFinder_modelos.csv',filetypes=[('CSV','*.csv')])
        if path:
            with open(path,'w',newline='',encoding='utf-8-sig') as stream:
                writer=csv.writer(stream);writer.writerow([*columns,'Criterion'])
                for i,r in enumerate(win.model_rows):writer.writerow([i+1,*[r[k] for k in FIELDS],r['Delta'],criterion.get()])
    box.bind('<<ComboboxSelected>>',refresh);refresh();win.model_tree=tree;win.model_criterion=criterion
    actions=ttk.Frame(win,padding=8);actions.pack(fill='x');ttk.Button(actions,text='Exportar tabela CSV…',command=export).pack(side='left');ttk.Button(actions,text='Arquivos / relatório original…',command=lambda:open_files(app,doc)).pack(side='left',padx=5)
    ttk.Button(actions,text='Ficha da análise…',command=lambda:__import__('analysis_card').show(app,meta['result'].get('provenance'))).pack(side='right')
    return win
