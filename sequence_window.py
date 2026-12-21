# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Independent sequence window bound to one library document."""
import tkinter as tk
from tkinter import ttk,messagebox
from sequence_editor import SequenceEditor

class SequenceWindow(tk.Toplevel):
    def __init__(self,owner,document):
        super().__init__(owner);self.owner=owner;self.document=document;self.docs=[document];self.current=0
        self.geometry('1180x800');self.minsize(850,580)
        self.status=tk.StringVar();self.text=tk.Text(self) # Unmapped; coordinate editor has no stale selection.
        from ribbon import Ribbon
        bar=Ribbon(self);bar.pack(fill='x');self.ribbon=bar
        actions=[('Restrição','cut',lambda:__import__('extras_ui').restriction_dialog(self)),('Traduzir','seq',lambda:__import__('protein_library').translate_selection(self)),('Anotar','seq',self.add_feature),('Oligos','oligo',lambda:__import__('oligo_ui').motif_dialog(self)),('Rev. comp.','reverse',self.reverse_complement),('Primers','oligo',lambda:__import__('primer_ui').primer_dialog(self)),('Salvar','save',owner.save_library)]
        if document.trace or document.source.lower().endswith('.ab1'):actions.insert(4,('Cortar pontas','cut',self.trim_dialog))
        for label,kind,fn in actions:bar.add(label,kind,fn)
        ttk.Label(self,text='Biblioteca local  ›  '+document.record.id+'   ·   Edições compartilhadas com o projeto',padding=(10,5)).pack(fill='x')
        self.document_tabs=ttk.Notebook(self);self.document_tabs.pack(fill='both',expand=True)
        self.edit_tab=ttk.Frame(self.document_tabs);self.map_tab=ttk.Frame(self.document_tabs)
        self.document_tabs.add(self.edit_tab,text='Sequência / cromatograma');self.document_tabs.add(self.map_tab,text='Mapa')
        self.sequence_editor=SequenceEditor(self,self.document_tabs,sequence_only=False);self.sequence_editor.pack(in_=self.edit_tab,fill='both',expand=True)
        from molecular_map import MolecularMap
        self.molecular_map=MolecularMap(self,self.map_tab);self.molecular_map.pack(fill='both',expand=True)
        self.last_map_selection=None;self.document_tabs.bind('<<NotebookTabChanged>>',self.tab_changed)
        ttk.Label(self,textvariable=self.status,padding=6).pack(fill='x')
        self.protocol('WM_DELETE_WINDOW',self.close);self.bind('<Control-s>',lambda e:owner.save_library());self.sync()
    def require(self):
        if not any(d is self.document for d in self.owner.docs):
            self.error('Este documento foi removido da biblioteca.');return None
        return self.document
    def selected_documents(self):return [self.document] if any(d is self.document for d in self.owner.docs) else []
    def sync(self):
        exists=bool(self.selected_documents());self.current=0 if exists else None
        self.title('MantiCora · '+self.document.record.id+' · edição de sequência')
        self.sequence_editor.load(self.document if exists else None)
        if exists and hasattr(self,'molecular_map'):self.molecular_map.sync()
        if not exists:self.status.set('Documento removido da biblioteca; edição desativada.')
    def refresh(self,*args):self.owner.refresh();self.sync()
    def show_map(self):self.document_tabs.select(self.map_tab);self.molecular_map.sync()
    def tab_changed(self,event=None):
        if not hasattr(self,'molecular_map'):return
        self.sequence_editor.pack_forget()
        target=self.molecular_map.editor_host if self.document_tabs.select()==str(self.map_tab) else self.edit_tab
        self.sequence_editor.pack(in_=target,fill='both',expand=True)
        self.sequence_editor.schedule()
        self.after(60,self.sequence_editor.ensure_visible)
        self.ribbon.select('Mapa' if self.document_tabs.select()==str(self.map_tab) else 'Sequência')
        if self.document_tabs.select()==str(self.map_tab):
            selection=self.sequence_editor.selection()
            if selection!=self.last_map_selection and selection[0]<selection[1]:self.molecular_map.select_parts([selection],'Seleção da sequência')
            self.last_map_selection=selection
    def render(self):self.sync()
    def error(self,e):messagebox.showerror('MantiCora',str(e),parent=self)
    def close(self):
        self.owner.sequence_windows.remove(self);self.destroy()
    def reverse_complement(self):
        d=self.require()
        if d:d.reverse_complement();self.sequence_editor.anchor=self.sequence_editor.cursor=0;self.refresh()
    def __getattr__(self,name):
        # Reuse document forms and undo logic with this window as their context/parent.
        if name in ('undo','redo','dialog','edit_sequence','add_feature','insert_bases','trim_dialog'):
            return getattr(type(self.owner),name).__get__(self,type(self))
        raise AttributeError(name)
