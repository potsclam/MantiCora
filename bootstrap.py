# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Native startup screen. Percentages count completed preparation stages."""
import sys,time,threading,queue,importlib,json,os
from pathlib import Path
import tkinter as tk
from tkinter import ttk,messagebox
from branding import ASSETS,set_app_identity,apply_icon

MODULES=[('numpy','Preparando cálculos numéricos'),('Bio.SeqIO','Preparando FASTA, GenBank e AB1'),('Bio.Restriction','Preparando enzimas de restrição'),('Bio.Sequencing.Ace','Preparando layouts de montagem'),('matplotlib.backends.backend_tkagg','Preparando gráficos'),('primer3','Carregando Primer3'),('core','Preparando edição e projetos'),('analysis','Preparando análises de identidade'),('sequence_editor','Preparando cromatogramas e tradução'),('analysis_windows','Preparando MAFFT e filogenia'),('linked_view','Preparando montagens vinculadas'),('trim_ui','Preparando corte de pontas'),('search_tools','Preparando BLAST e anotações'),('oligo_ui','Preparando banco de oligos e motivos'),('oligo_library','Preparando pastas de iniciadores'),('molecular_map','Preparando mapas moleculares'),('primer_ui','Preparando desenho de primers'),('app','Preparando a janela principal')]

def preload(emit,data_dir=None):
    timings=[];start=time.perf_counter();total=len(MODULES)+7;done=0
    def finish(label,t):
        nonlocal done
        done+=1;timings.append(dict(stage=label,seconds=round(time.perf_counter()-t,3)));emit(round(95*done/total),label)
    for module,label in MODULES:
        t=time.perf_counter();emit(round(95*done/total),label+'…');importlib.import_module(module);finish(label,t)
    t=time.perf_counter();import primer3;primer3.calc_tm('ACGTCGATGCTAGCTAGCAT');primer3.calc_hairpin('ACGTCGATGCTAGCTAGCAT');finish('Primer3 preparado',t)
    from oligos import OligoStore
    t=time.perf_counter();store=OligoStore(Path(data_dir)/'oligos.sqlite3' if data_dir else None);store.all();finish('Banco de oligos aberto',t)
    from engines_api import locate
    tools={}
    for name in ['mafft','iqtree','mrbayes','blast','cap3']:
        t=time.perf_counter()
        try:
            path=locate(name)
            # Prime OS file cache without running or inventing a scientific job.
            files=[path]
            if name=='mafft':files+=list((path.parent/'usr/lib/mafft').glob('*.exe'))+list((path.parent/'usr/bin').glob('bash.exe'))
            for item in files:
                with item.open('rb') as stream:
                    while stream.read(1024*1024):pass
            tools[name]=dict(available=True,path=str(path))
        except (OSError,ValueError) as e:tools[name]=dict(available=False,reason=str(e))
        finish('Motor '+name+' verificado',t)
    report=dict(total_seconds=round(time.perf_counter()-start,3),stages=timings,engines=tools,notes='Componentes Python pré-carregados; motores CLI são iniciados ao executar análises. CAP3 e SPAdes/WSL são opcionais.')
    report_dir=Path(data_dir) if data_dir else store.path.parent;report_dir.mkdir(parents=True,exist_ok=True);(report_dir/'startup.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    return store,report

def prepare_library(emit):
    from library_store import LibraryStore
    from library_recovery import default_path,selected_path
    from app import VERSION
    start=time.perf_counter();path=default_path()
    try:
        path=selected_path(path);emit(96,'Lendo sequências, anotações e cromatogramas…')
        store=LibraryStore(path);docs,folders=store.load();emit(98,'Verificando backup da versão…');store.backup_before_update(VERSION)
        return dict(store=store,docs=docs,folders=folders,seconds=round(time.perf_counter()-start,3))
    except Exception as e:return dict(error=str(e),path=str(path),seconds=round(time.perf_counter()-start,3))

def main():
    set_app_identity();splash=tk.Tk();splash.title('MantiCora · preparando ferramentas');splash.resizable(False,False);splash.configure(bg='#f7f7fb');apply_icon(splash)
    from branding import splash_art
    splash.configure(bg='white');splash_art(splash)
    status=tk.StringVar(value='Iniciando…');percentage=tk.StringVar(value='0% carregado · 100% restante');ttk.Label(splash,textvariable=status,anchor='center').pack(fill='x',padx=20,pady=(14,6));progress=ttk.Progressbar(splash,maximum=100,mode='determinate');progress.pack(fill='x',padx=32,pady=5);ttk.Label(splash,textvariable=percentage,anchor='center').pack(fill='x',pady=5)
    splash.update_idletasks();width,height=splash.winfo_reqwidth(),splash.winfo_reqheight();splash.geometry(f'+{max(0,(splash.winfo_screenwidth()-width)//2)}+{max(0,(splash.winfo_screenheight()-height)//2)}')
    events=queue.Queue();result={};cancelled=False
    def close():
        nonlocal cancelled
        cancelled=True;splash.destroy()
    splash.protocol('WM_DELETE_WINDOW',close)
    def work():
        try:
            emit=lambda value,label:events.put(('progress',(value,label)))
            tools=preload(emit);library=prepare_library(emit)
            tools[1]['library_seconds']=library.get('seconds');tools[1]['library_documents']=len(library.get('docs',[]))
            if not library.get('error'):(tools[0].path.parent/'startup.json').write_text(json.dumps(tools[1],ensure_ascii=False,indent=2),encoding='utf-8')
            events.put(('ready',(tools,library)))
        except Exception as e:events.put(('error',str(e)))
    def poll():
        try:
            while True:
                kind,value=events.get_nowait()
                if kind=='progress':progress['value']=value[0];percentage.set(f'{value[0]}% carregado · {100-value[0]}% restante');status.set(value[1])
                elif kind=='error':messagebox.showerror('Inicialização não concluída',value,parent=splash);close();return
                else:
                    result['value']=value;status.set('Construindo a janela principal…');progress['value']=99;percentage.set('99% · preparando a interface');splash.update_idletasks();splash.after(50,open_app);return
        except queue.Empty:pass
        splash.after(40,poll)
    def open_app():
        from app import App
        tools,library=result['value']
        app=App(prepared_library=library,prepared_oligos=tools[0],start_hidden=True)
        app.startup_report=dict(tools[1],library_seconds=library.get('seconds'),library_documents=len(library.get('docs',[])))
        app.update_idletasks();splash.destroy();app.deiconify();app.status.set('Pronto · ferramentas e biblioteca preparadas')
        paths=[p for p in sys.argv[1:] if not p.startswith('--')]
        if '--demo' in sys.argv:app.after(200,app.demo)
        if paths:app.after(250,lambda:app.import_paths(paths))
        app.mainloop()
    splash.after(40,poll);threading.Thread(target=work,daemon=True).start();splash.mainloop()

if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--check-release':
        from release_diagnostics import check_release
        check_release(sys.argv[2])
    elif len(sys.argv)==3 and sys.argv[1]=='--check-storage':
        from storage_diagnostics import storage_check
        storage_check(sys.argv[2])
    else:main()
