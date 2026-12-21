# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
from appearance import Canvas
"""Original icon rail with visualization and in-place ORF controls."""
import tkinter as tk
from tkinter import ttk
from Bio.Data import CodonTable
from Bio.SeqFeature import SeqFeature,SimpleLocation
from biology import find_orfs
from tooltips import Tooltip

TABLES={f'{i} · {t.names[0]}':i for i,t in sorted(CodonTable.unambiguous_dna_by_id.items()) if not set(t.stop_codons)&set(t.forward_table)}

class EditorSidebar(ttk.Frame):
    def __init__(self,editor,parent):
        super().__init__(parent);self.editor=editor;self.results=[];self.signature=None
        rail=ttk.Frame(self,padding=2);rail.pack(side='right',fill='y')
        area=ttk.Frame(self,width=285);self.area=area;self.active_page=None;area.pack(side='left',fill='both',expand=True);area.pack_propagate(False)
        canvas=Canvas(area,width=280,highlightthickness=0,bg='#edf1f5');canvas.pack(side='left',fill='both',expand=True)
        scroll=ttk.Scrollbar(area,command=canvas.yview);scroll.pack(side='right',fill='y');canvas.configure(yscrollcommand=scroll.set)
        self.content=ttk.Frame(canvas,padding=9);item=canvas.create_window(0,0,window=self.content,anchor='nw')
        self.content.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>',lambda e:canvas.itemconfigure(item,width=e.width))
        self.pages={};self.icons=[]
        for name,label in [('general','Visualização'),('orf','Encontrar ORFs')]:
            icon=tk.PhotoImage(width=24,height=24);self.icons.append(icon)
            if name=='general':
                for rect in [(3,4,21,6),(3,6,5,17),(19,6,21,17),(3,17,21,19),(10,19,14,21),(7,21,17,23)]:icon.put('#38637a',to=rect)
            else:
                for rect in [(2,10,18,14),(14,5,17,19),(17,7,20,17),(20,9,23,15),(3,3,5,7),(3,17,5,21)]:icon.put('#56896b',to=rect)
            button=ttk.Button(rail,image=icon,command=lambda n=name:self.show(n),width=3);button.pack(pady=4);Tooltip(button,label)
            self.pages[name]=ttk.Frame(self.content)
        self.general(self.pages['general']);self.orfs(self.pages['orf']);self.show('general')
        from compact_ui import bind_wheel
        bind_wheel(self.content,canvas);bind_wheel(canvas,canvas)
    def show(self,name):
        if self.active_page==name and self.area.winfo_manager():
            self.area.pack_forget();self.active_page=None;return
        self.area.pack(side='left',fill='both',expand=True)
        for page in self.pages.values():page.pack_forget()
        self.pages[name].pack(fill='x');self.active_page=name
    def apply_theme(self):
        from appearance import manager,palette
        dark=manager(self) and manager(self).dark
        for i,icon in enumerate(self.icons):
            icon.blank()
            rects=[(3,4,21,6),(3,6,5,17),(19,6,21,17),(3,17,21,19),(10,19,14,21),(7,21,17,23)] if i==0 else [(2,10,18,14),(14,5,17,19),(17,7,20,17),(20,9,23,15),(3,3,5,7),(3,17,5,21)]
            if dark:
                for rect in rects:icon.put('#17191f',to=tuple(v+1 for v in rect))
            for rect in rects:icon.put(palette(self)['accent'] if dark else '#38637a' if i==0 else '#56896b',to=rect)
    def check(self,parent,label,var,tip):
        w=ttk.Checkbutton(parent,text=label,variable=var,command=self.editor.redraw);w.pack(anchor='w',pady=4);Tooltip(w,tip)
    def general(self,p):
        e=self.editor;ttk.Label(p,text='Visualização',font=('Segoe UI',10,'bold')).pack(anchor='w',pady=(0,10))
        ttk.Label(p,text='Cores das bases').pack(anchor='w');box=ttk.Combobox(p,textvariable=e.color_mode,values=['Nucleotídeo','Qualidade Phred'],state='readonly',width=24);box.pack(fill='x');box.bind('<<ComboboxSelected>>',lambda _:e.redraw())
        for label,var,tip in [('Cromatograma',e.show_trace,'Mostra os picos do AB1 acima das bases. Arquivos sem sinal não geram picos artificiais.'),('Qualidade Phred',e.show_quality,'Mostra as qualidades importadas; não estima qualidade para FASTA.'),('Anotações e ORFs',e.show_features,'Exibe anotações salvas e ORFs previstas. Clique na caixa de uma ORF para selecionar seu intervalo.'),('Complementar',e.show_complement,'Mostra a fita complementar 3′→5′ alinhada às bases. Não modifica a sequência nem aplica reverso complementar.'),('Tradução',e.show_translation,'Mostra aminoácidos coloridos no quadro escolhido. Não modifica as bases.'),('Quebrar em linhas',e.wrap,'Desmarque para uma linha contínua com rolagem horizontal.'),('Mostrar nome',e.show_name,'Mostra o nome do documento junto a cada linha.')]:self.check(p,label,var,tip)
        ttk.Separator(p).pack(fill='x',pady=9)
        ttk.Label(p,text='Quadro de tradução').pack(anchor='w');box=ttk.Combobox(p,textvariable=e.frame,values=[1,2,3,-1,-2,-3],state='readonly',width=8);box.pack(anchor='w');box.bind('<<ComboboxSelected>>',lambda _:e.redraw())
        Tooltip(box,'+1/+2/+3: fita exibida. −1/−2/−3: reverso complementar, contado a partir da extremidade direita.')
        ttk.Label(p,text='Código genético da tradução').pack(anchor='w',pady=(9,2));self.translation_code=tk.StringVar(value=next(iter(TABLES)))
        box=ttk.Combobox(p,textvariable=self.translation_code,values=list(TABLES),state='readonly',width=24);box.pack(fill='x');box.bind('<<ComboboxSelected>>',lambda _:(e.genetic_code.set(TABLES[self.translation_code.get()]),e.redraw()))
        ttk.Label(p,text='Digite para inserir/substituir.\nBackspace/Delete: apagar seleção.\nAtive Permitir edição antes de alterar.',wraplength=240).pack(anchor='w',pady=12)
    def orfs(self,p):
        ttk.Label(p,text='Encontrar ORFs',font=('Segoe UI',10,'bold')).pack(anchor='w',pady=(0,9))
        self.minimum=tk.StringVar(value='90');self.code=tk.StringVar(value=next(iter(TABLES)));self.starts=tk.StringVar();self.stops=tk.StringVar();self.internal=tk.BooleanVar(value=False);self.partial=tk.BooleanVar(value=False);self.selected=tk.BooleanVar(value=False)
        ttk.Label(p,text='Tamanho mínimo (nt)').pack(anchor='w');w=ttk.Entry(p,textvariable=self.minimum);w.pack(fill='x');Tooltip(w,'Comprimento mínimo, incluindo o códon de parada quando presente.')
        ttk.Label(p,text='Código genético').pack(anchor='w',pady=(8,0));box=ttk.Combobox(p,textvariable=self.code,values=list(TABLES),state='readonly',width=24);box.pack(fill='x');box.bind('<<ComboboxSelected>>',lambda _:self.reset_codons())
        for label,var in [('Códons de início',self.starts),('Códons de parada',self.stops)]:
            ttk.Label(p,text=label).pack(anchor='w',pady=(8,0));w=ttk.Entry(p,textvariable=var);w.pack(fill='x');Tooltip(w,'Separe códons por vírgulas. Ao trocar o código genético, os campos recebem os códons dessa tabela; você pode personalizá-los.')
        for label,var,tip in [('Incluir ORFs internas',self.internal,'Inclui inícios adicionais na mesma fase até a mesma parada. Desmarcado usa apenas o primeiro início de cada segmento.'),('Permitir ORFs parciais nas pontas',self.partial,'Inclui trechos sem início ou parada na extremidade disponível, identificados como parciais. Não inventa bases fora da sequência.'),('Somente seleção',self.selected,'Busca apenas no intervalo atualmente selecionado; as coordenadas exibidas permanecem as do documento.')]:
            w=ttk.Checkbutton(p,text=label,variable=var);w.pack(anchor='w',pady=5);Tooltip(w,tip)
        row=ttk.Frame(p);row.pack(fill='x',pady=8);ttk.Button(row,text='Aplicar',command=self.search).pack(side='left');ttk.Button(row,text='Restaurar',command=self.defaults).pack(side='left',padx=5)
        self.message=tk.StringVar(value='Busca nas seis fases. ORFs previstas exigem revisão.');ttk.Label(p,textvariable=self.message,wraplength=235).pack(fill='x',pady=5)
        self.list=tk.Listbox(p,height=5,exportselection=False,selectmode='extended');self.list.pack(fill='x');self.list.bind('<<ListboxSelect>>',self.select_result)
        ttk.Button(p,text='Anotar selecionadas',command=self.annotate).pack(fill='x',pady=4)
        ttk.Button(p,text='Limpar prévia',command=self.clear).pack(fill='x');self.reset_codons()
    def reset_codons(self):
        table=CodonTable.unambiguous_dna_by_id[TABLES[self.code.get()]];self.starts.set(', '.join(table.start_codons));self.stops.set(', '.join(table.stop_codons))
    def defaults(self):
        self.minimum.set('90');self.code.set(next(iter(TABLES)));self.internal.set(False);self.partial.set(False);self.selected.set(False);self.reset_codons()
    def search(self):
        e=self.editor;d=e.document
        if not d:return
        try:
            lo,hi=e.selection() if self.selected.get() else (0,len(d.record))
            if lo==hi:raise ValueError('Selecione bases antes de buscar no intervalo.')
            found=find_orfs(str(d.record.seq[lo:hi]),self.starts.get(),self.stops.get(),int(self.minimum.get()),self.internal.get(),self.partial.get())
            features=[]
            for i,r in enumerate(found):
                a,b=lo+r['start'],lo+r['end'];partial=r['partial_start'] or r['partial_stop']
                label=f'ORF {i+1} ({a+1}–{b})'+(' parcial' if partial else '')
                features.append(SeqFeature(SimpleLocation(a,b,strand=r['strand']),type='ORF',qualifiers={'label':[label],'note':[f'Predição: código {TABLES[self.code.get()]}; início {self.starts.get()}; parada {self.stops.get()}; parcial={partial}. Validar biologicamente.'],'transl_table':[str(TABLES[self.code.get()])]}))
            self.results=features;self.signature=(d,str(d.record.seq));d._orf_preview=features;d._orf_sequence=str(d.record.seq);self.list.delete(0,'end')
            for f in features:self.list.insert('end',('→ ' if f.location.strand==1 else '← ')+f.qualifiers['label'][0])
            e.show_features.set(True);e.app.refresh();e.redraw();self.message.set(f'{len(features)} ORF(s). Clique na caixa ou na lista para selecionar bases.')
            if features:self.list.selection_set(0);self.select_result()
        except Exception as error:self.message.set(str(error))
    def valid(self):
        return self.signature is not None and self.signature[0] is self.editor.document and self.signature[1]==str(self.editor.document.record.seq)
    def select_result(self,event=None):
        if not self.valid():return
        ids=self.list.curselection()
        if ids:
            f=self.results[ids[0]];self.editor.select(int(f.location.start),int(f.location.end))
    def annotate(self):
        if not self.valid():self.message.set('A sequência mudou. Aplique a busca novamente.');return
        ids=self.list.curselection()
        if not ids:self.message.set('Selecione as ORFs na lista para anotar.');return
        import copy
        d=self.editor.document;d.checkpoint(f'Anotadas {len(ids)} ORFs pelo painel lateral.')
        d.record.features.extend(copy.deepcopy(self.results[i]) for i in ids);d._orf_preview=[];self.editor.app.refresh();self.message.set('ORFs anotadas. Salve o projeto para preservá-las.')
    def clear(self):
        d=self.editor.document
        if d:d._orf_preview=[]
        self.results=[];self.signature=None;self.list.delete(0,'end');self.editor.app.refresh();self.message.set('Prévia removida; anotações salvas foram mantidas.')
