# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
from appearance import Canvas
"""Native linked circular/linear map; multipart locations stay multipart."""
import tkinter as tk
from tkinter import ttk,messagebox
import math
from Bio import SeqIO
from Bio.Seq import Seq
from Bio.SeqRecord import SeqRecord
from core import feature_name
from oligos import hit_parts

class MolecularMap(ttk.Frame):
    def __init__(self,app,parent):
        super().__init__(parent);self.app=app;self.document=app.document;self.parts=[];self.label='';self.objects={};self.zoom=1.;self.drag_start=None;self.base_positions={};self.signature=None
        toolbar=ttk.Frame(self,padding=6);toolbar.pack(fill='x');ttk.Label(toolbar,text='Mapa molecular interativo',font=('Segoe UI',max(10,round(10*self.zoom)),'bold')).pack(side='left',padx=(2,16));self.view=tk.StringVar(value='Automático');box=ttk.Combobox(toolbar,textvariable=self.view,values=['Automático','Linear','Circular'],state='readonly',width=12);box.pack(side='left');box.bind('<<ComboboxSelected>>',lambda _:self.redraw())
        for label,fn in [('−',lambda:self.set_zoom(self.zoom-.25)),('+',lambda:self.set_zoom(self.zoom+.25)),('Ajustar',lambda:self.set_zoom(1))]:ttk.Button(toolbar,text=label,command=fn,width=7).pack(side='left',padx=2)
        self.percent=ttk.Label(toolbar,text='100%');self.percent.pack(side='left',padx=5)
        ttk.Button(toolbar,text='Exportar…',command=lambda:__import__('figure_export').export_map(self)).pack(side='right',padx=3)
        self.features=tk.BooleanVar(value=True);self.motifs=tk.BooleanVar(value=True);self.sites=tk.BooleanVar(value=False)
        for text,v in [('Anotações',self.features),('Motivos',self.motifs),('Restrições',self.sites)]:ttk.Checkbutton(toolbar,text=text,variable=v,command=self.redraw).pack(side='left',padx=4)
        from enzyme_picker import EnzymeSelection
        self.enzymes=tk.StringVar(value='EcoRI, BamHI, HindIII')
        EnzymeSelection(self,self.enzymes,self.apply_enzymes).pack(fill='x',padx=8,pady=(0,6))
        self.split=ttk.Panedwindow(self,orient='vertical');self.split.pack(fill='both',expand=True);top=ttk.Frame(self.split);self.split.add(top,weight=2)
        self.canvas=Canvas(top,bg='white',highlightthickness=0,height=330);self.canvas._appearance_light=True;sy=ttk.Scrollbar(top,command=self.canvas.yview);sy.pack(side='right',fill='y');sx=ttk.Scrollbar(top,orient='horizontal',command=self.canvas.xview);sx.pack(side='bottom',fill='x');self.canvas.configure(xscrollcommand=sx.set,yscrollcommand=sy.set);self.canvas.pack(fill='both',expand=True)
        self.canvas.bind('<Configure>',lambda _:self.redraw());self.canvas.bind('<Button-1>',self.down);self.canvas.bind('<B1-Motion>',self.drag);self.canvas.bind('<Control-MouseWheel>',lambda e:self.set_zoom(self.zoom+(.25 if e.delta>0 else -.25)))
        self.canvas.bind('<Alt-Button-1>',lambda e:self.canvas.scan_mark(e.x,e.y));self.canvas.bind('<Alt-B1-Motion>',lambda e:self.canvas.scan_dragto(e.x,e.y,gain=1))
        legend=ttk.Frame(top,padding=6);legend.pack(side='bottom',fill='x',before=self.canvas)
        for label,color in [('━ Sítio de restrição','#2468ad'),('━ Anotação molecular','#589a81'),('━ Região selecionada','#d88d10')]:ttk.Label(legend,text=label,foreground=color).pack(side='left',padx=(0,15))
        ttk.Label(legend,text='Ctrl+roda: zoom · Alt+arraste: mover').pack(side='left')
        self.annotation_summary=ttk.Label(top,padding=6);self.annotation_summary.pack(side='bottom',fill='x',before=self.canvas)
        bottom=ttk.Frame(self.split);self.split.add(bottom,weight=3);ttk.Label(bottom,text='Sequência de nucleotídeos — vinculada ao mapa',font=('Segoe UI',max(10,round(10*self.zoom)),'bold'),padding=6).pack(fill='x');row=ttk.Frame(bottom,padding=5);row.pack(fill='x');self.start=tk.StringVar(value='1');self.end=tk.StringVar(value='1')
        for text,var in [('Início',self.start),('Fim',self.end)]:ttk.Label(row,text=text).pack(side='left');ttk.Entry(row,textvariable=var,width=9).pack(side='left',padx=4)
        row.pack_forget()
        self.info=tk.StringVar(value='Clique em uma anotação ou arraste no mapa. Alt+arraste move o mapa.');ttk.Label(bottom,textvariable=self.info,wraplength=900,padding=4)
        self.editor_host=ttk.Frame(bottom);self.editor_host.pack(fill='both',expand=True)
        self.sync()
    def apply_enzymes(self):
        self.sites.set(bool(self.enzymes.get()));self.redraw()
    def circular(self):return self.view.get()=='Circular' or self.view.get()=='Automático' and self.document.record.annotations.get('topology')=='circular'
    def sync(self):
        signature=(str(self.document.record.seq),self.document.record.annotations.get('topology'),repr(self.document.record.features),repr(getattr(self.document,'_motif_hits',[])))
        if signature!=self.signature:
            if self.signature and self.signature[0]!=signature[0]:self.parts=[]
            self.signature=signature;self.redraw();self.draw_bases()
    def set_zoom(self,value):self.zoom=max(.75,min(3.5,value));self.percent.config(text=f'{self.zoom:.0%}');self.redraw()
    def select_parts(self,parts,label='Seleção'):
        n=len(self.document.record);self.parts=[(max(0,a),min(n,b)) for a,b in parts if 0<=a<b<=n];self.label=label
        if not self.parts:return
        self.start.set(self.parts[0][0]+1);self.end.set(self.parts[-1][1]);self.draw_bases();self.redraw()
        # A disjoint circular selection is shown here, never flattened into a
        # misleading contiguous edit interval in the text editor.
        if len(self.parts)==1:self.app.sequence_editor.select(*self.parts[0])
        else:
            editor=self.app.sequence_editor;editor.selected_parts=list(self.parts);editor.anchor=min(a for a,b in self.parts);editor.cursor=max(b for a,b in self.parts);editor.ensure_visible()
        if hasattr(self.app,'last_map_selection'):self.app.last_map_selection=self.app.sequence_editor.selection()
        self.info.set(label+' · '+', '.join(f'{a+1}–{b}' for a,b in self.parts)+f' · {sum(b-a for a,b in self.parts)} nt'+(' · seleção em vários trechos; edição na aba Sequência.' if len(self.parts)>1 else ' · edição no painel de bases.'))
    def coordinates(self):
        try:
            a,b=int(self.start.get()),int(self.end.get());n=len(self.document.record)
            if not 1<=a<=n or not 1<=b<=n:raise ValueError('Coordenadas fora da sequência.')
            if a>b and self.document.record.annotations.get('topology')!='circular':raise ValueError('Início maior que fim requer molécula circular.')
            self.select_parts([(a-1,n),(0,b)] if a>b else [(a-1,b)])
        except Exception as e:messagebox.showerror('Seleção',str(e),parent=self)
    def position(self,x,y):
        n=len(self.document.record);x=self.canvas.canvasx(x);y=self.canvas.canvasy(y)
        if self.circular():return int(((math.atan2(y-self.cy,x-self.cx)+math.pi/2)%(2*math.pi))/(2*math.pi)*n)%n
        return max(0,min(n-1,int((x-self.x0)/(self.x1-self.x0)*n)))
    def down(self,event):
        item=self.canvas.find_withtag('current')
        if item and item[0] in self.objects:
            parts,label=self.objects[item[0]]
            from feature_selection import between_features
            parts=between_features(self.app,self.document,parts,bool(event.state&1));self.select_parts(parts,'Intervalo entre seleções' if event.state&1 else label);self.drag_start=self.position(event.x,event.y);return
        self.app._feature_selection_anchor=None
        x=self.canvas.canvasx(event.x);y=self.canvas.canvasy(event.y)
        outside=abs(math.hypot(x-self.cx,y-self.cy)-self.radius)>25 if self.circular() else not (self.x0<=x<=self.x1 and abs(y-self.linear_y)<25)
        if outside:
            self.parts=[];self.drag_start=None;self.app.sequence_editor.selected_parts=[]
            self.app.sequence_editor.anchor=self.app.sequence_editor.cursor=0;self.redraw();return
        self.drag_start=self.position(event.x,event.y);self.select_parts([(self.drag_start,self.drag_start+1)])
    def drag(self,event):
        if self.drag_start is None:return
        pos=self.position(event.x,event.y);n=len(self.document.record)
        parts=[(self.drag_start,n),(0,pos+1)] if self.document.record.annotations.get('topology')=='circular' and self.circular() and pos<self.drag_start else [(min(pos,self.drag_start),max(pos,self.drag_start)+1)]
        self.select_parts(parts)
    def draw_bases(self):
        # The actual SequenceEditor is shared between the map and sequence tabs.
        if hasattr(self.app,'sequence_editor'):self.app.sequence_editor.schedule()
    def redraw(self):
        if not self.winfo_exists():return
        c=self.canvas;c.delete('all');self.objects={};n=len(self.document.record)
        if not n:return
        from map_shapes import unique_features
        annotations=unique_features([f for f in self.document.record.features if f.type!='source' and f.location])
        self.annotation_summary.config(text=f'Anotações {len(annotations)} · CDS {sum(f.type=="CDS" for f in annotations)} · Clique em uma barra ou rótulo para selecionar as bases.')
        width=max(680,c.winfo_width())*self.zoom;height=max(160,c.winfo_height())*self.zoom;c.config(scrollregion=(0,0,width,height))
        self.cx,self.cy=width/2,height/2;self.radius=min(width*.23,height*.30);self.x0,self.x1=65,width-65
        baseline=height*.68;self.linear_y=baseline;labels=[];linear_lanes=[]
        circular=self.circular()
        if circular:
            r=self.radius;c.create_oval(self.cx-r,self.cy-r,self.cx+r,self.cy+r,outline='#e9e4a9',width=4);c.create_line(self.cx,self.cy-r-12,self.cx,self.cy-r+12,width=3)
            c.create_text(self.cx,self.cy-9,text=self.document.record.id[:38],font=('Segoe UI',max(10,round(10*self.zoom)),'bold'));c.create_text(self.cx,self.cy+14,text=f'{n:,} nt · circular',fill='#687182')
        else:
            c.create_line(self.x0,baseline,self.x1,baseline,fill='#e9e4a9',width=5);c.create_line(self.x0,baseline-24,self.x0,baseline+24,width=3)
            c.create_text(width/2,height-30,text=self.document.record.id+f' · {n:,} nt',font=('Segoe UI',max(10,round(10*self.zoom)),'bold'))
        from map_shapes import curved_arrow,lane_for
        lanes=[];primer_lanes=[]
        def band(parts,label,color,lane=0,strand=1,primer=False):
            if not parts:return
            largest=max(parts,key=lambda p:p[1]-p[0])
            for a,b in parts:
                if circular:
                    r=self.radius+lane*20*self.zoom
                    if not label:
                        item=c.create_arc(self.cx-r,self.cy-r,self.cx+r,self.cy+r,start=90-a/n*360,extent=-min(359.99,(b-a)/n*360),style='arc',outline=color,width=2*self.zoom);arrow=item
                    else:
                        points=curved_arrow(self.cx,self.cy,r,a/n*2*math.pi-math.pi/2,b/n*2*math.pi-math.pi/2,(5 if primer else 12)*self.zoom,strand)
                        item=c.create_polygon(*points,fill=color,outline='#5e6870',width=.6*self.zoom);arrow=item
                    angle=(a+b)/2/n*2*math.pi-math.pi/2;x,y=self.cx+r*math.cos(angle),self.cy+r*math.sin(angle)
                else:
                    left=self.x0+a/n*(self.x1-self.x0);right=max(left+2,self.x0+b/n*(self.x1-self.x0));y=baseline+lane*24*self.zoom;x=(left+right)/2;head=min(12*self.zoom,(right-left)/2)
                    if primer:item=c.create_line(left,y,right,y,fill=color,width=4,arrow='first' if strand==-1 else 'last');arrow=item
                    else:
                        points=[left,y-8*self.zoom,right-head,y-8*self.zoom,right,y,right-head,y+8*self.zoom,left,y+8*self.zoom] if strand==1 else [right,y-8*self.zoom,left+head,y-8*self.zoom,left,y,left+head,y+8*self.zoom,right,y+8*self.zoom]
                        item=c.create_polygon(*points,fill=color,outline='#b88668');arrow=item
                if label:
                    self.objects[item]=(parts,label);self.objects[arrow]=(parts,label)
                    if (a,b)==largest:labels.append((x,y,label,'#2169b6' if primer else '#323d48',parts))
        colors=['#f39a72','#58bc98','#9485cc','#e6b653','#6baac9','#ca80a8']
        for fi,f in enumerate(annotations if self.features.get() else []):
            parts=[(int(p.start),int(p.end)) for p in f.location.parts];isprimer=f.type=='primer_bind'
            lane=lane_for(parts,lanes)
            band(parts,feature_name(f),'#2d79bf' if isprimer else colors[fi%len(colors)],lane,f.location.strand or 1,isprimer)
        if self.motifs.get() and getattr(self.document,'_motif_sequence',None)==str(self.document.record.seq):
            hits=getattr(self.document,'_motif_hits',[])
            hits=[h for h in hits if not any(f.type=='primer_bind' and f.location.strand==h['strand'] and sorted((int(p.start),int(p.end)) for p in f.location.parts)==sorted(hit_parts(h,n)) and f.qualifiers.get('sequence')==[h['primer']] for f in annotations)]
            for i,h in enumerate(hits[:64]):band(hit_parts(h,n),f'{h["name"]} ({h["similarity"]:.1f}%)','#2d79bf',lane_for(hit_parts(h,n),lanes),h['strand'],True)
            if len(hits)>64:c.create_text(8,12,anchor='w',text='Exibindo 64 iniciadores; selecione outros na lista de resultados.',fill='#687182')
        key=(str(self.document.record.seq),self.enzymes.get(),self.document.record.annotations.get('topology'))
        if self.sites.get() and self.enzymes.get():
            try:
                from biology import digest
                if getattr(self,'digest_key',None)!=key:self.digest_data=digest(key[0],key[1],key[2]=='circular');self.digest_key=key
                self.document._restriction_sites=self.digest_data['sites'];self.document._restriction_sequence=key[0];count=0
                for site in self.digest_data['sites']:
                    for cut in site['cuts']:
                        if count>=48:break
                        pos=(cut-1)%n if self.document.record.annotations.get('topology')=='circular' else cut-1
                        if not 0<=pos<n:continue
                        if circular:
                            angle=pos/n*2*math.pi-math.pi/2;co,si=math.cos(angle),math.sin(angle);x,y=self.cx+self.radius*co,self.cy+self.radius*si
                            c.create_line(x-7*co,y-7*si,x+7*co,y+7*si,fill='#367cba',width=2)
                        else:
                            x=self.x0+pos/n*(self.x1-self.x0);y=baseline;c.create_line(x,y-13,x,y+13,fill='#367cba',width=2)
                        labels.append((x,y,f'{site["enzyme"]} ({pos+1})','#bd483b',[(pos,min(n,pos+1))]));count+=1
            except Exception as e:self.info.set(str(e))
        else:self.document._restriction_sites=[]
        # Leaders and collision spacing keep dense primer/cut labels separate.
        if circular:
            for side in (-1,1):
                group=sorted([x for x in labels if (x[0]>=self.cx)==(side==1)],key=lambda x:x[1]);last=20
                for x,y,label,color,parts in group:
                    ly=max(last,y);last=ly+17*self.zoom;lx=self.cx+side*(self.radius+50*self.zoom)
                    line=c.create_line(x,y,lx-side*6,ly,fill=color,width=1);text=c.create_text(lx,ly,text=label[:55],anchor='w' if side==1 else 'e',font=('Segoe UI',max(8,round(8*self.zoom))),fill=color)
                    self.objects[text]=self.objects[line]=(parts,label)
        else:
            ends=[]
            for x,y,label,color,parts in sorted(labels,key=lambda a:a[0]):
                tw=min(310,max(50,len(label)*6*self.zoom));lx=max(tw/2+8,min(width-tw/2-8,x));level=next((i for i,end in enumerate(ends) if end<lx-tw/2-10),len(ends))
                if level==len(ends):ends.append(lx+tw/2)
                else:ends[level]=lx+tw/2
                ly=baseline-45*self.zoom-level*20*self.zoom;line=c.create_line(x,y,lx,ly+8,fill=color,width=1);text=c.create_text(lx,ly,text=label[:55],font=('Segoe UI',max(8,round(8*self.zoom))),fill=color)
                self.objects[text]=self.objects[line]=(parts,label)
        if self.parts:band(self.parts,'','#f2a11b',0)
        bounds=c.bbox('all')
        if bounds:c.configure(scrollregion=(min(0,bounds[0]-15),min(0,bounds[1]-15),max(width,bounds[2]+15),max(height,bounds[3]+15)))
        self.app.sequence_editor.schedule()
    def selected_sequence(self):return ''.join(str(self.document.record.seq[a:b]) for a,b in self.parts)
    def copy(self):
        if self.parts:self.clipboard_clear();self.clipboard_append(self.selected_sequence())
    def oligo(self):
        from oligo_ui import OligoWindow
        text=self.selected_sequence()
        if not 4<=len(text)<=120:messagebox.showinfo('Oligo','Selecione de 4 a 120 bases.',parent=self);return
        OligoWindow(self.app,initial=dict(name=self.document.record.id+'_oligo',sequence=text,note='Seleção do mapa; oligo na orientação exibida 5′→3′.'))
