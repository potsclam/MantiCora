# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Small persistent conveniences shared by native dialogs."""
import tkinter as tk
from tkinter import ttk,simpledialog,messagebox
from pathlib import Path
import json,copy,difflib,threading,queue

def owner(app):return getattr(app,'owner',app)
def settings(app):
    app=owner(app)
    if not hasattr(app,'_preferences'):
        store=getattr(app,'library_store',None);app._preferences={}
        if store:
            p=store.path.parent/'preferences.json'
            if p.exists():
                try:app._preferences=json.loads(p.read_text(encoding='utf-8'))
                except Exception:pass
    return app._preferences

def save_settings(app):
    app=owner(app);store=getattr(app,'library_store',None)
    if store:
        p=store.path.parent/'preferences.json';tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(settings(app),ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(p)

def favorites(parent,app,kind,variables):
    frame=ttk.Frame(parent,padding=(6,2));frame.pack(fill='x');selected=tk.StringVar();profiles=settings(app).setdefault('favorites',{}).setdefault(kind,{})
    ttk.Label(frame,text='Favoritos').pack(side='left');box=ttk.Combobox(frame,textvariable=selected,values=sorted(profiles),width=20,state='readonly');box.pack(side='left',padx=4)
    def load():
        for key,value in profiles.get(selected.get(),{}).items():
            if key in variables:variables[key].set(value)
    def save():
        name=simpledialog.askstring('Salvar favorito','Nome destas configurações:',parent=parent)
        if name:
            try:profiles[name]={k:v.get() for k,v in variables.items()};save_settings(app);box.configure(values=sorted(profiles));selected.set(name)
            except Exception as e:messagebox.showerror('Favoritos',str(e),parent=parent)
    ttk.Button(frame,text='Aplicar',command=load).pack(side='left');ttk.Button(frame,text='Salvar…',command=save).pack(side='left',padx=3)

def search_library(app):
    win=tk.Toplevel(app);win.title('Buscar na biblioteca');win.geometry('850x440');query=tk.StringVar();entry=ttk.Entry(win,textvariable=query);entry.pack(fill='x',padx=8,pady=6);entry.focus_set()
    tree=ttk.Treeview(win,columns=('kind','folder'),show='tree headings');tree.heading('#0',text='Nome');tree.heading('kind',text='Tipo');tree.heading('folder',text='Pasta');tree.pack(fill='both',expand=True);matches={}
    def run(*args):
        tree.delete(*tree.get_children());matches.clear();q=query.get().strip().casefold()
        if not q:return
        for d in app.docs:
            hay=' '.join([d.record.id,d.record.description,str(d.record.seq),d.folder,json.dumps([f.qualifiers for f in d.record.features],ensure_ascii=False,default=str)])
            if q in hay.casefold():
                node='seq:'+d.uid;matches[node]=d;tree.insert('','end',iid=node,text=d.record.id,values=('Sequência',d.folder))
        from oligo_library import store_for
        for r in store_for(app).all():
            if q in ' '.join([r['name'],r['sequence'],r['note']]).casefold():
                node='oligo:'+r['id'];matches[node]=r;tree.insert('','end',iid=node,text=r['name'],values=('Oligo',r['folder']))
    def open_item(e=None):
        if not tree.selection():return
        key=tree.selection()[0];value=matches[key]
        if key.startswith('seq:'):app.current=app.docs.index(value);app.open_sequence_window()
        else:
            from oligo_library import OligoEdit
            OligoEdit(app,value)
    entry.bind('<Return>',run);ttk.Button(win,text='Buscar nome, anotação, gene ou trecho de sequência',command=run).pack(pady=4);tree.bind('<Double-1>',open_item)

def batch_rename(app):
    docs=app.selected_documents()
    if not docs:return
    template=simpledialog.askstring('Renomear em lote','Padrão: use {name} para o nome atual e {n} para o número.\nExemplo: Amostra_{n}_{name}',initialvalue='{name}_{n}',parent=app)
    if template is None:return
    try:
        names=[template.format(name=d.record.id,n=i+1).strip() for i,d in enumerate(docs)]
        if any(not x or any(c in x for c in '\r\n\t') for x in names) or len(set(names))!=len(names):raise ValueError('Os novos nomes devem ser válidos e diferentes.')
    except Exception as e:app.error(e);return
    if not messagebox.askyesno('Aplicar nomes?', '\n'.join(names[:10])+f'\nTotal: {len(names)} documentos.',parent=app):return
    for d,name in zip(docs,names):d.checkpoint('Renomeado em lote: '+d.record.id+' → '+name);d.record.id=name
    app.refresh();app.build_folders()

def compare_versions(app):
    d=app.docs[app.current] if app.current is not None else None
    if not d or app.library_store is None:return
    win=tk.Toplevel(app);win.title('Comparar versões — '+d.record.id);win.geometry('850x520');versions={}
    if d.undo_stack:versions['Antes das edições nesta sessão']=str(d.undo_stack[0][0].seq)
    for key,date,rev in app.library_store.snapshots():
        data=app.library_store.snapshot(key)
        item=next((x for x in data['documents'] if x['uid']==d.uid),None)
        if item:
            from library_store import unpack
            versions[date[:19]+' · revisão '+str(rev)]=str(unpack({'documents':[item]})[0][0].record.seq)
    choice=tk.StringVar();box=ttk.Combobox(win,textvariable=choice,values=list(versions),state='readonly',width=65);box.pack(fill='x',padx=8,pady=6)
    text=tk.Text(win,wrap='none',font=('Consolas',9));text.pack(fill='both',expand=True)
    from compact_ui import bind_wheel
    sy=ttk.Scrollbar(win,command=text.yview);sy.pack(side='right',fill='y');text.configure(yscrollcommand=sy.set)
    def run():
        old=versions.get(choice.get())
        if old is None:return
        current=str(d.record.seq);events=queue.Queue();text.delete('1.0','end');text.insert('end','Comparando…')
        def worker():
            changes=[]
            for op,a,b,c,e in difflib.SequenceMatcher(None,old,current,autojunk=False).get_opcodes():
                if op!='equal':changes.append(f'{op}: antiga [{a+1}:{b}] → atual [{c+1}:{e}]\n− {old[a:b]}\n+ {current[c:e]}\n')
            events.put('\n'.join(changes) or 'Sequências idênticas.')
        def poll():
            if not win.winfo_exists():return
            try:result=events.get_nowait()
            except queue.Empty:win.after(100,poll);return
            text.delete('1.0','end');text.insert('end',result)
        threading.Thread(target=worker,daemon=True).start();poll()
    ttk.Button(win,text='Comparar com a sequência atual',command=run).pack(pady=5)
    if versions:choice.set(next(iter(versions)))
    else:text.insert('end','Ainda não há uma versão anterior desta sequência. Os próximos backups permitirão comparar alterações.')

def editor_state(e):
    return dict(cell=e.cell,anchor=e.anchor,cursor=e.cursor,x=e.canvas.xview()[0],y=e.canvas.yview()[0],flags={k:getattr(e,k).get() for k in ['show_trace','show_quality','show_translation','show_features','show_complement','show_name','wrap','frame','genetic_code','color_mode']})
def apply_editor(e,state):
    e.cell=state.get('cell',17);e.anchor=state.get('anchor',0);e.cursor=state.get('cursor',0)
    for k,v in state.get('flags',{}).items():getattr(e,k).set(v)
    e.redraw();e.canvas.xview_moveto(state.get('x',0));e.canvas.yview_moveto(state.get('y',0));e.redraw()
def save_workspace(app):
    windows=[]
    for win in app.sequence_windows:
        if win.winfo_exists():windows.append(dict(uid=win.document.uid,geometry=win.geometry(),tab=win.document_tabs.index(win.document_tabs.select()),editor=editor_state(win.sequence_editor),map=dict(zoom=win.molecular_map.zoom,view=win.molecular_map.view.get(),enzymes=win.molecular_map.enzymes.get(),sites=win.molecular_map.sites.get())))
    settings(app)['workspace']={'folder':app.active_folder,'current':app.docs[app.current].uid if app.current is not None else None,'editor':editor_state(app.sequence_editor),'windows':windows,'linked':[dict(uid=w.document.uid,geometry=w.geometry(),cell=w.cell,group=w.group.get(),reference=w.reference.get(),x=w.canvas.xview()[0],y=w.canvas.yview()[0]) for w in app.linked_windows if w.winfo_exists()],'geometry':app.geometry()};save_settings(app)
def restore_workspace(app):
    state=settings(app).get('workspace',{});lookup={d.uid:i for i,d in enumerate(app.docs)}
    if state.get('geometry'):app.geometry(state['geometry'])
    if state.get('current') in lookup:
        app.active_folder=state.get('folder');app.current=lookup[state['current']];app.refresh(app.current);apply_editor(app.sequence_editor,state.get('editor',{}))
    for entry in state.get('windows',[]):
        if entry['uid'] not in lookup:continue
        from sequence_window import SequenceWindow
        win=SequenceWindow(app,app.docs[lookup[entry['uid']]]);app.sequence_windows.append(win);win.geometry(entry['geometry']);win.document_tabs.select(entry.get('tab',0));app.after(100,lambda w=win,s=entry:apply_editor(w.sequence_editor,s['editor']))
        m=entry.get('map',{});win.molecular_map.view.set(m.get('view','Automático'));win.molecular_map.enzymes.set(m.get('enzymes',''));win.molecular_map.sites.set(m.get('sites',False));win.molecular_map.set_zoom(m.get('zoom',1))
    for entry in state.get('linked',[]):
        if entry['uid'] not in lookup:continue
        win=app.open_linked_window(app.docs[lookup[entry['uid']]]);win.geometry(entry['geometry'])
        def restore_link(w=win,s=entry):
            w.group.set(min(s.get('group',0),len(w.states)-1));w.cell=s.get('cell',17);w.reference.set(s.get('reference','Consenso'));g=w.document.analysis['groups'][w.group.get()];w.group_name.set(g['name']);w.mode.set('Maioria' if g.get('consensus_mode','majority')=='majority' else 'IUPAC');w.draw();w.canvas.xview_moveto(s.get('x',0));w.canvas.yview_moveto(s.get('y',0));w.draw()
        app.after(100,restore_link)

def install_shortcuts(app):
    actions={'Importar':app.import_files,'Salvar':app.save_library,'Desfazer':app.undo,'Refazer':app.redo,'Buscar':lambda:search_library(app),'Abrir sequência':app.open_sequence_window}
    defaults={'Importar':'<Control-o>','Salvar':'<Control-s>','Desfazer':'<Control-z>','Refazer':'<Control-y>','Buscar':'<Control-f>','Abrir sequência':'<Control-e>'}
    bindings=settings(app).setdefault('shortcuts',defaults)
    for key in getattr(app,'_shortcut_bindings',[]):app.unbind(key)
    app._shortcut_bindings=[]
    for name,key in bindings.items():
        if name in actions:
            try:app.bind(key,lambda e,fn=actions[name]:(fn(),'break')[1]);app._shortcut_bindings.append(key)
            except tk.TclError:pass

def shortcut_dialog(app):
    win=tk.Toplevel(app);win.title('Atalhos de teclado');entries={}
    for i,(name,key) in enumerate(settings(app).get('shortcuts',{}).items()):
        ttk.Label(win,text=name).grid(row=i,column=0,padx=8,pady=4);v=tk.StringVar(value=key);entries[name]=v;ttk.Entry(win,textvariable=v,width=24).grid(row=i,column=1,padx=8)
    def save():
        data={k:v.get() for k,v in entries.items()}
        try:
            if len(set(data.values()))!=len(data):raise ValueError('Não repita atalhos.')
            for v in data.values():win.bind(v,lambda e:None);win.unbind(v)
            settings(app)['shortcuts']=data;save_settings(app);install_shortcuts(app);win.destroy()
        except Exception as e:messagebox.showerror('Atalhos',str(e),parent=win)
    ttk.Label(win,text='Exemplo: <Control-f> ou <Control-Shift-F>.').grid(row=len(entries),column=0,columnspan=2,pady=8)
    ttk.Button(win,text='Salvar',command=save).grid(row=len(entries)+1,column=1,pady=8)
