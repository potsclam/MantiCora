# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
from appearance import Canvas
"""Wrapped editable sequence canvas; signal rendering uses true peak associations."""
import math
import tkinter as tk
from tkinter import ttk
from Bio.Seq import Seq
from core import clean_dna, feature_name
from extras_ui import AA_COLORS,orf_dialog

COLORS={'A':'#23985c','C':'#397ed0','G':'#525b68','T':'#dc5967'}
PASTELS=['#d3e6f2','#e8d8ee','#d1e7d5','#f1dfc7']

class SequenceEditor(ttk.Frame):
    def __init__(self,app,parent,sequence_only=False):
        super().__init__(parent);self.app=app;self.document=None;self.anchor=0;self.cursor=0;self.cell=17;self.left=112;self.rowheight=174;self.columns=50;self.pending=None;self.sequence_only=sequence_only
        bar=ttk.Frame(self,padding=5);bar.pack(fill='x')
        self.editable=tk.BooleanVar(value=False)
        ttk.Checkbutton(bar,text='Permitir edição',variable=self.editable).pack(side='left')
        for label,fn in [('Desfazer',app.undo),('Refazer',app.redo)]:ttk.Button(bar,text=label,command=fn).pack(side='left',padx=2)
        ttk.Label(bar,text='Zoom').pack(side='left',padx=(10,2));ttk.Button(bar,text='−',width=2,command=lambda:self.zoom(-2)).pack(side='left');ttk.Button(bar,text='+',width=2,command=lambda:self.zoom(2)).pack(side='left')
        body=ttk.Frame(self);body.pack(fill='both',expand=True)
        self.show_trace=tk.BooleanVar(value=False);self.show_quality=tk.BooleanVar(value=True);self.show_translation=tk.BooleanVar(value=False);self.show_features=tk.BooleanVar(value=True)
        self.show_complement=tk.BooleanVar(value=False);self.show_name=tk.BooleanVar(value=True);self.wrap=tk.BooleanVar(value=True)
        self.frame=tk.IntVar(value=1);self.genetic_code=tk.IntVar(value=1);self.color_mode=tk.StringVar(value='Nucleotídeo')
        from editor_sidebar import EditorSidebar
        self.sidebar=EditorSidebar(self,body);self.sidebar.pack(side='right',fill='y')
        holder=ttk.Frame(body);holder.pack(side='left',fill='both',expand=True)
        self.canvas=Canvas(holder,bg='white',highlightthickness=0,takefocus=True)
        scroll=ttk.Scrollbar(holder,orient='vertical',command=self.scroll);scroll.pack(side='right',fill='y')
        horizontal=ttk.Scrollbar(holder,orient='horizontal',command=self.horizontal_scroll);horizontal.pack(side='bottom',fill='x');self.canvas.configure(xscrollcommand=horizontal.set);self.canvas.pack(fill='both',expand=True)
        self.canvas.configure(yscrollcommand=scroll.set)
        for event,fn in [('<Configure>',self.schedule),('<Button-1>',self.down),('<B1-Motion>',self.drag),('<KeyPress>',self.key),('<MouseWheel>',self.wheel)]:self.canvas.bind(event,fn)
        self.canvas.bind('<<Paste>>',lambda e:self.paste());self.canvas.bind('<<Copy>>',lambda e:self.copy());self.canvas.bind('<<Cut>>',lambda e:self.cut())
        menu=tk.Menu(self,tearoff=False)
        for label,fn in [('Copiar bases',self.copy),('Recortar',self.cut),('Colar',self.paste),('Traduzir e salvar proteína…',lambda:__import__('protein_library').translate_selection(app)),('Anotar seleção',app.add_feature),('Oligo da seleção…',lambda:__import__('oligo_ui').oligo_from_selection(app))]:menu.add_command(label=label,command=fn)
        def popup(event):
            try:menu.tk_popup(event.x_root,event.y_root)
            finally:menu.grab_release()
        self.canvas.bind('<Button-3>',popup)
        self.status=tk.StringVar(value='Importe uma sequência.');ttk.Label(self,textvariable=self.status,padding=5).pack(fill='x')
    def load(self,d):
        if d is not self.document:self.selected_parts=[];self.anchor=self.cursor=0;self.canvas.yview_moveto(0)
        self.document=d
        if d:self.anchor=min(self.anchor,len(d.record));self.cursor=min(self.cursor,len(d.record))
        self.redraw()
    def schedule(self,event=None):
        if self.pending:self.after_cancel(self.pending)
        def draw():
            previous=self.columns;self.redraw()
            if previous!=self.columns and self.anchor!=self.cursor:self.ensure_visible()
        self.pending=self.after(30,draw)
    def horizontal_scroll(self,*args):self.canvas.xview(*args);self.redraw()
    def scroll(self,*args):self.canvas.yview(*args);self.redraw()
    def wheel(self,event):self.canvas.yview_scroll(-int(event.delta/120),'units');self.redraw();return 'break'
    def zoom(self,delta):self.cell=max(12,min(32,self.cell+delta));self.redraw();self.ensure_visible()
    def selection(self):return min(self.anchor,self.cursor),max(self.anchor,self.cursor)
    def select(self,lo,hi):self.selected_parts=[];self.anchor=lo;self.cursor=hi;self.ensure_visible();self.redraw()
    def index_at(self,event):
        if not self.document:return 0
        row=max(0,int(self.canvas.canvasy(event.y)//self.rowheight));col=round((self.canvas.canvasx(event.x)-self.left)/self.cell)
        return max(0,min(len(self.document.record),row*self.columns+max(0,min(self.columns,col))))
    def down(self,event):
        self.canvas.focus_set();self._orf_click=False
        self.selected_parts=[]
        for item in self.canvas.find_withtag('current'):
            for tag in self.canvas.gettags(item):
                if tag in getattr(self,'orf_regions',{}):
                    self._orf_click=True
                    from feature_selection import between_features
                    parts=between_features(self.app,self.document,self.orf_regions[tag],bool(event.state&1));self.selected_parts=parts;self.anchor=min(a for a,b in parts);self.cursor=max(b for a,b in parts);self.ensure_visible();return 'break'
        self.app._feature_selection_anchor=None
        index=self.index_at(event)
        if not(event.state&1):self.anchor=index
        self.cursor=index;self.redraw()
    def drag(self,event):
        if getattr(self,'_orf_click',False):return 'break'
        self.cursor=self.index_at(event)
        if event.y<20:self.canvas.yview_scroll(-1,'units')
        elif event.y>self.canvas.winfo_height()-20:self.canvas.yview_scroll(1,'units')
        self.redraw()
    def ensure_visible(self):
        if not self.document:return
        n=len(self.document.record);target=min(self.anchor,self.cursor) if self.anchor!=self.cursor else self.cursor;y=(min(target,max(0,n-1))//self.columns)*self.rowheight
        top=self.canvas.canvasy(0);height=max(1,self.canvas.winfo_height());total=max(height,math.ceil(n/self.columns)*self.rowheight)
        if y<top:self.canvas.yview_moveto(y/total)
        elif y+self.rowheight>top+height:self.canvas.yview_moveto(max(0,y+self.rowheight-height)/total)
        if not self.wrap.get():
            x=self.left+self.cursor*self.cell;left=self.canvas.canvasx(0);width=max(1,self.canvas.winfo_width());total=max(width,self.left+n*self.cell+20)
            if x<left:self.canvas.xview_moveto(max(0,(x-self.left)/total))
            elif x>left+width-self.cell:self.canvas.xview_moveto(max(0,(x-width+self.cell*2)/total))
        self.redraw()
    def copy(self):
        if self.document:
            lo,hi=self.selection()
            if hi>lo:self.clipboard_clear();self.clipboard_append(''.join(str(self.document.record.seq[a:b]) for a,b in (getattr(self,'selected_parts',[]) or [(lo,hi)])))
        return 'break'
    def cut(self):
        if not self.editable.get():return 'break'
        self.copy();self.replace('');return 'break'
    def paste(self):
        try:self.replace(self.clipboard_get())
        except tk.TclError:pass
        return 'break'
    def replace(self,value):
        if self.document and self.document.analysis:self.status.set('Consenso derivado: abra a montagem para editar as leituras.');return
        if not self.document or not self.editable.get():self.status.set('Ative Permitir edição para alterar bases.');return
        if len(getattr(self,'selected_parts',[]))>1:self.status.set('Seleção descontínua: selecione um trecho contínuo para editar.');return
        try:
            value=clean_dna(value);lo,hi=self.selection();self.document.replace(lo,hi,value);self.selected_parts=[];self.anchor=self.cursor=lo+len(value)
            self.app.refresh();self.ensure_visible();self.canvas.focus_set()
        except Exception as e:self.app.error(e)
    def key(self,event):
        if not self.document:return 'break'
        if event.keysym.lower() in ('left','right','up','down','home','end'):self.selected_parts=[]
        key=event.keysym.lower();ctrl=event.state&4;shift=event.state&1;n=len(self.document.record)
        if ctrl:
            if key=='c':return self.copy()
            if key=='v':return self.paste()
            if key=='x':return self.cut()
            if key=='a':self.select(0,n)
            elif key=='z':self.app.undo()
            elif key=='y':self.app.redo()
            return 'break'
        if key in ('left','right','up','down','home','end'):
            lo,hi=self.selection()
            if not shift and lo!=hi and key in ('left','right'):self.cursor=lo if key=='left' else hi
            elif key=='home':self.cursor=(self.cursor//self.columns)*self.columns
            elif key=='end':self.cursor=min(n,(self.cursor//self.columns+1)*self.columns)
            else:self.cursor=max(0,min(n,self.cursor+{'left':-1,'right':1,'up':-self.columns,'down':self.columns}[key]))
            if not shift:self.anchor=self.cursor
            self.ensure_visible();return 'break'
        if key in ('backspace','delete'):
            if not self.editable.get():return 'break'
            if self.anchor==self.cursor:
                if key=='backspace':self.anchor=max(0,self.cursor-1)
                else:self.cursor=min(n,self.cursor+1)
            self.replace('');return 'break'
        if event.char and event.char.upper() in 'ACGTRYSWKMBDHVNU':self.replace(event.char)
        return 'break'
    def redraw(self):
        self.pending=None;c=self.canvas;c.delete('all');self.orf_regions={};d=self.document
        if not d:c.create_text(25,35,anchor='w',text='Importe FASTA, GenBank, FASTQ ou AB1 para começar.');return
        n=len(d.record);seq=str(d.record.seq)
        if getattr(d,'_orf_sequence',None)!=seq:d._orf_preview=[]
        if self.sidebar.signature and not self.sidebar.valid():
            self.sidebar.results=[];self.sidebar.signature=None;self.sidebar.list.delete(0,'end');self.sidebar.message.set('Documento ou bases mudaram. Aplique a busca novamente.')
        from Bio.SeqFeature import SeqFeature,SimpleLocation,CompoundLocation
        from oligos import hit_parts
        from map_shapes import unique_features
        display_features=unique_features(d.record.features)
        if getattr(d,'_motif_sequence',None)==seq:
            for hit in getattr(d,'_motif_hits',[])[:200]:
                parts=[SimpleLocation(a,b,strand=hit['strand']) for a,b in hit_parts(hit,n)];location=parts[0] if len(parts)==1 else CompoundLocation(parts)
                if any(f.type=='primer_bind' and f.location==location and f.qualifiers.get('sequence')==[hit['primer']] for f in d.record.features):continue
                display_features.append(SeqFeature(location,type='primer_bind',qualifiers={'label':[hit['name']+f' ({hit["similarity"]:.1f}%)']}))
        orfs=[f for f in d.record.features if f.type=='ORF']+getattr(d,'_orf_preview',[])
        lanes=[];orf_lanes=[]
        if self.show_features.get():
            for f in sorted(orfs,key=lambda f:int(f.location.start)):
                a,b=int(f.location.start),int(f.location.end);lane=next((i for i,end in enumerate(lanes) if end<=a),len(lanes))
                if lane==len(lanes):lanes.append(b)
                else:lanes[lane]=b
                orf_lanes.append((f,lane))
        self.left=112 if self.show_name.get() else 36
        base_y=111 if (self.show_trace.get() and d.trace) or (self.show_quality.get() and d.record.letter_annotations.get('phred_quality') is not None) else 36
        complement_y=base_y+24;translation_y=base_y+24+(24 if self.show_complement.get() else 0)
        annotation_y=base_y+20+(24 if self.show_complement.get() else 0)+(24 if self.show_translation.get() else 0)
        has_annotations=any(f.type not in ('source','ORF','primer_bind') for f in display_features) and self.show_features.get()
        has_primers=any(f.type=='primer_bind' for f in display_features) and self.show_features.get()
        has_cuts=bool(getattr(d,'_restriction_sites',[])) and getattr(d,'_restriction_sequence',None)==seq and self.show_features.get()
        from tkinter.font import Font
        from map_shapes import lane_for
        primer_font=Font(font=('Segoe UI',8));primer_lanes=[];primer_levels={}
        if has_primers:
            for fi,f in enumerate(display_features):
                if f.type!='primer_bind' or not f.location:continue
                label_bases=(primer_font.measure(feature_name(f))+12)/self.cell
                spans=[(int(p.start),max(int(p.end),int(p.start)+label_bases)) for p in f.location.parts]
                primer_levels[fi]=lane_for(spans,primer_lanes)
        primer_y=annotation_y+(24 if has_annotations else 0);restriction_y=primer_y+26*len(primer_lanes)
        orf_y=restriction_y+(24 if has_cuts else 0)
        self.rowheight=orf_y+18*len(lanes)+18
        width=max(c.winfo_width(),300)
        self.columns=max(10,int((width-self.left-15)//self.cell)) if self.wrap.get() else max(1,n)
        rows=max(1,math.ceil(n/self.columns));total_width=width if self.wrap.get() else max(width,self.left+n*self.cell+20)
        c.configure(scrollregion=(0,0,total_width,rows*self.rowheight),yscrollincrement=28)
        if self.wrap.get():c.xview_moveto(0)
        top=max(0,int(c.canvasy(0)//self.rowheight));bottom=min(rows,top+math.ceil(max(c.winfo_height(),200)/self.rowheight)+2)
        lo,hi=self.selection();q=d.record.letter_annotations.get('phred_quality');offset=abs(self.frame.get())-1
        oriented=seq if self.frame.get()>0 or not self.show_translation.get() else str(Seq(seq).reverse_complement())
        protein=str(Seq(oriented[offset:offset+max(0,((n-offset)//3))*3]).translate(table=self.genetic_code.get())) if self.show_translation.get() and n>offset else ''
        complement=str(Seq(seq).complement()) if self.show_complement.get() else ''
        for row in range(top,bottom):
            row_start=row*self.columns;row_end=min(n,row_start+self.columns);start=row_start;end=row_end;y=row*self.rowheight
            if not self.wrap.get():
                start=max(0,int((c.canvasx(0)-self.left)//self.cell)-2);end=min(n,int((c.canvasx(width)-self.left)//self.cell)+3)
            c.create_rectangle(0,y,self.left-8,y+self.rowheight,fill='#f0f4f8',outline='')
            if self.show_name.get():c.create_text(8,y+base_y-8,text=d.record.id[:15],anchor='w',font=('Segoe UI',8),fill='#44556a')
            if self.show_name.get():c.create_text(8,y+base_y+10,text=f'{row_start+1}–{row_end}',anchor='w',font=('Consolas',8),fill='#63758a')
            if complement:c.create_text(8,y+complement_y,text='3′',anchor='w',font=('Consolas',8))
            c.create_line(0,y+self.rowheight-1,total_width,y+self.rowheight-1,fill='#dce4eb')
            if self.show_trace.get() and d.trace:self.draw_signal(start,end,y,row_start)
            elif self.show_trace.get() and row==top and base_y>36:c.create_text(self.left,y+65,text='Sem sinal AB1 associado',anchor='w',fill='#8b96a3',font=('Segoe UI',9))
            for i in range(start,end):
                x=self.left+(i-row_start)*self.cell
                if i==row_start or (i+1)%10==0:c.create_text(x+self.cell/2,y+12,text=str(i+1),font=('Consolas',8),fill='#526379')
                if q is not None and self.show_quality.get():
                    h=min(60,max(0,q[i]))/60*28;c.create_rectangle(x,y+46-h,x+self.cell,y+46,fill='#dceafa',outline='#a7c8e5')
                selected=any(a<=i<b for a,b in self.selected_parts) if getattr(self,'selected_parts',[]) else lo<=i<hi;trim=d.record.annotations.get('seqstudio_trim');masked=trim is not None and not trim[0]<=i<trim[1]
                fill='#f1f6f9'
                if self.color_mode.get()=='Qualidade Phred' and q is not None:fill='#d9edda' if q[i]>=30 else '#f9ebba' if q[i]>=20 else '#f3d1cf'
                c.create_rectangle(x,y+base_y-11,x+self.cell,y+base_y+12,fill='#356caa' if selected else fill,outline='')
                c.create_text(x+self.cell/2,y+base_y,text=seq[i],font=('Consolas',12,'bold'),fill='white' if selected else '#b6bec5' if masked else COLORS.get(seq[i],'#866899'))
                if d.origins[i] is None:c.create_line(x+2,y+base_y+10,x+self.cell-2,y+base_y+10,fill='#c17b35',width=2)
                if complement:c.create_text(x+self.cell/2,y+complement_y,text=complement[i],font=('Consolas',11),fill=COLORS.get(complement[i],'#866899'),tags='complement')
                position=i if self.frame.get()>0 else n-1-i
                if protein and position>=offset and (position-offset)%3==1:
                    aa=(position-offset)//3
                    if aa<len(protein):
                        c.create_rectangle(x-self.cell,y+translation_y-10,x+2*self.cell,y+translation_y+10,fill=AA_COLORS.get(protein[aa],'#eee'),outline='white',tags='translation')
                        c.create_text(x+self.cell/2,y+translation_y,text=protein[aa],font=('Consolas',10,'bold'),fill='#243245',tags='translation')
            if self.show_features.get():
                for fi,f in enumerate(display_features):
                    if not f.location or f.type in ('source','ORF'):continue
                    for part in f.location.parts:
                        a=max(start,int(part.start));b=min(end,int(part.end))
                        if a>=b:continue
                        x1=self.left+(a-row_start)*self.cell;x2=self.left+(b-row_start)*self.cell;fy=y+(primer_y+26*primer_levels.get(fi,0) if f.type=='primer_bind' else annotation_y+(7 if part.strand==-1 else 0))
                        tag=f'feature_{fi}';self.orf_regions[tag]=[(int(p.start),int(p.end)) for p in f.location.parts]
                        if f.type=='primer_bind':
                            c.create_line(x1,fy+8,x2,fy+8,fill='#2468ad',width=3,arrow='first' if part.strand==-1 else 'last',tags=tag)
                            c.create_text(x1,fy-4,text=feature_name(f),anchor='w',fill='#2468ad',font=('Segoe UI',8),tags=tag)
                        else:c.create_rectangle(x1,fy,x2,fy+10,fill=PASTELS[fi%4],outline='#97a7b8',tags=tag)
                        if f.type!='primer_bind' and x2-x1>60:c.create_text((x1+x2)/2,fy+5,text=feature_name(f)[:24],font=('Segoe UI',7),tags=tag)
            if self.show_features.get() and getattr(d,'_restriction_sequence',None)==seq:
                for site in getattr(d,'_restriction_sites',[]):
                    for cut in site['cuts']:
                        pos=(cut-1)%n if d.record.annotations.get('topology')=='circular' else cut-1
                        if start<=pos<end:
                            x=self.left+(pos-row_start)*self.cell;c.create_line(x,y+restriction_y,x,y+restriction_y+8,fill='#d05041',width=2);c.create_text(x,y+restriction_y-5,text=site['enzyme'],anchor='w',font=('Segoe UI',8),fill='#c44538')
            for oi,(f,lane) in enumerate(orf_lanes):
                a=max(start,int(f.location.start));b=min(end,int(f.location.end))
                if a>=b:continue
                x1=self.left+(a-row_start)*self.cell;x2=self.left+(b-row_start)*self.cell;fy=y+orf_y+18*lane
                tag=f'orf_{row}_{oi}';color='#d5e7dc' if f.location.strand==1 else '#e3d9ef'
                c.create_rectangle(x1,fy,x2,fy+14,fill=color,outline='#80958b',tags=tag)
                arrow='→' if f.location.strand==1 else '←'
                if x2-x1>20:c.create_text((x1+x2)/2,fy+7,text=(arrow+' '+feature_name(f))[:max(1,int((x2-x1-4)/7))],font=('Segoe UI',8),tags=tag)
                self.orf_regions[tag]=[(int(p.start),int(p.end)) for p in f.location.parts]
            for edit in d.record.annotations.get('seqstudio_edits',[]):
                pos=edit['position']
                if start<=pos<end or (pos==n and end==n):
                    x=self.left+(pos-row_start)*self.cell;label='−'+str(len(edit['old'])) if not edit['new'] else '·'
                    c.create_text(x+3,y+base_y+12,text=label,anchor='nw',fill='#a67566',font=('Segoe UI',7),tags='editmark')
            if self.cursor==self.anchor and start<=self.cursor<=end:
                x=self.left+(self.cursor-row_start)*self.cell;c.create_line(x,y+base_y-12,x,y+base_y+13,fill='#1b416a',width=2)
        text=f'Seleção: nt {lo+1}–{hi} · {hi-lo} nt' if hi>lo else f'Cursor: antes da base {self.cursor+1}'
        if hi>lo:
            bases=seq[lo:hi];canonical=sum(bases.count(b) for b in 'ACGT');text+=f' · GC {100*(bases.count("G")+bases.count("C"))/canonical:.1f}%' if canonical else ' · GC indefinido'
        if len(getattr(self,'selected_parts',[]))>1:text='Seleção descontínua · '+', '.join(f'{a+1}–{b}' for a,b in self.selected_parts)+' · '+str(sum(b-a for a,b in self.selected_parts))+' nt'
        self.status.set(text+' · '+('Edição ativa' if self.editable.get() else 'Somente leitura'))
    def draw_signal(self,start,end,y,origin=None):
        origin=start if origin is None else origin
        d=self.document;peaks=d.trace['peaks'];mapped=[i for i in range(max(0,start-1),min(len(d.record),end+1)) if d.origins[i] is not None]
        if len(mapped)<2:return
        segments=[];maximum=1
        for a,b in zip(mapped,mapped[1:]):
            oa,ob=d.origins[a],d.origins[b]
            if b!=a+1 or ob!=oa+1:continue
            p1,p2=peaks[oa],peaks[ob]
            if p2<=p1:continue
            segments.append((a,p1,p2))
            for signal in d.trace['channels'].values():maximum=max(maximum,max(signal[p1:p2+1],default=0))
        for base,signal in d.trace['channels'].items():
            for a,p1,p2 in segments:
                points=[]
                for sample in range(p1,min(p2+1,len(signal))):
                    x=self.left+(a-origin+.5+(sample-p1)/(p2-p1))*self.cell
                    if self.left+(start-origin)*self.cell<=x<=self.left+(end-origin)*self.cell:points.extend((x,y+98-48*signal[sample]/maximum))
                if len(points)>=4:self.canvas.create_line(*points,fill=COLORS.get(base,'gray'),width=1)
