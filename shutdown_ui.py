# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Visible shutdown stages, with database writes outside Tk's event loop."""
import tkinter as tk
from tkinter import ttk,messagebox
import threading,queue,time

def close_app(app):
    if getattr(app,'_closing',False):return
    app._closing=True
    win=tk.Toplevel(app);win.title('Encerrando MantiCora');win.geometry('450x145');win.resizable(False,False);win.transient(app);win.grab_set();win.protocol('WM_DELETE_WINDOW',lambda:None)
    label=tk.StringVar(value='Aguardando o salvamento em andamento…');ttk.Label(win,textvariable=label,padding=12).pack(fill='x')
    progress=ttk.Progressbar(win,mode='indeterminate');progress.pack(fill='x',padx=12);progress.start(20)
    elapsed=tk.StringVar();ttk.Label(win,textvariable=elapsed,padding=10).pack(anchor='w');start=time.monotonic();events=queue.Queue()
    def abort(error):
        progress.stop();win.grab_release();win.destroy();app._closing=False
        messagebox.showerror('Não foi possível encerrar',str(error)+'\nO programa permanece aberto para preservar os dados.',parent=app)
        app.after(1000,app.autosave_poll)
    def finish():
        label.set('Salvando ambiente de trabalho…');win.update_idletasks()
        try:
            from conveniences import save_workspace
            save_workspace(app)
        except Exception as e:abort(e);return
        progress.stop()
        for timer in app.tk.call("after","info"):
            try:app.tk.call('after','cancel',timer)
            except tk.TclError:pass
        app.destroy()
    def prepare():
        previous=getattr(app,'_save_thread',None)
        if previous and previous.is_alive():app.after(80,prepare);return
        app._save_thread=None
        pending=getattr(app,'_save_events',None)
        if pending:
            try:
                ok,value,fp=pending.get_nowait()
                if ok:app._saved_fingerprint=fp
            except queue.Empty:pass
        if app.library_store is None:
            if getattr(app,'_autosave_failed',False):abort('A biblioteca não está disponível para salvar. Exporte um projeto antes de fechar.');return
            finish();return
        label.set('Preparando dados da biblioteca…');win.update_idletasks()
        try:
            from library_store import fingerprint,detached_project
            from oligo_library import store_for
            fp=fingerprint(app)
            if fp==app._saved_fingerprint:finish();return
            payload=detached_project(app.docs,app.folders,app.library_store.base);payload['oligos']=store_for(app).all();payload['oligo_folders']=store_for(app).folders()
            from unified_recovery import protein_snapshot
            payload['proteins']=protein_snapshot(app)
        except Exception as e:abort(e);return
        label.set('Salvando biblioteca…')
        def worker():
            try:app.library_store.save_prepared(payload);events.put((True,None))
            except Exception as e:events.put((False,str(e)))
        app._save_thread=threading.Thread(target=worker,daemon=True);app._save_thread.start()
        def poll():
            try:ok,error=events.get_nowait()
            except queue.Empty:app.after(80,poll);return
            app._save_thread=None
            if not ok:
                label.set('Verificando conflito ou falha no salvamento…');win.update_idletasks()
                if not app.save_library():abort(getattr(app,'last_save_error',error));return
            app._saved_fingerprint=fp;app.save_status.set('Salvo');finish()
        poll()
    def tick():
        if not app._closing:return
        elapsed.set(f'{int(time.monotonic()-start)} s · Aguarde a conclusão para evitar perda de dados.')
        app.after(250,tick)
    tick();app.after(80,prepare)
