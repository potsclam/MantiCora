# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Preview and asynchronous conversion of a Vector NTI backup."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import threading,queue,uuid,json,copy
from pathlib import Path
from vector_import import scan,prepare
from core import save_project
from app_paths import DATA_ROOT as ROOT
from oligo_library import store_for,refresh_library

def install_converted(app,docs,proteins,rows,folder):
    """Keep the converted safety copies; compensate earlier writes on failure."""
    from protein_library import bank
    protein_store,old_proteins,protein_folders=bank(app)
    store=store_for(app);before=list(app.docs);folders=set(app.folders);inserted=[];main_changed=False
    if not app.save_library():raise RuntimeError('Não foi possível salvar a biblioteca atual. Cópia convertida: '+str(folder))
    try:
        with store.connect() as db:
            for r in rows:
                db.execute('INSERT INTO oligos(id,name,sequence,note,folder) VALUES(?,?,?,?,?)',tuple(r[k] for k in ['id','name','sequence','note','folder']));inserted.append(r['id'])
        app.docs.extend(docs);app.folders.update(d.folder for d in docs);main_changed=True
        if not app.save_library():raise RuntimeError('Não foi possível salvar as sequências importadas.')
        if proteins:
            new_proteins=old_proteins+proteins;new_folders=protein_folders|{d.folder for d in proteins}
            protein_store.save(new_proteins,new_folders)
            old_proteins[:]=new_proteins;protein_folders.update(new_folders)
    except Exception as error:
        app.docs=before;app.folders=folders
        if inserted:store.delete(inserted,to_trash=False)
        restored=app.save_library() if main_changed else True
        raise RuntimeError(str(error)+'\n'+('Importação revertida.' if restored else 'Falha também ao restaurar a biblioteca; revise as cópias de segurança.')+'\nCópia convertida: '+str(folder)) from error

def open_import(app):
    if app.busy:messagebox.showinfo('Importação','Aguarde a operação em andamento.',parent=app);return
    path=filedialog.askdirectory(parent=app,title='Selecione a pasta de backup do Vector NTI')
    if not path:return
    win=tk.Toplevel(app);win.title('Importar biblioteca do Vector NTI');win.geometry('760x590');win.transient(app)
    status=tk.StringVar(value='Lendo backup…');ttk.Label(win,textvariable=status,padding=10,wraplength=730).pack(fill='x')
    progress=ttk.Progressbar(win,mode='indeterminate');progress.pack(fill='x',padx=10,pady=3);progress.start(25)
    tree=ttk.Treeview(win,columns=('type','count'),show='tree headings',selectmode='extended');tree.heading('#0',text='Coleção');tree.heading('type',text='Conteúdo');tree.heading('count',text='Registros');tree.column('type',width=100);tree.column('count',width=75);tree.pack(fill='both',expand=True,padx=10)
    ttk.Label(win,text='Selecione as coleções (Ctrl/Shift). Um registro em várias coleções gera cópias independentes em cada pasta.\nProteínas entram no banco separado de proteínas. Análises antigas não são importadas. Tipos de anotação desconhecidos exigem revisão.',wraplength=730,padding=8).pack(fill='x')
    skip=tk.BooleanVar(value=True);ttk.Checkbutton(win,text='Ignorar registros com mesmo nome, sequência e pasta; nunca sobrescrever existentes',variable=skip).pack(anchor='w',padx=10)
    footer=ttk.Frame(win,padding=10);footer.pack(fill='x');events=queue.Queue();state={'busy':True,'data':None,'keys':{}}
    def close():
        if state['busy']:status.set('Aguarde a leitura/conversão terminar para fechar.');return
        win.destroy()
    win.protocol('WM_DELETE_WINDOW',close)
    def worker():
        try:events.put(('scan',scan(path,lambda x:events.put(('status',x)))))
        except Exception as e:events.put(('error',str(e)))
    def convert():
        selected={state['keys'][i] for i in tree.selection()}
        if not selected:return
        progress.start(25);state['busy']=True;button.configure(state='disabled');app.busy=True
        from protein_library import bank
        protein_store,existing_proteins,protein_folders=bank(app)
        existing=list(app.docs)+list(existing_proteins);oligos=store_for(app).all();ignore=skip.get();status.set('Convertendo e salvando cópia de segurança da importação…')
        def work():
            try:
                docs,rows,report=prepare(state['data'],selected,existing_docs=existing,existing_oligos=oligos,skip=ignore)
                folder=ROOT/'imports'/('vector_'+uuid.uuid4().hex[:12]);folder.mkdir(parents=True)
                proteins=[d for d in docs if d.record.annotations.get('molecule_type')=='protein'];docs=[d for d in docs if d.record.annotations.get('molecule_type')!='protein']
                save_project(proteins,folder/'proteinas.seqstudio.json')
                from Bio import SeqIO
                SeqIO.write([d.record for d in proteins],folder/'proteinas.faa','fasta')
                save_project(docs,folder/'sequencias.seqstudio.json');(folder/'oligos.json').write_text(json.dumps({'oligos':rows},ensure_ascii=False,indent=2),encoding='utf-8');(folder/'relatorio.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
                from collections import defaultdict
                import re,hashlib
                grouped=defaultdict(list)
                for d in docs+proteins:grouped[d.folder].append(d)
                for name,items in grouped.items():
                    safe=re.sub(r'[^\w .-]','_',name)[-100:]+'_'+hashlib.sha256(name.encode()).hexdigest()[:8]
                    target=folder/'por_pasta'/safe;target.mkdir(parents=True,exist_ok=True);save_project(items,target/('proteinas.seqstudio.json' if items[0].record.annotations.get('molecule_type')=='protein' else 'sequencias.seqstudio.json'))
                events.put(('ready',(docs,proteins,rows,report,folder)))
            except Exception as e:events.put(('error',str(e)))
        threading.Thread(target=work,daemon=True).start()
    button=ttk.Button(footer,text='Importar coleções selecionadas',command=convert,state='disabled');button.pack(side='right');ttk.Button(footer,text='Fechar',command=close).pack(side='left')
    def poll():
        try:
            while True:
                kind,value=events.get_nowait()
                if kind=='status':status.set(value)
                elif kind=='scan':
                    state['data']=value;state['busy']=False
                    counts={}
                    for item in value['items']:
                        for g in item['collections']:counts[(item['kind'],g)]=counts.get((item['kind'],g),0)+1
                    for i,(key,count) in enumerate(sorted(counts.items())):
                        node=str(i);state['keys'][node]=key;tree.insert('','end',iid=node,text=key[1],values=({'sequence':'Sequências','protein':'Proteínas','oligo':'Oligos'}[key[0]],count))
                    tree.selection_set(tree.get_children());button.configure(state='normal');status.set(f'{len(value["items"])} registros legíveis · {len(value["issues"])} problemas de leitura · {value["proteins_read"]} proteínas disponíveis. Revise as coleções e clique em Importar.')
                elif kind=='ready':
                    docs,proteins,rows,report,folder=value
                    install_converted(app,docs,proteins,rows,folder)
                    app.library_dirty=True;app.active_folder=None;app.build_folders(collapse=True);app.refresh();refresh_library(app);state['busy']=False;app.busy=False
                    status.set(f'Importados: {len(docs)} sequências, {len(proteins)} proteínas e {len(rows)} oligos. Duplicatas ignoradas: {report["duplicates_skipped"]}. Avisos: {len(report["issues"])}. Relatório e cópias: {folder}')
                    button.configure(state='disabled');messagebox.showinfo('Importação concluída',status.get(),parent=win)
                elif kind=='error':
                    state['busy']=False;app.busy=False;status.set(value);messagebox.showerror('Vector NTI',value,parent=win)
        except queue.Empty:pass
        except Exception as e:
            state['busy']=False;app.busy=False;status.set(str(e));messagebox.showerror('Vector NTI',str(e),parent=win)
        if win.winfo_exists():
            if not state['busy']:progress.stop()
            win.after(100,poll)
    threading.Thread(target=worker,daemon=True).start();poll()
