# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Read-only recovery discovery and non-destructive activation of validated copies."""
import json,sqlite3,zlib,uuid,shutil
from pathlib import Path

def default_path():
    import os
    return Path(os.environ.get('MANTICORA_LIBRARY_DB') or Path(os.environ.get('LOCALAPPDATA',Path.home()))/'MantiCora'/'library.sqlite3')

def selected_path(path):
    path=Path(path);seen=set()
    while path.with_suffix('.recovery.json').exists():
        resolved=path.resolve()
        if resolved in seen:raise ValueError('Referência circular entre bibliotecas recuperadas.')
        seen.add(resolved);pointer=path.with_suffix('.recovery.json')
        info=json.loads(pointer.read_text(encoding='utf-8'));target=path.parent/info['file']
        if target.parent.resolve()!=path.parent.resolve() or not target.is_file():raise ValueError('Biblioteca recuperada indicada não está disponível: '+str(target))
        path=target
    return path

def validate(data):
    from library_store import unpack
    if data.get('format')!='SeqStudio-1' or not isinstance(data.get('documents'),list):raise ValueError('Formato de projeto inválido.')
    docs,folders=unpack(data)
    ids=[d.uid for d in docs]
    if len(set(ids))!=len(ids):raise ValueError('Identificadores duplicados no backup.')
    return docs,folders

def candidates(path):
    path=Path(path);entries=[];errors=[]
    paths=list(dict.fromkeys([path,*sorted(path.parent.glob('before_update_*.sqlite3'),key=lambda p:p.stat().st_mtime,reverse=True)]))
    for file in paths:
        try:
            with sqlite3.connect(file.resolve().as_uri()+'?mode=ro',uri=True) as db:
                rows=[]
                if file!=path:
                    rows+=[('Biblioteca da cópia',rev,payload) for rev,payload in db.execute('SELECT revision,payload FROM library WHERE id=1')]
                rows += [(date,rev,payload) for date,rev,payload in db.execute('SELECT created,revision,payload FROM backups ORDER BY id DESC')]
                for date,rev,payload in rows:
                    try:
                        data=json.loads(zlib.decompress(payload));docs,_=validate(data)
                        entries.append(dict(file=str(file),date=date,revision=rev,count=len(docs),payload=payload))
                    except Exception as e:errors.append(str(file)+': '+str(e))
        except Exception as e:errors.append(str(file)+': '+str(e))
    return entries,errors

def activate(original,data,protein=None,oligos=None):
    from library_store import LibraryStore
    docs,folders=validate(data);original=Path(original);token=uuid.uuid4().hex[:12]
    preserve=original.parent/('recovery_original_'+token);preserve.mkdir()
    for suffix in ('','-wal','-shm'):
        src=Path(str(original)+suffix)
        if src.exists():shutil.copy2(src,preserve/src.name)
    recovered=original.parent/('library_recovered_'+token+'.sqlite3');store=LibraryStore(recovered)
    pointer=original.with_suffix('.recovery.json');probe=pointer.with_suffix('.probe');probe.write_text('test',encoding='utf-8');probe.unlink()
    store.save(docs,folders,data.get('oligos'),data.get('oligo_folders'),proteins=data.get('proteins'))
    previous=None
    if protein is not None and oligos is not None:
        from unified_recovery import restore
        from core import project_data
        pd,pf=protein.load()
        previous=dict(data,proteins=project_data(pd,pf),oligos=oligos.all(),oligo_folders=oligos.folders())
        restore(store,protein,oligos,data)
    check=LibraryStore(recovered);check.load()
    pointer=original.with_suffix('.recovery.json')
    try:
        tmp=pointer.with_suffix('.tmp');tmp.write_text(json.dumps({'file':recovered.name,'original':str(original),'preserved':str(preserve)},indent=2),encoding='utf-8');tmp.replace(pointer)
    except Exception:
        if previous is not None:restore(store,protein,oligos,previous)
        raise
    return check,docs,folders,preserve

def show_recovery(app,path,error):
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    import threading,queue
    win=tk.Toplevel(app);win.title('Recuperar biblioteca');win.geometry('780x430');win.transient(app)
    ttk.Label(win,text='A biblioteca não pôde ser aberta. A recuperação cria um novo banco e preserva o original.\nBancos presentes no backup serão restaurados juntos. Bancos ausentes em backups antigos serão mantidos.',padding=10,wraplength=740).pack(fill='x')
    ttk.Label(win,text='Motivo: '+str(error)[:260],padding=(10,0),wraplength=740).pack(fill='x')
    status=tk.StringVar(value='Procurando e verificando backups…');ttk.Label(win,textvariable=status,padding=6).pack(fill='x')
    tree=ttk.Treeview(win,columns=('date','rev','count','file'),show='headings',selectmode='browse')
    for k,label in [('date','Data / origem'),('rev','Revisão'),('count','Documentos'),('file','Arquivo')]:tree.heading(k,text=label);tree.column(k,width=170 if k in ('date','file') else 85)
    scroll=ttk.Scrollbar(win,command=tree.yview);scroll.pack(side='right',fill='y');tree.configure(yscrollcommand=scroll.set);tree.pack(fill='both',expand=True,padx=8)
    events=queue.Queue();items=[];progress=ttk.Progressbar(win,mode='indeterminate');progress.pack(fill='x',padx=8,pady=4);progress.start(20)
    def scan():
        try:events.put(('scan',candidates(path)))
        except Exception as e:events.put(('error',str(e)))
    def restore():
        if not tree.selection():return
        entry=items[int(tree.selection()[0])]
        if not messagebox.askyesno('Recuperar cópia',f'Abrir {entry["count"]} documentos desta versão?\nO original será preservado e uma nova biblioteca será criada.',parent=win):return
        from protein_library import bank
        from oligo_library import store_for
        protein=bank(app)[0];oligos=store_for(app)
        button.configure(state='disabled');progress.start(20);status.set('Preservando bancos e restaurando…')
        def work():
            try:events.put(('restored',activate(path,json.loads(zlib.decompress(entry['payload'])),protein,oligos)))
            except Exception as e:events.put(('error',str(e)))
        threading.Thread(target=work,daemon=True).start()
    def poll():
        try:
            kind,value=events.get_nowait();progress.stop()
            if kind=='scan':
                items.extend(value[0])
                for i,e in enumerate(items):tree.insert('','end',iid=str(i),values=(e['date'],e['revision'],e['count'],Path(e['file']).name))
                status.set(f'{len(items)} versões válidas. Selecione uma para recuperar.' if items else 'Nenhum backup válido encontrado. O banco original permanece preservado.')
                if items:tree.selection_set('0');button.configure(state='normal')
            elif kind=='restored':
                from protein_library import bank
                protein=bank(app)[0];pd,pf=protein.load();app.protein_bank=(protein,pd,pf)
                store,docs,folders,preserved=value;app.library_store=store;app.docs=docs;app.folders=folders;app._autosave_failed=False
                from library_store import fingerprint
                app._saved_fingerprint=fingerprint(app);app.save_status.set('Salvo · biblioteca recuperada');app.current=None;app.build_folders(collapse=True);app.refresh();app.after(1000,app.autosave_poll);win.destroy()
                messagebox.showinfo('Biblioteca recuperada','Banco ativo: '+str(store.path)+'\nOriginal preservado em: '+str(preserved),parent=app);return
            else:status.set(value);messagebox.showerror('Recuperação não concluída',value,parent=win);button.configure(state='normal' if items else 'disabled')
        except queue.Empty:pass
        if win.winfo_exists():win.after(100,poll)
    button=ttk.Button(win,text='Recuperar versão selecionada…',command=restore,state='disabled');button.pack(pady=8)
    threading.Thread(target=scan,daemon=True).start();poll();return win
