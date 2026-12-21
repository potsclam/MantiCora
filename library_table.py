# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Document metadata with a fixed name column and synchronized scrolling."""
from tkinter import ttk
from datetime import datetime
from tooltips import Tooltip

COLUMNS=[('name','Nome',260),('reads','Nº sequências',110),('hq','%HQ (Q≥20)',105),('length','Tamanho da sequência',170),('posttrim','Tamanho pós-corte',155),('topology','Topologia',115),('molecule','Tipo de molécula',140),('gc','%GC',80),('quality','Qualidade',110),('features','Anotações',105),('state','Estado',100),('modified','Última modificação',165)]

def document_values(doc):
    r=doc.record;s=str(r.seq).upper();n=len(s);q=r.letter_annotations.get('phred_quality')
    hq=f'{100*sum(v>=20 for v in q)/len(q):.1f}%' if q else '—'
    bounds=r.annotations.get('seqstudio_trim');retained=max(0,min(n,bounds[1])-max(0,bounds[0])) if bounds else n
    canonical=sum(s.count(c) for c in 'ACGT');gc=100*(s.count('G')+s.count('C'))/canonical if canonical else 0
    return (r.id,len(doc.analysis['sources']) if doc.analysis else '—',hq,f'{n:,}',f'{retained:,}',r.annotations.get('topology','linear'),('Montagem' if doc.analysis['kind']=='assembly' else 'Filogenia' if doc.analysis['kind']=='phylogeny' else 'Alinhamento') if doc.analysis else r.annotations.get('molecule_type','DNA'),f'{gc:.1f}','Phred' if q else '—',len(r.features),'Editado' if doc.dirty else 'Importado',datetime.fromisoformat(doc.modified_at).astimezone().strftime('%Y-%m-%d %H:%M:%S'))

class DocumentTable(ttk.Treeview):
    def __init__(self,parent):
        self.sort_column=None;self.sort_desc=False
        self.container=ttk.Frame(parent);self.container.pack(fill='both',expand=True)
        self.container.rowconfigure(0,weight=1);self.container.columnconfigure(1,weight=1)
        names=[c[0] for c in COLUMNS]
        super().__init__(self.container,columns=names,displaycolumns=('name',),show='tree headings',selectmode='extended',height=5)
        self.column('#0',width=42,minwidth=42,stretch=False);self.heading('#0',text='')
        self.grid(row=0,column=0,sticky='nsew')
        self.details=ttk.Treeview(self.container,columns=names[1:],show='headings',selectmode='extended',height=5)
        self.details.grid(row=0,column=1,sticky='nsew')
        self.container.columnconfigure(0,minsize=200)
        for name,label,width in COLUMNS:
            tree=self if name=='name' else self.details
            tree.heading(name,text=label,command=lambda n=name:self.sort_by(n));tree.column(name,width=width,minwidth=65,stretch=False,anchor='w' if name in ('name','molecule','topology') else 'center')
        horizontal=ttk.Scrollbar(self.container,orient='horizontal',command=self.details.xview)
        horizontal.grid(row=1,column=1,sticky='ew');self.details.configure(xscrollcommand=horizontal.set)
        self.vertical=ttk.Scrollbar(self.container,orient='vertical',command=self.scroll_rows);self.vertical.grid(row=0,column=2,sticky='ns')
        self.configure(yscrollcommand=lambda a,b:self.sync_scroll(self,self.details,a,b))
        self.details.configure(yscrollcommand=lambda a,b:self.sync_scroll(self.details,self,a,b))
        super().bind('<<TreeviewSelect>>',lambda e:self.sync_selection(self,self.details))
        self.details.bind('<<TreeviewSelect>>',lambda e:self.sync_selection(self.details,self))
        for tree in (self,self.details):tree.bind('<MouseWheel>',self.wheel)
        from row_hover import add_row_hover
        self.hover_handlers=add_row_hover(self,self.details)
        Tooltip(horizontal,'Deslize para ver as informações. A coluna Nome permanece fixa à esquerda.')
        Tooltip(self.details,'HQ: porcentagem das bases atuais com Phred ≥20; — indica ausência de Phred. Pós-corte: comprimento retido pela marca de corte, ou o comprimento atual se não houver marca. Topologia sem anotação é tratada como linear.')
    def sort_by(self,column,toggle=True):
        if toggle:self.sort_desc=not self.sort_desc if self.sort_column==column else False
        self.sort_column=column
        pos=[x[0] for x in COLUMNS].index(column)
        def key(i):
            value=str(self.item(i,'values')[pos])
            if column in ('name','modified','topology','molecule','state'):return value.casefold()
            try:return float(value.replace(',','').replace('%',''))
            except ValueError:return -1
        for n,i in enumerate(sorted(self.get_children(),key=key,reverse=self.sort_desc)):self.move(i,'',n)
        for name,label,width in COLUMNS:
            tree=self if name=='name' else self.details;tree.heading(name,text=label+(' ▼' if self.sort_desc else ' ▲') if name==column else label)
    def sync_selection(self,source,target):
        selected=source.selection()
        if target.selection()!=selected:target.selection_set(selected)
        if source.focus() and target.focus()!=source.focus():target.focus(source.focus())
    def bind(self,sequence=None,func=None,add=None):
        # Keep internal selection synchronization when the application binds its handler.
        if sequence in ('<Button-3>','<F2>','<Double-1>'):self.details.bind(sequence,func,add)
        return super().bind(sequence,func,'+' if sequence=='<<TreeviewSelect>>' else add)
    def sync_scroll(self,source,target,a,b):
        self.vertical.set(a,b)
        if abs(target.yview()[0]-float(a))>1e-6:target.yview_moveto(a)
    def scroll_rows(self,*args):
        self.yview(*args);self.details.yview(*args)
    def wheel(self,event):
        self.scroll_rows('scroll',-int(event.delta/120) or (-1 if event.delta>0 else 1),'units');return 'break'
    def insert(self,parent,index,iid=None,**kw):
        result=super().insert(parent,index,iid=iid,**kw)
        detail=dict(kw);detail['values']=tuple(kw.get('values',()))[1:]
        self.details.insert(parent,index,iid=result,**detail);return result
    def delete(self,*items):
        self.details.delete(*items);return super().delete(*items)
    def move(self,item,parent,index):
        self.details.move(item,parent,index);return super().move(item,parent,index)
