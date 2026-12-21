# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Native Python library and floating motif search dialogs."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import queue,threading,csv,copy
from datetime import datetime,timezone
from oligos import OligoStore,import_file,export_file,search_motifs,hit_parts
from tooltips import Tooltip

def owner_of(app):return getattr(app,'owner',app)
def store_of(app):
    owner=owner_of(app)
    if not hasattr(owner,'oligo_store'):owner.oligo_store=OligoStore()
    return owner.oligo_store

def OligoWindow(app,on_pick=None,initial=None):
    from oligo_library import OligoEdit,OligoPicker
    if initial is not None:return OligoEdit(app,initial)
    if on_pick:return OligoPicker(app,on_pick)
    return motif_dialog(app)


def oligo_from_selection(app):
    d=app.require()
    if not d:return
    a,b=app.sequence_editor.selection()
    if b<=a:messagebox.showinfo('Oligo da seleção','Selecione de 4 a 120 bases na sequência.',parent=app);return
    OligoWindow(app,initial=dict(name=d.record.id+f'_{a+1}_{b}',sequence=''.join(str(d.record.seq[x:y]) for x,y in (getattr(app.sequence_editor,'selected_parts',[]) or [(a,b)])),note=f'Seleção nt {a+1}–{b}; fita exibida, 5′→3′.'))

class MotifWindow(tk.Toplevel):
    def __init__(self,app,document,primers=()):
        super().__init__(app);self.app=app;self.document=document;self.primers=copy.deepcopy(document.record.annotations.get("manticora_motifs",{}).get("primers",[]));self.primers.extend(p for p in primers if p not in self.primers);self.events=queue.Queue();self.running=False;self.cancelled=threading.Event();self.result=None
        self.title('MantiCora · localizar motivos / iniciadores');self.geometry('680x480');self.minsize(650,420)
        ttk.Label(self,text='Localizar em '+document.record.id,font=('Segoe UI',13,'bold'),padding=10).pack(anchor='w')
        bar=ttk.Frame(self,padding=6);bar.pack(fill='x')
        for label,fn in [('Adicionar novo…',self.new_oligo),('Das pastas…',self.choose),('Remover',self.remove),('Limpar lista',self.clear),('Similaridade…',self.criteria)]:ttk.Button(bar,text=label,command=fn).pack(side='left',padx=3)
        self.list=tk.Listbox(self,height=3);self.list.pack(fill='x',padx=12);self.update_primers()
        self.best=tk.BooleanVar(value=False);self.forward=tk.BooleanVar(value=True);self.reverse=tk.BooleanVar(value=True)
        self.values={k:tk.StringVar(value=v) for k,v in dict(threshold='75',exact3='0',mode='Média',region_mode='Toda a molécula',start='1',end=str(len(document.record)),limit='2000').items()}
        bar=ttk.Frame(self,padding=8);bar.pack(fill='x');self.runbtn=ttk.Button(bar,text='Localizar motivos',command=self.start);self.runbtn.pack(side='left');ttk.Button(bar,text='Cancelar busca',command=self.cancelled.set).pack(side='left',padx=5);ttk.Button(bar,text='Anotar selecionados',command=self.annotate).pack(side='left');ttk.Button(bar,text='Retirar do mapa',command=self.remove_from_map).pack(side='left');ttk.Button(bar,text='Exportar CSV…',command=self.export).pack(side='right')
        self.table=ttk.Treeview(self,columns=('name','start','end','strand','pct','wrap'),show='headings',height=7)
        for key,label,width in [('name','Oligo',190),('start','Início',65),('end','Fim',65),('strand','Fita',60),('pct','Similaridade %',100),('wrap','Origem circular',110)]:self.table.heading(key,text=label);self.table.column(key,width=width)
        self.table.pack(fill='both',expand=True,padx=12);self.table.bind('<<TreeviewSelect>>',self.select_hit)
        self.status=tk.StringVar(value='Correspondência de sequência; não prevê Tm, hibridização ou especificidade de PCR.');ttk.Label(self,textvariable=self.status,wraplength=700,padding=10).pack(fill='x')
        saved=self.document.record.annotations.get('manticora_motifs',{})
        if saved.get('sequence')==str(document.record.seq):
            self.snapshot=saved['sequence'];self.topology=document.record.annotations.get('topology','linear')
            self.result=copy.deepcopy(saved.get('result'))
            if self.result:
                document._motif_hits=self.result['hits'];document._motif_sequence=self.snapshot
                for i,h in enumerate(self.result['hits']):self.table.insert('','end',iid=str(i),values=(h['name'],h['start'],h['end'],'+' if h['strand']==1 else '−',h['similarity'],'Sim' if h['wrap'] else 'Não'))
        self.protocol('WM_DELETE_WINDOW',self.close);self.after(100,self.poll)
    def new_oligo(self):
        from oligo_library import OligoEdit
        OligoEdit(self.app,on_saved=lambda row:self.add([row]))
    def remove(self):
        for i in reversed(self.list.curselection()):del self.primers[i]
        self.update_primers()
    def criteria(self):
        if getattr(self,'criteria_window',None) and self.criteria_window.winfo_exists():self.criteria_window.lift();return
        win=tk.Toplevel(self);self.criteria_window=win;win.title('Similaridade e regiões de busca');win.geometry('650x250');win.resizable(True,False)
        options=ttk.Frame(win,padding=10);options.pack(fill='both',expand=True)
        ttk.Radiobutton(options,text='Melhor similaridade de cada oligo',variable=self.best,value=True).grid(row=0,column=0,columnspan=2,sticky='w')
        ttk.Radiobutton(options,text='Usar limiar mínimo',variable=self.best,value=False).grid(row=0,column=2,columnspan=2,sticky='w')
        for row,(key,label,choices,tip) in enumerate([('threshold','Similaridade mínima (%)',None,'Usada quando “somente os melhores” está desmarcado.'),('exact3','Bases exatas na ponta 3′',None,'0 desativa. Exige bases A/C/G/T idênticas na ponta 3′, inclusive na fita reversa.'),('mode','Ambiguidades IUPAC',['Média','Mínima','Máxima'],'Média: fração das combinações compatíveis. Mínima: todas compatíveis. Máxima: pelo menos uma.'),('region_mode','Filtrar início do sítio',['Toda a molécula','Dentro do intervalo','Fora do intervalo'],'O filtro considera a coordenada inicial do sítio, não exige conter todo o oligo.')],1):
            ttk.Label(options,text=label).grid(row=row,column=0,sticky='w',pady=3)
            entry=ttk.Combobox(options,textvariable=self.values[key],values=choices,state='readonly',width=25) if choices else ttk.Entry(options,textvariable=self.values[key],width=12)
            entry.grid(row=row,column=1,sticky='w',pady=3);Tooltip(entry,tip)
        ttk.Checkbutton(options,text='Fita direta (+)',variable=self.forward).grid(row=1,column=2,sticky='w');ttk.Checkbutton(options,text='Fita complementar (−)',variable=self.reverse).grid(row=2,column=2,sticky='w')
        for row,key,label in [(3,'start','Início'),(4,'end','Fim'),(5,'limit','Máximo de resultados')]:
            ttk.Label(options,text=label).grid(row=row,column=2,sticky='w',padx=8);ttk.Entry(options,textvariable=self.values[key],width=10).grid(row=row,column=3,pady=3)
        ttk.Button(win,text='Concluir',command=win.destroy).pack(anchor='e',padx=12,pady=8)
    def choose(self):OligoWindow(self.app,on_pick=self.add)
    def add(self,rows):
        seen={r['id'] for r in self.primers};self.primers.extend(r for r in rows if r['id'] not in seen);self.update_primers()
    def clear(self):self.primers=[];self.update_primers()
    def update_primers(self):
        self.list.delete(0,'end')
        for r in self.primers:self.list.insert('end',r['name']+' · '+r['sequence'])
        saved=self.document.record.annotations.setdefault('manticora_motifs',{})
        if saved.get('primers')!=self.primers:
            saved['primers']=copy.deepcopy(self.primers);self.document.modified_at=datetime.now(timezone.utc).isoformat()
            self.document.dirty=True;owner_of(self.app).library_dirty=True
    def start(self):
        if self.running:return
        try:
            if not self.primers:raise ValueError('Adicione oligos à busca.')
            v={k:x.get() for k,x in self.values.items()};self.snapshot=str(self.document.record.seq);self.topology=self.document.record.annotations.get('topology','linear')
            options=dict(circular=self.topology=='circular',strands=([1] if self.forward.get() else [])+([-1] if self.reverse.get() else []),mode={'Média':'average','Mínima':'min','Máxima':'max'}[v['mode']],threshold=float(v['threshold']),exact3=int(v['exact3']),best_only=self.best.get(),region_mode={'Toda a molécula':'all','Dentro do intervalo':'inside','Fora do intervalo':'outside'}[v['region_mode']],region=(int(v['start']),int(v['end'])),max_hits=int(v['limit']))
            self.cancelled.clear();self.result=None;self.table.delete(*self.table.get_children());self.running=True;self.runbtn.config(state='disabled');self.status.set('Procurando correspondências…');rows=[dict(r) for r in self.primers]
            def work():
                try:self.events.put(('done',search_motifs(self.snapshot,rows,**options,cancel=self.cancelled.is_set)))
                except Exception as e:self.events.put(('error',str(e)))
            threading.Thread(target=work,daemon=True).start()
        except Exception as e:messagebox.showerror('Motivos',str(e),parent=self)
    def poll(self):
        try:
            kind,value=self.events.get_nowait();self.running=False;self.runbtn.config(state='normal')
            if getattr(self,'_discard_result',False):self._discard_result=False
            elif kind=='error':self.status.set(value)
            elif self.snapshot!=str(self.document.record.seq) or self.topology!=self.document.record.annotations.get('topology','linear'):self.status.set('A sequência/topologia mudou. Execute a busca novamente.')
            else:
                self.document.record.annotations['manticora_motifs']=dict(primers=copy.deepcopy(self.primers),sequence=self.snapshot,result=copy.deepcopy(value))
                self.document.modified_at=datetime.now(timezone.utc).isoformat();self.document.dirty=True;owner_of(self.app).library_dirty=True
                self.result=value;self.document._motif_hits=value['hits'];self.document._motif_sequence=self.snapshot;self.table.delete(*self.table.get_children())
                for i,h in enumerate(value['hits']):self.table.insert('','end',iid=str(i),values=(h['name'],h['start'],h['end'],'+' if h['strand']==1 else '−',h['similarity'],'Sim' if h['wrap'] else 'Não'))
                self.status.set(f'{value["total"]} correspondências; {len(value["hits"])} disponíveis. '+('Limite atingido: refine a busca; CSV também contém somente este conjunto.' if value['truncated'] else 'Clique em um resultado para destacar mapa e bases.'))
                owner_of(self.app).integrated_editor.schedule()
                for win in owner_of(self.app).sequence_windows:
                    if win.document is self.document and hasattr(win,'molecular_map'):win.molecular_map.redraw();win.sequence_editor.schedule()
        except queue.Empty:pass
        if self.winfo_exists():self.after(100,self.poll)
    def select_hit(self,event=None):
        if not self.table.selection() or not self.result:return
        if self.snapshot!=str(self.document.record.seq) or self.topology!=self.document.record.annotations.get('topology','linear'):self.status.set('Resultado desatualizado: refaça a busca.');return
        owner=owner_of(self.app);win=next((w for w in owner.sequence_windows if w.document is self.document),None)
        if win is None:
            from sequence_window import SequenceWindow
            win=SequenceWindow(owner,self.document);owner.sequence_windows.append(win)
        win.deiconify();win.show_map();self.lift();h=self.result['hits'][int(self.table.selection()[0])];win.molecular_map.select_parts(hit_parts(h,len(self.document.record)),h['name'])
    def export(self):
        if not self.result or not self.result['hits']:return
        path=filedialog.asksaveasfilename(parent=self,defaultextension='.csv')
        if path:
            with open(path,'w',newline='',encoding='utf-8-sig') as f:w=csv.DictWriter(f,fieldnames=list(self.result['hits'][0]));w.writeheader();w.writerows(self.result['hits'])
    def annotate(self):
        if not self.result or not self.table.selection():return
        if self.snapshot!=str(self.document.record.seq) or self.topology!=self.document.record.annotations.get('topology','linear'):self.status.set('Resultado desatualizado: refaça a busca.');return
        from Bio.SeqFeature import SeqFeature,SimpleLocation,CompoundLocation
        self.document.checkpoint('Motivos selecionados anotados; correspondência de sequência sem validação de ligação.')
        for item in self.table.selection():
            h=self.result['hits'][int(item)];parts=hit_parts(h,len(self.document.record))
            if h['strand']==-1:parts=parts[::-1]
            locations=[SimpleLocation(a,b,strand=h['strand']) for a,b in parts];location=locations[0] if len(locations)==1 else CompoundLocation(locations)
            if any(f.type=='primer_bind' and f.location==location and f.qualifiers.get('sequence')==[h['primer']] for f in self.document.record.features):continue
            self.document.record.features.append(SeqFeature(location,type='primer_bind',qualifiers={'label':[h['name']],'sequence':[h['primer']],'manticora_motif':['1'],'note':[f'Motivo sem gaps; similaridade {h["similarity"]}%; não comprova hibridização.']}))
        self.app.refresh();self.status.set('Motivos anotados. Salve o projeto para preservar as anotações.')
    def remove_from_map(self):
        if self.running:
            self.cancelled.set();self._discard_result=True
        saved=self.document.record.annotations.get('manticora_motifs',{})
        removed=list(getattr(self.document,'_motif_hits',[]))+list((self.result or {}).get('hits',[]))+list((saved.get('result') or {}).get('hits',[]))
        self.document.checkpoint('Todos os iniciadores adicionados foram retirados do mapa')
        def matches(feature):
            if feature.type!='primer_bind':return False
            if feature.qualifiers.get('manticora_motif')==['1'] or any(str(note).startswith('Motivo sem gaps; similaridade ') for note in feature.qualifiers.get('note',[])):return True
            return feature.location is not None and any(sorted((int(p.start),int(p.end)) for p in feature.location.parts)==sorted(hit_parts(h,len(self.document.record))) and feature.location.strand==h['strand'] and feature.qualifiers.get('sequence')==[h['primer']] for h in removed)
        self.document.record.features=[f for f in self.document.record.features if not matches(f)]
        self.result=dict(self.result or {},hits=[],total=0,truncated=False)
        self.snapshot=str(self.document.record.seq)
        self.document._motif_hits=[];self.document._motif_sequence=self.snapshot
        self.document.record.annotations['manticora_motifs']=dict(primers=copy.deepcopy(self.primers),sequence=self.snapshot,result=copy.deepcopy(self.result))
        self.table.delete(*self.table.get_children())
        owner_of(self.app).library_dirty=True;self.app.refresh()
        owner=owner_of(self.app);owner.integrated_editor.schedule()
        for win in owner.sequence_windows:
            if win.document is self.document:win.molecular_map.redraw();win.sequence_editor.schedule()
        self.status.set('Todos os iniciadores adicionados foram retirados do mapa. A lista de oligos foi mantida para nova busca.')
        self.lift()
    def close(self):
        if self.running:self.cancelled.set();self.status.set('Cancelando busca; aguarde para fechar.');return
        self.destroy()

def motif_dialog(app,primers=()):
    d=app.require()
    if d:
        existing=getattr(app,'motif_window',None)
        if existing and existing.winfo_exists() and existing.document is d:existing.add(primers);existing.lift();return existing
        app.motif_window=MotifWindow(app,d,primers);return app.motif_window
