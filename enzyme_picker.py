# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Shared catalog selector. Filtering never clears choices outside the filter."""
import tkinter as tk
from tkinter import ttk
from Bio.Restriction import AllEnzymes

class EnzymePicker(tk.Toplevel):
    def __init__(self,parent,selected,on_apply):
        super().__init__(parent);self.title('Selecionar enzimas de restrição');self.geometry('590x530');self.minsize(460,360)
        self.catalog={str(e):str(e.site) for e in AllEnzymes};self.chosen=set(selected)&self.catalog.keys();self.on_apply=on_apply
        self.search=tk.StringVar();row=ttk.Frame(self,padding=10);row.pack(fill='x');ttk.Label(row,text='Buscar enzima:').pack(side='left');entry=ttk.Entry(row,textvariable=self.search);entry.pack(side='left',fill='x',expand=True,padx=8)
        ttk.Label(self,text='Clique na caixa para marcar. A busca mantém as escolhas anteriores.',padding=(10,0)).pack(anchor='w')
        holder=ttk.Frame(self,padding=10);holder.pack(fill='both',expand=True)
        self.tree=ttk.Treeview(holder,columns=('c1','c2','c3'),show='headings',selectmode='browse')
        for col in ('c1','c2','c3'):self.tree.heading(col,text='Enzimas');self.tree.column(col,width=165,minwidth=110)
        self.cells={};self.active_column=0
        scroll=ttk.Scrollbar(holder,command=self.tree.yview);scroll.pack(side='right',fill='y');self.tree.configure(yscrollcommand=scroll.set);self.tree.pack(fill='both',expand=True)
        self.tree.bind('<Button-1>',self.click);self.tree.bind('<space>',self.space)
        self.summary=tk.StringVar();ttk.Label(self,textvariable=self.summary,padding=10,wraplength=540).pack(fill='x')
        buttons=ttk.Frame(self,padding=10);buttons.pack(fill='x');ttk.Button(buttons,text='Limpar seleção',command=self.clear).pack(side='left');ttk.Button(buttons,text='Cancelar',command=self.destroy).pack(side='right');ttk.Button(buttons,text='Aplicar seleção',command=self.apply).pack(side='right',padx=6)
        self.search.trace_add('write',lambda *_:self.populate());self.populate();entry.focus_set();self.transient(parent.winfo_toplevel())
    def populate(self):
        view=self.tree.yview();self.tree.delete(*self.tree.get_children());q=self.search.get().casefold().strip()
        names=[name for name in sorted(self.catalog,key=str.casefold) if q in name.casefold()];self.cells={}
        for start in range(0,len(names),3):
            chunk=names[start:start+3];node=str(start//3);self.cells[node]=chunk
            self.tree.insert('','end',iid=node,values=[('☑ ' if name in self.chosen else '☐ ')+name for name in chunk]+['']*(3-len(chunk)))
        if view:self.tree.yview_moveto(view[0])
        chosen=sorted(self.chosen);self.summary.set(f'{len(chosen)} selecionada(s): '+', '.join(chosen[:12])+('…' if len(chosen)>12 else ''))
    def toggle(self,name):
        if name in self.chosen:self.chosen.remove(name)
        else:self.chosen.add(name)
        focus=self.tree.focus();self.populate()
        if focus and self.tree.exists(focus):self.tree.focus(focus);self.tree.selection_set(focus)
    def click(self,event):
        row=self.tree.identify_row(event.y);column=self.tree.identify_column(event.x)
        if row and column in ('#1','#2','#3'):
            self.active_column=int(column[1:])-1;names=self.cells.get(row,[])
            if self.active_column<len(names):self.tree.focus(row);self.toggle(names[self.active_column])
            return 'break'
    def space(self,event):
        names=self.cells.get(self.tree.focus(),[])
        if self.active_column<len(names):self.toggle(names[self.active_column])
        return 'break'
    def clear(self):self.chosen.clear();self.populate()
    def apply(self):self.on_apply(sorted(self.chosen));self.destroy()

class EnzymeSelection(ttk.Frame):
    def __init__(self,parent,variable,command=None):
        super().__init__(parent);self.variable=variable;self.command=command
        ttk.Button(self,text='Selecionar enzimas…',command=self.choose).pack(side='left')
        self.summary=ttk.Label(self,textvariable=variable,wraplength=580);self.summary.pack(side='left',padx=10)
    def choose(self):EnzymePicker(self,[x.strip() for x in self.variable.get().split(',')],self.apply)
    def apply(self,names):
        self.variable.set(', '.join(names))
        if self.command:self.command()
