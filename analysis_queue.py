# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Serial external-engine jobs; edit views remain responsive."""
import tkinter as tk
from tkinter import ttk
import threading,time,uuid

class AnalysisQueue:
    def __init__(self,app):self.app=app;self.jobs=[];self.active=None
    def submit(self,win,fn):
        job=dict(id=uuid.uuid4().hex,window=win,run=fn,state='Na fila',created=time.time(),last='');self.jobs.append(job);win._queue_job=job;self.app.busy=True;self.advance()
    def advance(self):
        if self.active:return
        job=next((j for j in self.jobs if j['state']=='Na fila'),None)
        if not job:self.app.busy=False;return
        self.active=job;job['state']='Executando';threading.Thread(target=job['run'],daemon=True).start()
    def finish(self,win,state):
        job=getattr(win,'_queue_job',None)
        if job:
            job['state']=state;job['last']='';job['finished']=time.time()
            if self.active is job:self.active=None
            self.advance()
    def cancel(self,win):
        job=getattr(win,'_queue_job',None)
        if not job:return
        if job['state']=='Na fila':
            from job_status import state
            win.runner.cancelled.set();state(win.runner,'cancelled','Cancelado antes de iniciar.');job['finished']=time.time()
            job['state']='Cancelado';win.phase='Cancelado';win.progress.stop();win.running=False;win.runbutton.configure(state='normal');self.app.busy=bool(self.active or any(j['state']=='Na fila' for j in self.jobs))
        elif job['state'] in ('Executando','Cancelando'):
            if getattr(win.runner,'wsl_external',False):
                win.events.put(('log','Cancelamento de processos Linux via WSL não está disponível nesta versão. A execução permanece ativa.\n'));return
            job['state']='Cancelando';win.phase='Cancelando — aguardando encerramento confirmado'
            def cancel():
                try:
                    from job_status import state
                    if win.runner.cancel():state(win.runner,'cancelling','Aguardando o trabalhador terminar.')
                except Exception as e:win.events.put(('log','Falha ao solicitar cancelamento: '+str(e)+'\n'))
            threading.Thread(target=cancel,daemon=True).start()
    def show(self):
        win=tk.Toplevel(self.app);win.title('Fila de análises');win.geometry('850x420')
        tree=ttk.Treeview(win,columns=('name','state','elapsed','last'),show='headings')
        for k,label in [('name','Análise'),('state','Estado'),('elapsed','Tempo'),('last','Etapa / saída da ferramenta')]:tree.heading(k,text=label)
        tree.pack(fill='both',expand=True);bar=ttk.Progressbar(win,mode='indeterminate');bar.pack(fill='x',padx=8,pady=5);bar.start(15)
        ttk.Label(win,text='Progresso por estado e saída real. As ferramentas não fornecem uma porcentagem uniforme.').pack()
        def cancel():
            for key in tree.selection():
                job=next(j for j in self.jobs if j['id']==key);self.cancel(job['window'])
        ttk.Button(win,text='Cancelar selecionada',command=cancel).pack(pady=5)
        def poll():
            if not win.winfo_exists():return
            selected=tree.selection();tree.delete(*tree.get_children())
            for j in self.jobs:tree.insert('','end',iid=j['id'],values=(j['window'].kind,j['state'],f'{int(j.get("finished",time.time())-j["created"])} s',j['last'][-140:]))
            for key in selected:
                if tree.exists(key):tree.selection_add(key)
            win.after(500,poll)
        poll()

def queue_for(app):
    if not hasattr(app,'analysis_queue'):app.analysis_queue=AnalysisQueue(app)
    return app.analysis_queue
