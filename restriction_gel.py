# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
from appearance import Canvas
"""Multiple complete digests in one qualitative, labelled gel."""
import tkinter as tk
from tkinter import ttk,messagebox,filedialog
import math,threading,queue,csv
from collections import Counter
from biology import digest
from enzyme_picker import EnzymeSelection

def restriction_dialog(app):
    available=[d for d in app.docs if not d.analysis]
    if not available:app.error('Importe pelo menos uma sequência para digerir.');return
    chosen={d.uid for d in app.selected_documents() if not d.analysis}
    win=tk.Toplevel(app);win.title('Restrição · digestões e gel virtual');win.geometry('1100x700')
    names=tk.StringVar(value='EcoRI, BamHI, HindIII');separate=tk.BooleanVar(value=False)
    top=ttk.Frame(win,padding=6);top.pack(fill='x');EnzymeSelection(top,names).pack(fill='x')
    sequence_summary=tk.StringVar(value=f'{len(chosen)} sequência(s) selecionada(s)')
    seqbar=ttk.Frame(top);seqbar.pack(fill='x',pady=3)
    def pick_sequences():
        picker=tk.Toplevel(win);picker.title('Sequências para digestão');picker.geometry('600x430');picker.transient(win)
        ttk.Label(picker,text='Selecione sequências de qualquer pasta (Ctrl/Shift).',padding=8).pack(anchor='w')
        listing=ttk.Treeview(picker,columns=('name','folder','length'),show='headings',selectmode='extended')
        for c,label in [('name','Sequência'),('folder','Pasta'),('length','nt')]:listing.heading(c,text=label);listing.column(c,width=180 if c!='length' else 70)
        scroll=ttk.Scrollbar(picker,command=listing.yview);scroll.pack(side='right',fill='y');listing.configure(yscrollcommand=scroll.set);listing.pack(fill='both',expand=True,padx=8)
        for d in app.docs:
            if not d.analysis:
                listing.insert('','end',iid=d.uid,values=(d.record.id,d.folder,len(d.record)))
                if d.uid in chosen:listing.selection_add(d.uid)
        def apply():
            chosen.clear();chosen.update(listing.selection());sequence_summary.set(f'{len(chosen)} sequência(s) selecionada(s)');picker.destroy()
        ttk.Button(picker,text='Usar selecionadas',command=apply).pack(pady=8)
    ttk.Button(seqbar,text='Selecionar sequências…',command=pick_sequences).pack(side='left');ttk.Label(seqbar,textvariable=sequence_summary).pack(side='left',padx=8)
    ttk.Checkbutton(top,text='Uma digestão por enzima (desmarcado: enzimas combinadas)',variable=separate).pack(anchor='w')
    ttk.Label(top,text='Escolha sequências e enzimas; adicione outras digestões ao mesmo gel.').pack(anchor='w')
    pane=ttk.Panedwindow(win,orient='horizontal');pane.pack(fill='both',expand=True)
    left=ttk.Frame(pane);right=ttk.Frame(pane);pane.add(left,weight=1);pane.add(right,weight=4)
    tree=ttk.Treeview(left,columns=('size',),show='tree headings');tree.heading('#0',text='Digestões / fragmentos');tree.heading('size',text='bp');tree.column('size',width=65);tree.column('#0',width=220);ys=ttk.Scrollbar(left,command=tree.yview);ys.pack(side='right',fill='y');tree.configure(yscrollcommand=ys.set);tree.pack(fill='both',expand=True)
    canvas=tk.Canvas(right,bg='#454951',highlightthickness=0);canvas._appearance_custom=True;sy=ttk.Scrollbar(right,command=canvas.yview);sy.pack(side='right',fill='y');sx=ttk.Scrollbar(right,orient='horizontal',command=canvas.xview);sx.pack(side='bottom',fill='x');canvas.configure(yscrollcommand=sy.set,xscrollcommand=sx.set);canvas.pack(fill='both',expand=True)
    status=tk.StringVar(value='Gel qualitativo: não simula tempo, voltagem, metilação ou digestão parcial.');ttk.Label(win,textvariable=status,padding=5).pack(fill='x')
    progress=ttk.Progressbar(win,mode='indeterminate');progress.pack(fill='x',padx=8)
    lanes=[];events=queue.Queue();state={'busy':False}
    def draw(event=None):
        canvas.delete('all');ladder=[10000,5000,3000,2000,1500,1000,750,500,300,200,100]
        sizes=ladder+[b for _,_,r in lanes for b in r['fragments'] if b>0];lo=math.log10(min(sizes)*.8);hi=math.log10(max(sizes)*1.3)
        height=max(480,canvas.winfo_height());width=max(canvas.winfo_width(),100+230*(len(lanes)+1));canvas.configure(scrollregion=(0,0,width,height))
        def y(size):return 65+(hi-math.log10(size))/(hi-lo)*(height-105)
        for i,(name,enz,r) in enumerate([('Marcador','',{'fragments':ladder,'uncut_circular':False})]+lanes):
            x=75+i*230;canvas.create_text(x+20,20,text=name[:28],fill='white',width=180,font=('Segoe UI',9,'bold'));canvas.create_text(x+20,43,text=enz,fill='#cee4ed',width=190,font=('Segoe UI',8))
            if r['uncut_circular']:canvas.create_text(x+20,110,text='Circular não cortado\nMobilidade não simulada',fill='white');continue
            bands=sorted(Counter(r['fragments']).items(),reverse=True);positions=[];previous=65
            for size,count in bands:
                actual=y(size);label=max(actual,previous+16);positions.append([size,count,actual,label]);previous=label
            if positions and positions[-1][3]>height-20:
                shift=positions[-1][3]-(height-20)
                for item in positions:item[3]-=shift
            for size,count,actual,label in positions:
                canvas.create_line(x-20,actual,x+35,actual,fill='#adf4cf' if i else 'white',width=3)
                canvas.create_line(x+54,label,x+38,actual,arrow='last',fill='#e2e8ef')
                canvas.create_text(x+58,label,text=f'{size} bp'+(f' ×{count}' if count>1 else ''),fill='white',anchor='w',font=('Segoe UI',8))
    def add():
        if state['busy']:return
        selected=[d for d in app.docs if d.uid in chosen and not d.analysis]
        if not selected:messagebox.showinfo('Digestão','Escolha pelo menos uma sequência em Selecionar sequências…',parent=win);return
        snapshots=[(d.record.id,str(d.record.seq),d.record.annotations.get('topology')=='circular') for d in selected]
        enzymes=names.get();individual=separate.get();state['busy']=True;progress.start(20);status.set('Calculando digestões…')
        def worker():
            try:
                sets=[x.strip() for x in enzymes.split(',') if x.strip()] if individual else [enzymes]
                if not sets:raise ValueError('Selecione pelo menos uma enzima.')
                events.put(('done',[(name,e,digest(seq,e,circular)) for name,seq,circular in snapshots for e in sets]))
            except Exception as e:events.put(('error',str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def poll():
        try:
            kind,value=events.get_nowait();state['busy']=False;progress.stop()
            if kind=='error':status.set(value);messagebox.showerror('Digestão',value,parent=win)
            else:
                lanes.extend(value);tree.delete(*tree.get_children())
                for i,(name,e,r) in enumerate(lanes):
                    node=tree.insert('','end',text=f'{i+1}. {name} · {e}',values=(r['length'],))
                    for b in r['fragments']:tree.insert(node,'end',text='Fragmento',values=(b,))
                draw();status.set(f'{len(lanes)} digestões no gel · tamanhos em bp · bandas coincidentes indicam multiplicidade.')
        except queue.Empty:pass
        if win.winfo_exists():win.after(80,poll)
    def clear():
        if state['busy']:return
        lanes.clear();tree.delete(*tree.get_children());draw()
    def export():
        path=filedialog.asksaveasfilename(parent=win,defaultextension='.csv')
        if path:
            with open(path,'w',newline='',encoding='utf-8-sig') as f:
                writer=csv.writer(f);writer.writerow(['Amostra','Enzimas','Fragmento bp','Circular não cortado'])
                for name,e,r in lanes:
                    for b in r['fragments']:writer.writerow([name,e,b,r['uncut_circular']])
    bar=ttk.Frame(win,padding=6);bar.pack(fill='x');ttk.Button(bar,text='Adicionar digestões ao gel',command=add).pack(side='left');ttk.Button(bar,text='Limpar gel',command=clear).pack(side='left',padx=4);ttk.Button(bar,text='Exportar fragmentos CSV…',command=export).pack(side='left')
    canvas.bind('<Configure>',draw);canvas.bind('<MouseWheel>',lambda e:canvas.yview_scroll(-1 if e.delta>0 else 1,'units'));poll();draw()
