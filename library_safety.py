# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Versioned snapshots and reversible deletion for both local databases."""
import tkinter as tk
from tkinter import ttk,messagebox
import copy,uuid,json
from core import project_data
from library_store import unpack
from oligo_library import store_for,refresh_library

def trash_documents(app,docs,folders=()):
    if app.library_store is None:raise RuntimeError('Abra uma biblioteca persistente antes de excluir itens.')
    app.library_store.put_trash(f'{len(docs)} sequência(s) / {len(folders)} pasta(s)',project_data(docs,folders or [d.folder for d in docs]))

def show_trash(app):
    store=app.library_store;oligos=store_for(app)
    if store is None:return
    win=tk.Toplevel(app);win.title('Lixeira — restaurar itens');win.geometry('720x420')
    tree=ttk.Treeview(win,columns=('date','label'),show='headings');tree.heading('date',text='Excluído em');tree.heading('label',text='Conteúdo');tree.pack(fill='both',expand=True)
    def reload():
        tree.delete(*tree.get_children())
        for key,date,label in store.trash():tree.insert('','end',iid='seq:'+key,values=(date[:19],label))
        for key,date,label in oligos.trash():tree.insert('','end',iid='oligo:'+key,values=(date[:19],label))
    def restore():
        for item in tree.selection():
            kind,key=item.split(':',1)
            if kind=='seq':
                docs,folders=unpack(store.restore_trash(key));existing={d.uid for d in app.docs}
                if any(d.uid in existing for d in docs):messagebox.showinfo('Restaurar','Alguns documentos já estão ativos. O item foi mantido na lixeira para evitar sobrescrita.',parent=win);continue
                app.docs.extend(docs);app.folders.update(folders)
                if app.save_library():store.delete_trash(key)
            else:oligos.restore_trash(key)
        app.build_folders();app.refresh();refresh_library(app);reload()
    ttk.Button(win,text='Restaurar selecionados',command=restore).pack(pady=6);reload()

def show_backups(app):
    if app.library_store is None:return
    win=tk.Toplevel(app);win.title('Backups — sequências, proteínas e oligos');win.geometry('680x450')
    ttk.Label(win,text='Novos backups incluem os três bancos. Backups antigos podem conter apenas parte deles.',padding=8,wraplength=640).pack(fill='x')
    tree=ttk.Treeview(win,columns=('date','revision'),show='headings');tree.heading('date',text='Data (UTC)');tree.heading('revision',text='Revisão');tree.pack(fill='both',expand=True)
    def reload():
        tree.delete(*tree.get_children())
        for key,date,revision in app.library_store.snapshots():tree.insert('','end',iid=str(key),values=(date[:19],revision))
    def create():
        if app.busy or getattr(app,'importing',False):messagebox.showinfo('Backup','Aguarde a análise/importação terminar.',parent=win);return
        try:
            if not app.save_library():raise RuntimeError('Não foi possível salvar os bancos atuais.')
            app.library_store.checkpoint();reload()
        except Exception as e:messagebox.showerror('Backup não criado',str(e),parent=win)
    reload()
    ttk.Button(win,text='Criar backup completo agora',command=create).pack(pady=4)
    def restore():
        if not tree.selection():return
        data=app.library_store.snapshot(int(tree.selection()[0]))
        counts=f"{len(data['documents'])} documentos, "
        counts+=(f"{len(data['proteins']['documents'])} proteínas" if 'proteins' in data else 'proteínas ausentes (banco atual mantido)')
        counts+=(f", {len(data['oligos'])} oligos" if 'oligos' in data else ', oligos ausentes (banco atual mantido)')
        if not messagebox.askyesno('Restaurar bancos',counts+'\nRestaurar esta versão? Os três bancos atuais serão preservados antes da operação.',parent=win):return
        try:
            from unified_recovery import apply_to_app
            preserved=apply_to_app(app,data)
        except Exception as e:messagebox.showerror('Restauração não concluída',str(e),parent=win);return
        win.destroy();messagebox.showinfo('Bancos restaurados','Cópias anteriores preservadas em: '+str(preserved),parent=app)
    ttk.Button(win,text='Restaurar versão selecionada…',command=restore).pack(pady=6)
