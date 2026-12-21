# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Editable base calls with immutable original chromatogram signals."""
import tkinter as tk
from tkinter import ttk
from core import clean_dna

class TraceEditor(ttk.Frame):
    def __init__(self, app, parent):
        super().__init__(parent)
        self.app=app; self.loading=False; self.document=None
        bar=ttk.Frame(self);bar.pack(fill='x')
        ttk.Label(bar,text='Bases editáveis · selecione e digite para corrigir · Ctrl+Z: desfazer').pack(side='left')
        ttk.Button(bar,text='Desfazer',command=app.undo).pack(side='right')
        ttk.Button(bar,text='Refazer',command=app.redo).pack(side='right')
        self.text=tk.Text(self,height=4,wrap='char',font=('Consolas',13),undo=False,exportselection=False)
        self.text.pack(fill='x')
        self.text.bind('<<Modified>>',self.changed)
        self.text.bind('<ButtonRelease-1>',self.follow)
        self.text.bind('<KeyRelease>',self.follow)
        self.text.bind('<Control-z>',lambda e:self.undo())
        self.text.bind('<Control-y>',lambda e:self.redo())
        self.label=ttk.Label(self,text='');self.label.pack(anchor='w')
    def undo(self):
        self.app.undo();return 'break'
    def redo(self):
        self.app.redo();return 'break'
    def load(self,d):
        caret=self.text.index('insert') if d is self.document else '1.0'
        self.document=d;self.loading=True
        self.text.configure(state='normal');self.text.delete('1.0','end')
        if d:self.text.insert('1.0',str(d.record.seq))
        self.text.mark_set('insert',caret);self.text.see('insert')
        if not d:self.text.configure(state='disabled')
        self.text.edit_modified(False);self.loading=False
    def changed(self,event=None):
        if self.loading or not self.text.edit_modified():return
        self.text.edit_modified(False);d=self.document
        if d is None:return
        try:
            new=clean_dna(self.text.get('1.0','end-1c'));old=str(d.record.seq)
            if new==old:return
            lo=0
            while lo<min(len(old),len(new)) and old[lo]==new[lo]:lo+=1
            suffix=0
            while suffix<min(len(old),len(new))-lo and old[-1-suffix]==new[-1-suffix]:suffix+=1
            d.replace(lo,len(old)-suffix,new[lo:len(new)-suffix if suffix else len(new)])
            caret=self.text.index('insert');self.app.render();self.text.mark_set('insert',caret);self.text.see('insert')
            self.app.status.set('Bases editadas · salve o projeto para guardar as alterações.')
        except Exception as e:
            self.load(d);self.app.error(e)
    def follow(self,event=None):
        d=self.document
        if not d:return
        pos=min(len(d.record)-1,len(self.text.get('1.0','insert')))
        origin=d.origins[pos]
        self.label.configure(text=f'Base {pos+1} · '+(f'pico original {origin+1}' if origin is not None else 'inserida manualmente, sem pico associado'))
        try:width=self.app.trace_width.get()
        except tk.TclError:width=60
        self.app.trace_start.set(max(1,pos+1-width//2));self.app.draw_trace()
