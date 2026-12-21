# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
from appearance import Canvas
"""Editable linked contig/alignment viewer with source coordinates and evidence."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from pathlib import Path
import json,copy,uuid,math
from Bio.Seq import Seq
from Bio.SeqRecord import SeqRecord
from Bio import SeqIO
from core import Document,read_documents
from linked_analysis import analysis_state,linked_sources,save_linked,terminal_trim_bounds
from tooltips import Tooltip

COLORS={'A':'#23985c','C':'#397ed0','G':'#525b68','T':'#dc5967'}

def prepare_result_documents(result,sources,checkpoint=lambda:None):
    """Build and save immutable job snapshots in the analysis worker, never Tk."""
    meta=result['linked'];assembly=meta['kind']=='assembly' and not result.get('individual_contig')
    groups=meta['groups'] if assembly else [None];documents=[]
    total=meta.get('input_count',len(meta['sources']))
    for i,group in enumerate(groups):
        checkpoint()
        uid=uuid.uuid5(uuid.NAMESPACE_URL,result['linked_uid']+f'/contig/{i}').hex if assembly else result['linked_uid']
        name=f'{total} sequências — Contig {i+1} ({len(group["rows"])} leituras)' if assembly else result['linked_name']
        if assembly and (group.get('reference_uid') or group.get('unplaced_reference')):name=group['name']+f' ({sum(not r.get("is_reference") for r in group["rows"])} leituras)'
        subset=dict(meta)
        if assembly:
            subset['groups']=[group];subset['sources']=list(dict.fromkeys(r['source_uid'] for r in group['rows']))
        doc=Document(SeqRecord(Seq('N'),id=name,description='Documento vinculado'))
        doc.uid=uid;doc.analysis=copy.deepcopy(subset);doc.folder='Análises'
        path=Path(result['folder'])/((uid if group and (group.get('reference_uid') or group.get('unplaced_reference')) else name)+'.seqstudio.json')
        save_linked(doc,sources,path);doc.source=str(path);documents.append(doc)
    return documents

def attach_result(app,result):
    if '_prepared_documents' in result:
        existing={d.uid for d in app.docs}
        app.docs.extend(d for d in result.get('_source_documents',[]) if d.uid not in existing)
        existing={d.uid for d in app.docs};added=[d for d in result['_prepared_documents'] if d.uid not in existing]
        app.docs.extend(added);app.folders.add('Análises');app.active_folder=None
        app.build_folders();app.refresh();app.library_dirty=True
        if result['linked']['kind']!='assembly' and added and not result.get('defer_open'):return app.open_linked_window(added[0])
        return None
    if result['linked']['kind']=='assembly' and not result.get('individual_contig'):
        windows=[];total=result['linked'].get('input_count',len(result['linked']['sources']))
        for i,group in enumerate(result['linked']['groups']):
            item=copy.deepcopy(result);item['individual_contig']=True
            item['linked_uid']=uuid.uuid5(uuid.NAMESPACE_URL,result['linked_uid']+f'/contig/{i}').hex
            item['linked_name']=f'{total} sequências — Contig {i+1} ({len(group["rows"])} leituras)'
            item['linked']['groups']=[group];item['linked']['sources']=list(dict.fromkeys(r['source_uid'] for r in group['rows']))
            item['defer_open']=True
            windows.append(attach_result(app,item))
        if windows and windows[0]:windows[0].lift()
        return windows[0] if windows else None
    uid=result['linked_uid'];doc=next((d for d in app.docs if d.uid==uid),None)
    if doc is None:
        existing={d.uid for d in app.docs};snapshot=Path(result['folder'])/'source_snapshots.seqstudio.json'
        if snapshot.exists():app.docs.extend(d for d in read_documents(snapshot) if d.uid not in existing)
        doc=Document(SeqRecord(Seq('N'),id=result['linked_name'],description='Documento vinculado'));doc.uid=uid;doc.analysis=copy.deepcopy(result['linked']);doc.folder='Análises';app.docs.append(doc)
    app.folders.add('Análises');app.active_folder=None;app.build_folders();app.refresh(app.docs.index(doc))
    path=Path(result['folder'])/(doc.record.id+'.seqstudio.json');save_linked(doc,app.docs,path);doc.source=str(path);app.library_dirty=True
    return None if result.get('defer_open') else app.open_linked_window(doc)

class LinkedView(tk.Toplevel):
    def __init__(self,app,document):
        super().__init__(app);self.app=app;self.document=document;self.cell=17;self.left=220;self.rowheight=86;self.active_row=None;self.consensus_selected=False;self.anchor=0;self.cursor=0;self.states=[];self.pending=None
        self.selected_reads=set();self.read_anchor=None;self.selecting_reads=False
        self.title('MantiCora · '+document.record.id);self.geometry('1250x800');self.minsize(900,550)
        bar=ttk.Frame(self,padding=7);bar.pack(fill='x')
        self.group=tk.IntVar(value=0);self.group_name=tk.StringVar(value=document.analysis['groups'][0]['name'])
        choices=[g['name'] for g in document.analysis['groups']];self.combo=ttk.Combobox(bar,textvariable=self.group_name,values=choices,state='readonly',width=25);
        if len(choices)>1:self.combo.pack(side='left')
        self.combo.bind('<<ComboboxSelected>>',self.change_group)
        for name,fn in [('Ficha…',lambda:__import__('analysis_card').show(app,document.analysis.get('provenance'))),('Salvar montagem…',self.save),('Exportar alinhamento…',self.export_alignment),('Exportar consenso…',self.export_consensus),('Diferenças…',self.differences)]:ttk.Button(bar,text=name,command=fn).pack(side='left',padx=3)
        row=ttk.Frame(self,padding=7);row.pack(fill='x');self.editable=tk.BooleanVar(value=False);self.traces=tk.BooleanVar(value=False)
        ttk.Checkbutton(row,text='Permitir edição',variable=self.editable).pack(side='left')
        ttk.Checkbutton(row,text='Cromatogramas',variable=self.traces,command=self.draw).pack(side='left',padx=8)
        self.annotations=tk.BooleanVar(value=document.analysis['kind']=='assembly')
        ttk.Checkbutton(row,text='Anotações',variable=self.annotations,command=self.draw).pack(side='left',padx=4)
        for name,fn in [('Abrir leitura',self.open_read),('Desfazer na leitura',self.undo),('Refazer na leitura',self.redo)]:ttk.Button(row,text=name,command=fn).pack(side='left',padx=3)
        if document.analysis['kind']=='alignment':
            editbar=ttk.Frame(self,padding=(7,2));editbar.pack(fill='x')
            ttk.Button(editbar,text='Desfazer alinhamento',command=self.undo_columns).pack(side='left',padx=2)
            ttk.Button(editbar,text='Refazer alinhamento',command=lambda:self.undo_columns(True)).pack(side='left',padx=2)
        else:
            editbar=ttk.Frame(self,padding=(7,2));editbar.pack(fill='x')
            for label,command in [('Remover leituras',self.remove_reads),('Desfazer remoção',self.undo_reads),('Refazer remoção',lambda:self.undo_reads(True)),('Refazer montagem…',self.reassemble)]:
                ttk.Button(editbar,text=label,command=command).pack(side='left',padx=2)
        self.notice=tk.StringVar();ttk.Label(self,textvariable=self.notice,wraplength=1150,padding=6).pack(fill='x')
        zoom=ttk.Frame(self,padding=(7,2));zoom.pack(fill='x')
        ttk.Button(zoom,text='Visão geral',command=self.fit).pack(side='left')
        ttk.Button(zoom,text='−',width=3,command=lambda:self.zoom(.7)).pack(side='left')
        ttk.Button(zoom,text='+',width=3,command=lambda:self.zoom(1.4)).pack(side='left')
        self.zoom_label=ttk.Label(zoom);self.zoom_label.pack(side='left',padx=8)
        ttk.Label(zoom,text='Comparar com:').pack(side='left')
        self.reference=tk.StringVar(value='Consenso');self.ref_combo=ttk.Combobox(zoom,textvariable=self.reference,state='readonly',width=40);self.ref_combo.pack(side='left',padx=5)
        self.ref_combo.bind('<<ComboboxSelected>>',lambda e:self.draw())
        Tooltip(zoom,'Roda do mouse: rolar leituras. Shift + roda: aproximar/afastar. A referência deve estar entre as sequências deste contig; isto não executa um novo mapeamento.')
        self.mode=tk.StringVar(value='Maioria' if document.analysis['groups'][0].get('consensus_mode','majority')=='majority' else 'IUPAC')
        ttk.Label(zoom,text='Consenso:').pack(side='left')
        modebox=ttk.Combobox(zoom,textvariable=self.mode,values=['Maioria','IUPAC'],state='readonly',width=9);modebox.pack(side='left');modebox.bind('<<ComboboxSelected>>',self.change_mode)
        Tooltip(modebox,'Maioria: base A/C/G/T com mais de 50% dos votos úteis; empates e falta de maioria mantêm IUPAC. N e gaps não votam. Cada leitura tem um voto; na montagem guiada a referência não vota; leituras duplicadas também contam. Não usa ponderação por Phred.')
        self.header=Canvas(self,height=118,bg='#f4f6fa',highlightthickness=0);self.header.pack(fill='x',padx=(0,17))
        holder=ttk.Frame(self);holder.pack(fill='both',expand=True);self.canvas=Canvas(holder,bg='white',highlightthickness=0,takefocus=True)
        sy=ttk.Scrollbar(holder,command=self.scroll_y);sy.pack(side='right',fill='y');self.canvas.pack(fill='both',expand=True);self.canvas.configure(yscrollcommand=sy.set)
        sx=ttk.Scrollbar(self,orient='horizontal',command=self.scroll_x);sx.pack(fill='x');self.canvas.configure(xscrollcommand=sx.set)
        self.status=tk.StringVar(value='Selecione uma leitura e arraste sobre as bases. Cortes também atualizam a leitura de origem do projeto.')
        ttk.Label(self,textvariable=self.status,padding=7).pack(fill='x')
        for event,fn in [('<Button-1>',self.down),('<B1-Motion>',self.drag),('<KeyPress>',self.key),('<MouseWheel>',self.wheel),('<Configure>',self.schedule)]:self.canvas.bind(event,fn)
        self.canvas.bind('<Button-3>',self.context_menu)
        self.header.bind('<Button-3>',lambda e:self.context_menu(e,consensus=True))
        self.header.bind('<Button-1>',self.consensus_down);self.header.bind('<B1-Motion>',self.consensus_drag);self.header.bind('<MouseWheel>',self.wheel)
        Tooltip(self.header,'Rosa: discordância entre leituras ou gap interno. Laranja: consenso diferente do resultado inicial. Arraste no consenso para selecionar a região nas leituras. Não é qualidade Phred nem variante validada.')
        self._selection_scroll=None;self._selection_pointer=None
        for widget in (self.canvas,self.header):
            widget.bind('<ButtonRelease-1>',self.stop_selection_scroll,add='+')
            widget.bind('<Escape>',self.stop_selection_scroll,add='+')
        self.protocol('WM_DELETE_WINDOW',self.close);self.sync();self.after_idle(self.fit)
    def close(self):
        self.stop_selection_scroll()
        if self.pending:self.after_cancel(self.pending)
        if self in self.app.linked_windows:self.app.linked_windows.remove(self)
        self.destroy()
    def change_group(self,event=None):
        self.stop_selection_scroll()
        self.selected_reads.clear();self.selecting_reads=False;self.read_anchor=None
        self.group.set(self.combo.current());self.active_row=None;self.consensus_selected=False;self.anchor=self.cursor=0;self.reference.set('Consenso');self.mode.set('Maioria' if self.document.analysis['groups'][self.group.get()].get('consensus_mode','majority')=='majority' else 'IUPAC');self.fit()
    def change_mode(self,event=None):
        self.document.analysis['groups'][self.group.get()]['consensus_mode']='majority' if self.mode.get()=='Maioria' else 'iupac'
        self.document.dirty=True;self.app.library_dirty=True;self.sync();self.app.refresh()
    def consensus_down(self,event):
        if event.x<self.left or not 24<=event.y<=53:return
        self.selected_reads.clear();self.selecting_reads=False
        self.stop_selection_scroll();self.canvas.focus_set();self.active_row=None;self.consensus_selected=True;self.anchor=self.cursor=self.column(event);self.draw();self.selection_status()
    def consensus_drag(self,event):
        if not self.consensus_selected:return
        self.selection_motion(event)
    def sync(self):
        self.states=analysis_state(self.document,self.app.docs);self._trace_cache={};self._raster_cache=None;self._mismatch_key=None;self._summary_key=None;self._header_key=None;self._body_key=None;self.draw()
    def state(self):return self.states[self.group.get()]
    def scroll_y(self,*args):self.canvas.yview(*args);self.schedule()
    def scroll_x(self,*args):self.canvas.xview(*args);self.header.xview_moveto(self.canvas.xview()[0]);self.schedule()
    def fit(self):
        if not self.states:return
        self.cell=max(.005,(max(900,self.canvas.winfo_width())-self.left-25)/max(1,len(self.state()['consensus'])))
        self.canvas.xview_moveto(0);self.draw()
    def zoom(self,factor,x=None):
        x=max(self.left+5,x if x is not None else (self.canvas.winfo_width()+self.left)/2)
        col=(self.canvas.canvasx(x)-self.left)/self.cell
        self.cell=max(.005,min(36,self.cell*factor))
        total=max(self.canvas.winfo_width(),self.left+len(self.state()['consensus'])*self.cell+20)
        self.canvas.configure(scrollregion=(0,0,total,max(self.canvas.winfo_height(),len(self.state()['rows'])*self.rowheight)))
        self.canvas.xview_moveto(max(0,(self.left+col*self.cell-x)/total))
        # Coalesce wheel bursts: render the final zoom instead of every intermediate scale.
        if self.pending:self.after_cancel(self.pending)
        self.pending=self.after(65,self.draw)
    def wheel(self,event):
        if event.state&1:self.zoom(1.4 if event.delta>0 else 1/1.4,event.x)
        else:self.scroll_y('scroll',-1 if event.delta>0 else 1,'units')
        return 'break'
    def schedule(self,event=None):
        if self.pending:return
        self.pending=self.after(16,self.draw)
    def draw(self):
        if self.pending:self.after_cancel(self.pending)
        self.pending=None
        if not self.states:return
        c=self.canvas;h=self.header;self._frame_images=[];state=self.state();n=len(state['consensus']);rows=state['rows'];width=max(c.winfo_width(),900);total=max(width,self.left+n*self.cell+20)
        detail=self.cell>=9;trace_count=sum(bool(r['doc'].trace) for r in rows);show_trace=self.traces.get() and trace_count>0
        self.rowheight=86 if show_trace else 42 if detail else 28
        feature_y=self.rowheight
        if self.annotations.get():
            lanes=max((f['lane']+1 for r in rows for f in r.get('features',[])),default=0)
            self.rowheight+=lanes*20
        self.zoom_label.configure(text=f'{100*self.cell/17:.1f}%')
        choices=['Consenso']+[f'{i+1}: {r["doc"].record.id}' for i,r in enumerate(rows)]
        self.ref_combo.configure(values=choices)
        if self.reference.get() not in choices:self.reference.set('Consenso')
        ref_index=choices.index(self.reference.get())-1
        reference=rows[ref_index]['sequence'] if ref_index>=0 else state['consensus']
        c.configure(scrollregion=(0,0,total,max(c.winfo_height(),len(rows)*self.rowheight)),yscrollincrement=self.rowheight)
        h.configure(scrollregion=(0,0,total,118));h.xview_moveto(c.xview()[0]);xoff=c.canvasx(0)
        first=max(0,int(xoff/self.cell));last=min(n,first+int((width-self.left)/self.cell)+3)
        if self._summary_key!=id(state):
            self._summary_key=id(state);self._differences={r['column']-1:r for r in state['differences']};self._maxcov=max(state['coverage'],default=1) or 1
        differences=self._differences;selected=(min(self.anchor,self.cursor),max(self.anchor,self.cursor))
        maxcov=self._maxcov
        step=max(1,math.ceil(1/self.cell));tick=max(10,10**math.ceil(math.log10(max(1,80/self.cell))))
        header_key=(id(state),self.cell,first,last,xoff,detail,self.consensus_selected,selected,self.mode.get())
        header_changed=header_key!=self._header_key
        if header_changed:
            self._header_key=header_key;h.delete('all')
            for i in range((first//tick)*tick,last,tick):
                if i>=first:h.create_text(self.left+i*self.cell,12,text=str(i+1),anchor='w',font=('Consolas',8))
            for i in range(first,last,step):
                end=min(last,i+step);x=self.left+i*self.cell;x2=self.left+end*self.cell
                diff=next((differences[j] for j in range(i,end) if j in differences),None)
                h.create_rectangle(x,28,x2,51 if detail else 35,fill='#356caa' if self.consensus_selected and selected[0]<end and i<selected[1] else '#e69cb0' if diff and diff['conflict'] else '#48576b',outline='')
                if detail:h.create_text(x+self.cell/2,39,text=state['consensus'][i],fill='white',font=('Consolas',11,'bold'))
                height=40*max(state['coverage'][i:end],default=0)/maxcov
                h.create_rectangle(x,91-height,x2,91,fill='#279ed6',outline='')
                if diff and diff['changed']:h.create_rectangle(x,98,x2,103,fill='#d29040',outline='')
        top=max(0,int(c.canvasy(0)//self.rowheight));bottom=min(len(rows),top+int(max(c.winfo_height(),100)/self.rowheight)+2)
        from appearance import palette
        body_key=(id(state),self.cell,first,last,xoff,total,self.rowheight,ref_index,
                  self.consensus_selected,selected,self.active_row,tuple(sorted(self.selected_reads)),self.annotations.get(),palette(self)['bg'])
        if getattr(self,'_body_key',None)!=body_key:
            c.delete('all');self._body_key=body_key;self._drawn_rows={}
        # Retain visible rows and a small margin. Canvas scrolling moves them natively.
        keep_start=max(0,top-2);keep_end=min(len(rows),bottom+2)
        for index in list(self._drawn_rows):
            if not keep_start<=index<keep_end:
                c.delete('read_'+str(index));del self._drawn_rows[index]
        for row_index in range(keep_start,keep_end):
            if row_index in self._drawn_rows:continue
            previous_items=set(c.find_all());self._frame_images=[]
            row=rows[row_index];y=row_index*self.rowheight;seq=row['sequence'];d=row['doc'];base_y=y+(60 if show_trace else 15)
            if show_trace and d.trace:self.draw_trace(row,first,last,y)
            if not detail and row['span'] and not (show_trace and d.trace):
                lo,hi=row['span'];c.create_rectangle(self.left+lo*self.cell,y+11,self.left+(hi+1)*self.cell,y+17,fill='#f0b25c' if row_index==ref_index else '#b7c4d1',outline='')
            if not detail:
                from linked_render import overview
                overview(self,row,first,last,y,reference,ref_index)
            if detail:
                from linked_render import bases
                bases(self,row,first,last,base_y,reference,ref_index,
                      selected if self.consensus_selected or row_index==self.active_row else None)
            if not detail and (self.consensus_selected or row_index==self.active_row):
                c.create_rectangle(self.left+selected[0]*self.cell,y+5,self.left+selected[1]*self.cell,y+23,outline='#356caa',width=2)
            c.create_line(0,y+self.rowheight,total,y+self.rowheight,fill='#e8edf2')
            if self.annotations.get():
                from assembly_edit import draw_features
                draw_features(self,row,first,last,y+feature_y)
            c.create_rectangle(xoff,y,xoff+self.left-5,y+self.rowheight,fill='#dceaf1' if row_index==self.active_row or row_index in self.selected_reads else '#f1f4f8',outline='')
            c.create_text(xoff+8,y+14,text=('→ ' if row['strand']==1 else '← ')+d.record.id,anchor='w',width=self.left-18,font=('Segoe UI',9))
            if show_trace and d.trace:c.create_text(xoff+8,y+34,text=f'{len(d.record):,} nt · '+('sinais AB1' if d.trace else 'sem sinais AB1'),anchor='w',font=('Segoe UI',8),fill='#677888')
            for item in set(c.find_all())-previous_items:c.addtag_withtag('read_'+str(row_index),item)
            self._drawn_rows[row_index]=list(self._frame_images)
        if header_changed:
            h.create_rectangle(xoff,0,xoff+self.left-5,118,fill='#f4f6fa',outline='')
            for y,text in [(39,'Consenso · '+self.mode.get()),(78,f'Cobertura · máx {maxcov}')]:h.create_text(xoff+8,y,text=text,anchor='w',font=('Segoe UI',9))
        self.notice.set('Roda: rolar leituras · Shift + roda: zoom.')
    def draw_trace(self,row,first,last,y):
        from linked_render import trace
        trace(self,row,first,last,y)
    def apply_theme(self):
        if self.states:self.schedule()
    def column(self,event):return max(0,min(len(self.state()['consensus']),round((self.canvas.canvasx(event.x)-self.left)/self.cell)))
    def down(self,event):
        self.stop_selection_scroll()
        row=int(self.canvas.canvasy(event.y)//self.rowheight)
        if not 0<=row<len(self.state()['rows']):return
        if event.x<self.left and self.document.analysis['kind']=='assembly':
            if event.state&1 and self.read_anchor is not None:
                self.selected_reads=set(range(min(row,self.read_anchor),max(row,self.read_anchor)+1))
            elif event.state&4:
                self.selected_reads.symmetric_difference_update({row});self.read_anchor=row
            else:self.selected_reads={row};self.read_anchor=row
            self.selecting_reads=True;self.active_row=row;self.consensus_selected=False;self.anchor=self.cursor=0
            self.canvas.focus_set();self.draw();self.status.set(f'{len(self.selected_reads)} leituras selecionadas · Ctrl/Shift para selecionar · Delete para remover da montagem');return
        self.selected_reads.clear();self.selecting_reads=False
        self.consensus_selected=False;self.active_row=row;self.anchor=self.cursor=self.column(event);self.canvas.focus_set();self.draw();self.selection_status()
    def drag(self,event):
        if self.selecting_reads:return
        if self.active_row is None:return
        self.selection_motion(event)
    def stop_selection_scroll(self,event=None):
        if getattr(self,'_selection_scroll',None):
            self.after_cancel(self._selection_scroll);self._selection_scroll=None
        self._selection_pointer=None
    def selection_motion(self,event):
        self._selection_pointer=(event.widget,event.x_root,event.y_root)
        self.cursor=self.column(event);self.draw();self.selection_status()
        if self._selection_scroll is None:self.selection_scroll_tick()
    def selection_scroll_tick(self):
        self._selection_scroll=None
        if not self._selection_pointer:return
        widget,rootx,rooty=self._selection_pointer
        x=rootx-widget.winfo_rootx();width=self.canvas.winfo_width();margin=30
        direction=-1 if x<self.left+margin else 1 if x>width-margin else 0
        if direction:
            total=max(width,self.left+len(self.state()['consensus'])*self.cell+20)
            distance=self.left+margin-x if direction<0 else x-(width-margin)
            pixels=min(100,max(12,distance*.6))
            self.canvas.xview_moveto(max(0,self.canvas.xview()[0]+direction*pixels/total))
            edge=max(self.left,min(width,x))
            self.cursor=max(0,min(len(self.state()['consensus']),round((self.canvas.canvasx(edge)-self.left)/self.cell)))
            self.draw();self.selection_status()
        self._selection_scroll=self.after(35,self.selection_scroll_tick)
    def selected_row(self):
        rows=self.state()['rows']
        return rows[self.active_row] if self.active_row is not None and self.active_row<len(rows) else None
    def selection_status(self):
        if self.consensus_selected:
            a,b=sorted((self.anchor,self.cursor));count=sum(any(p is not None for p in r['indices'][a:b]) for r in self.state()['rows'])
            self.status.set(f'Consenso · colunas {a+1}–{b} · {b-a} colunas · {count} sequências com bases nesta região');return
        row=self.selected_row()
        if not row:return
        a,b=sorted((self.anchor,self.cursor));indices=[p for p in row['indices'][a:b] if p is not None]
        text=f'{row["doc"].record.id} · colunas {a+1}–{b}'
        if indices:text+=f' · fonte nt {min(indices)+1}–{max(indices)+1}'
        self.status.set(text)
    def key(self,event):
        if self.selecting_reads and event.keysym.lower() in ('backspace','delete'):
            self.remove_reads();return 'break'
        if self.document.analysis['kind']=='assembly' and event.state&4 and event.keysym.lower()=='z':
            self.undo_reads();return 'break'
        if event.state&4 and event.keysym.lower() in ('c','v'):
            self.copy_selection() if event.keysym.lower()=='c' else self.paste_selection()
            return 'break'
        if event.state&4 and event.keysym.lower()=='a':
            self.consensus_selected=True;self.active_row=None;self.anchor=0;self.cursor=len(self.state()['consensus']);self.draw();self.selection_status();return 'break'
        if event.state&4 and event.keysym.lower()=='z':
            if self.consensus_selected and self.document.analysis['kind']=='alignment':self.undo_columns()
            else:self.undo()
            return 'break'
        if not self.editable.get():return 'break'
        row=self.selected_row();a,b=sorted((self.anchor,self.cursor))
        if row and event.char.upper() in 'ACGTRYSWKMBDHVN' and event.char and b-a in (0,1):
            if a>=len(row['indices']):return 'break'
            if row['indices'][a] is None:
                if event.char.upper()=='N' and self.document.analysis['kind']=='alignment':
                    self.anchor=a;self.cursor=a+1;self.edit_columns('gaps_n')
                else:self.status.set('Gap sem base vinculada: use N para mascarar, ou edite a origem e realinhe.')
                return 'break'
            value=event.char.upper();value=str(Seq(value).complement()) if row['strand']==-1 else value;i=row['indices'][a];row['doc'].replace(i,i+1,value);self.app.refresh();self.anchor=self.cursor=min(a+1,len(row['indices']));self.draw()
        elif event.keysym.lower() in ('backspace','delete'):
            self.delete_selection()
        return 'break'
    def context_menu(self,event,consensus=False):
        menu=tk.Menu(self,tearoff=False)
        if not consensus and event.x<self.left and self.document.analysis['kind']=='assembly':
            row=int(self.canvas.canvasy(event.y)//self.rowheight)
            if row not in self.selected_reads:self.down(event)
            menu.add_command(label='Remover leituras da montagem',command=self.remove_reads)
            menu.add_command(label='Desfazer remoção',command=self.undo_reads)
            menu.add_command(label='Refazer montagem…',command=self.reassemble)
            menu.tk_popup(event.x_root,event.y_root);return
        menu.add_command(label='Copiar',command=self.copy_selection)
        menu.add_command(label='Colar',command=self.paste_selection)
        menu.add_command(label='Excluir seleção',command=self.delete_selection)
        if consensus:
            menu.add_separator()
            menu.add_command(label='Salvar consenso na biblioteca (FASTA)…',command=self.save_consensus_library)
            menu.add_command(label='Exportar consenso FASTA…',command=self.export_consensus)
        menu.tk_popup(event.x_root,event.y_root)
    def copy_selection(self):
        lo,hi=sorted((self.anchor,self.cursor))
        if lo==hi:return
        rows=self.state()['rows'] if self.consensus_selected else [self.selected_row()]
        text='\n'.join(r['sequence'][lo:hi] for r in rows if r)
        self.clipboard_clear();self.clipboard_append(text)
    def paste_selection(self):
        try:
            if not self.editable.get():raise ValueError('Ative Permitir edição para editar.')
            if self.document.analysis['kind']!='alignment':
                self.paste_linked_read();return
            from alignment_edit import paste
            paste(self.document,self.group.get(),*sorted((self.anchor,self.cursor)),self.clipboard_get(),None if self.consensus_selected else self.active_row)
            self.app.library_dirty=True;self.app.refresh();self.sync()
        except Exception as e:messagebox.showerror('Colar no alinhamento',str(e),parent=self)
    def paste_linked_read(self):
        from core import clean_dna
        lo,hi=sorted((self.anchor,self.cursor));row=self.selected_row()
        if not row:raise ValueError('Selecione uma leitura para colar na montagem.')
        indices=row['indices'][lo:hi];text=clean_dna(self.clipboard_get())
        if not indices or any(i is None for i in indices) or len(text)!=len(indices) or sorted(indices)!=list(range(min(indices),max(indices)+1)):
            raise ValueError('Na montagem, selecione bases contíguas de uma leitura, sem gaps, e cole a mesma quantidade de bases. Isso mantém suas posições vinculadas.')
        if row['strand']==-1:text=str(Seq(text).reverse_complement())
        row['doc'].replace(min(indices),max(indices)+1,text);self.app.library_dirty=True;self.app.refresh();self.sync()
    def delete_selection(self):
        if self.document.analysis['kind']=='alignment' or self.consensus_selected:return self.edit_columns('remove')
        try:
            if not self.editable.get():raise ValueError('Ative Permitir edição para editar.')
            row=self.selected_row();lo,hi=sorted((self.anchor,self.cursor))
            if not row or lo==hi:return
            indices=[i for i in row['indices'][lo:hi] if i is not None]
            if not indices:return
            if len(indices)>=len(row['doc'].record):raise ValueError('Não é possível apagar toda a leitura.')
            if sorted(indices)!=list(range(min(indices),max(indices)+1)):raise ValueError('Selecione um trecho contíguo da leitura.')
            if not messagebox.askyesno('Excluir bases vinculadas','Excluir estas bases também da sequência de origem?',parent=self):return
            row['doc'].replace(min(indices),max(indices)+1,'');self.app.library_dirty=True;self.app.refresh();self.sync()
        except Exception as e:messagebox.showerror('Excluir seleção',str(e),parent=self)
    def save_consensus_library(self):
        from tkinter import simpledialog
        name=simpledialog.askstring('Salvar consenso','Nome da sequência:',initialvalue=self.document.record.id+' — consenso',parent=self)
        if not name:return
        seq=self.state()['consensus'].replace('-','')
        if not seq:return
        record=SeqRecord(Seq(seq),id=name,description='Consenso de '+self.document.record.id)
        record.annotations.update(molecule_type='DNA',manticora_source_uid=self.document.uid)
        doc=Document(record,source=name+'.fasta',folder=self.document.folder)
        self.app.docs.append(doc);self.app.folders.add(doc.folder);self.app.library_dirty=True
        self.app.build_folders();self.app.refresh();self.app.save_library()
        self.status.set('Consenso salvo na biblioteca: '+name)
    def edit_columns(self,action,whole=False):
        from alignment_edit import change
        try:
            if not self.editable.get():raise ValueError('Ative Permitir edição para editar o alinhamento.')
            lo,hi=(0,len(self.state()['consensus'])) if whole else sorted((self.anchor,self.cursor))
            if lo==hi:raise ValueError('Arraste no consenso para selecionar colunas em todas as sequências.')
            row_index=None if self.consensus_selected or whole else self.active_row
            if action in ('remove','keep'):
                if not messagebox.askyesno('Editar alinhamento',f'{"Remover" if action=="remove" else "Manter somente"} colunas {lo+1}–{hi} em todas as sequências?\nO corte é aplicado ao alinhamento; as leituras de origem são preservadas.',parent=self):return
                row_index=None
            if change(self.document,self.group.get(),lo,hi,action,row_index):
                self.app.library_dirty=True;self.anchor=self.cursor=0;self.app.refresh();self.sync()
                self.status.set('Alinhamento editado. Exportação e árvore usarão estas colunas atuais.')
        except Exception as e:messagebox.showerror('Editar alinhamento',str(e),parent=self)
    def undo_columns(self,redo=False):
        from alignment_edit import undo
        if undo(self.document,redo):self.app.library_dirty=True;self.anchor=self.cursor=0;self.app.refresh();self.sync()
    def open_read(self):
        row=self.selected_row()
        if not row:self.status.set('Selecione uma leitura primeiro.');return
        d=row['doc']
        for win in self.app.sequence_windows:
            if win.document is d:win.deiconify();win.lift();return win
        from sequence_window import SequenceWindow
        win=SequenceWindow(self.app,d);self.app.sequence_windows.append(win);return win
    def trim_selection(self):
        row=self.selected_row()
        if not row:return
        try:
            lo,hi=terminal_trim_bounds(row,*sorted((self.anchor,self.cursor)));d=row['doc'];fingerprint=(str(d.record.seq),tuple(d.base_ids))
            win=tk.Toplevel(self);win.title('Aplicar corte vinculado');ttk.Label(win,text=f'{d.record.id}\nManter nt {lo+1}–{hi} na leitura de origem.\nRemover {lo} nt em 5′ e {len(d.record)-hi} nt em 3′.\nA leitura, este consenso e outras montagens vinculadas serão atualizados.',padding=18).pack()
            def apply():
                if fingerprint!=(str(d.record.seq),tuple(d.base_ids)):messagebox.showerror('Revisar corte','A leitura mudou. Selecione o intervalo novamente.',parent=win);return
                d.trim(lo,hi);self.document.analysis['history'].append(f'{d.record.id}: mantidos nt {lo+1}–{hi}.');self.app.library_dirty=True;self.app.refresh();win.destroy()
            ttk.Button(win,text='Aplicar corte à sequência de origem',command=apply).pack(pady=10)
        except Exception as e:messagebox.showerror('Corte de pontas',str(e),parent=self)
    def undo(self):
        row=self.selected_row()
        if row and row['doc'].undo():self.app.refresh()
    def redo(self):
        row=self.selected_row()
        if row and row['doc'].redo():self.app.refresh()
    def save(self):
        path=filedialog.asksaveasfilename(parent=self,defaultextension='.seqstudio.json',initialfile=self.document.record.id+'.seqstudio.json')
        if path:
            try:
                save_linked(self.document,self.app.docs,path);self.status.set('Montagem, fontes, cromatogramas e vínculos salvos em '+path)
            except Exception as e:messagebox.showerror('Salvar montagem',str(e),parent=self)
    def export_alignment(self):
        from linked_analysis import alignment_records
        try:
            records=alignment_records(self.document,self.app.docs,self.group.get())
            path=filedialog.asksaveasfilename(parent=self,defaultextension='.fasta',filetypes=[('FASTA alinhado','*.fasta'),('NEXUS','*.nex')])
            if path:SeqIO.write(records,path,'nexus' if Path(path).suffix.lower() in ('.nex','.nexus') else 'fasta')
        except Exception as e:messagebox.showerror('Exportar alinhamento',str(e),parent=self)
    def export_consensus(self):
        path=filedialog.asksaveasfilename(parent=self,defaultextension='.fasta')
        if path:
            records=[SeqRecord(Seq(s['consensus'].replace('-','')),id=f'consenso_{i+1}',description=g['name']) for i,(g,s) in enumerate(zip(self.document.analysis['groups'],self.states)) if s['consensus'].replace('-','')]
            SeqIO.write(records,path,'fasta')
    def differences(self):
        from extras_ui import table_window
        rows=[dict(r,calls='; '.join(f'{k}:{v}' for k,v in r['calls'].items())) for r in self.state()['differences']]
        table_window(self,'Diferenças por coluna · evidência não validada',rows)
    def realign(self):
        from analysis_windows import AnalysisWindow
        AnalysisWindow(self.app,'alignment',source_documents=linked_sources(self.document,self.app.docs))
    def remove_reads(self):
        from assembly_edit import remove_reads
        try:
            # View rows can omit missing sources, so map back to stored row indices.
            group=self.document.analysis['groups'][self.group.get()]
            chosen=[group['rows'].index(self.state()['rows'][i]['row']) for i in self.selected_reads]
            remove_reads(self.document,self.group.get(),chosen)
            self.selected_reads.clear();self.active_row=None;self.anchor=self.cursor=0
            self.app.library_dirty=True;self.sync();self.app.refresh()
            self.status.set('Leituras removidas somente da montagem. Consenso e cobertura atualizados; remoção pode ser desfeita.')
        except Exception as e:messagebox.showerror('Remover leituras',str(e),parent=self)
    def undo_reads(self,redo=False):
        from assembly_edit import undo
        if undo(self.document,redo):
            self.selected_reads.clear();self.active_row=None;self.anchor=self.cursor=0
            self.app.library_dirty=True;self.sync();self.app.refresh()
    def reassemble(self):
        from assembly_edit import remaining_sources
        from analysis_windows import AnalysisWindow
        try:
            docs=remaining_sources(self.document,self.app.docs,self.group.get())
            if len(docs)<2:raise ValueError('São necessárias pelo menos duas sequências para refazer a montagem.')
            win=AnalysisWindow(self.app,'assembly',source_documents=docs)
            card=self.document.analysis.get('provenance') or {};params=card.get('parameters',{})
            for key,value in params.items():
                target=getattr(win,key,None)
                if hasattr(target,'set'):target.set(value)
                if key in win.values:win.values[key].set(value)
            # Reassembly uses remaining linked Sanger sources, never old FASTQ paths.
            for key in ('r1','r2'):win.values[key].set('')
            method=params.get('assembler',self.document.analysis.get('method',''))
            if 'CAP3' in method:win.assembler.set('CAP3 externo')
            if method.startswith('Guiada') or self.document.analysis['groups'][self.group.get()].get('reference_uid'):
                win.assembler.set('Guiada por referência · BLASTn')
            ref=self.document.analysis['groups'][self.group.get()].get('reference_uid',params.get('reference_uid'))
            win.reference_choice.set(next((key for key,uid in win.reference_choices.items() if uid==ref),''))
            win.repeat_parent=card.get('id',self.document.uid)
            win.activity.set('Leituras restantes deste contig · revise os parâmetros. O resultado será salvo como nova montagem.')
            win.lift()
        except Exception as e:messagebox.showerror('Refazer montagem',str(e),parent=self)
    def tree(self):
        state=self.state()
        if state['unplaced'] or state['missing'] or state['unmapped']:
            messagebox.showerror('Revisar alinhamento','Resolva fontes ausentes e realinhe as novas bases antes da árvore.',parent=self);return
        from analysis_windows import AnalysisWindow
        records=[SeqRecord(Seq(row['sequence']),id=row['doc'].record.id,description='') for row in state['rows']]
        from analysis_windows import choose_phylogeny
        choose_phylogeny(self.app,records,alignment_name=self.document.record.id)


