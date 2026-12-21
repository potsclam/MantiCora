# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
from __future__ import annotations
from appearance import Canvas
import copy
import sys, os, copy, json, queue, threading, traceback, re
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from Bio import SeqIO
from Bio.Seq import Seq
from Bio.SeqRecord import SeqRecord
from Bio.SeqFeature import SeqFeature, SimpleLocation
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import NavigationToolbar2Tk
from plot_theme import FigureCanvasTkAgg
from core import Document, read_documents, save_project, genbank_text, feature_name, propose_trim
from analysis import compare, plot_results
from trace_editor import TraceEditor
from workflow_ui import WorkflowPanel
from sequence_editor import SequenceEditor
from interface_actions import InterfaceActions

VERSION='0.7.27'
COLORS={'A':'#25883b','C':'#277bc3','G':'#343b48','T':'#d74747'}

class App(InterfaceActions,tk.Tk):
    def __init__(self,library_path=None,persist=True,prepared_library=None,prepared_oligos=None,start_hidden=False):
        from branding import set_app_identity
        set_app_identity()
        super().__init__()
        tk._default_root=self
        if start_hidden:self.withdraw()
        if prepared_oligos is not None:self.oligo_store=prepared_oligos
        from branding import apply_icon
        apply_icon(self)
        self.title('MantiCora — sequências, anotações e qualidade')
        self.geometry('1380x900');self.minsize(1050,700)
        self.configure(bg='#edf1f5')
        self.docs=[];self.current=None;self.events=queue.Queue();self.busy=False
        self.folders=set();self.active_folder=None;self.library_dirty=False
        self.protocol('WM_DELETE_WINDOW',self.close)
        style=ttk.Style(self);style.theme_use('clam')
        style.configure('.',font=('Segoe UI',9),background='#edf1f5',foreground='#253344')
        style.configure('TButton',padding=(5,2),background='#f7f8fb',borderwidth=1)
        style.configure('Accent.TButton',background='#247c9a',foreground='white')
        style.map('Accent.TButton',background=[('active','#1c647e')])
        style.configure('Treeview',rowheight=23,background='white',fieldbackground='white',borderwidth=0)
        style.map('Treeview',background=[('selected','#d5eaf2')],foreground=[('selected','#183a4a')])
        style.configure('Treeview.Heading',font=('Segoe UI',9,'bold'),background='#e8edf2',padding=3)
        style.configure('TNotebook.Tab',padding=(8,3))
        from compact_ui import install_style
        install_style(self,style)
        menu=tk.Menu(self);self.config(menu=menu)
        fm=tk.Menu(menu,tearoff=False);menu.add_cascade(label='Arquivo',menu=fm)
        for label,cmd in [('Importar…',self.import_files),('Buscar na biblioteca…',lambda:__import__('conveniences').search_library(self)),('Fila de análises…',lambda:__import__('analysis_queue').queue_for(self).show()),('Lixeira…',lambda:__import__('library_safety').show_trash(self)),('Backups automáticos…',lambda:__import__('library_safety').show_backups(self)),('Salvar projeto…',self.save),('Exportar sequência…',self.export),('Abrir demonstração',self.demo),('Sair',self.close)]:fm.add_command(label=label,command=cmd)
        em=tk.Menu(menu,tearoff=False);menu.add_cascade(label='Editar',menu=em)
        for label,cmd in [('Desfazer',self.undo),('Refazer',self.redo),('Renomear em lote…',lambda:__import__('conveniences').batch_rename(self)),('Comparar versões…',lambda:__import__('conveniences').compare_versions(self)),('Editar bases…',self.edit_sequence),('Nova anotação…',self.add_feature),('Reverso complementar',self.reverse_complement)]:em.add_command(label=label,command=cmd)
        hm=tk.Menu(menu,tearoff=False);menu.add_cascade(label='Ajuda',menu=hm);hm.add_command(label='Configurar atalhos…',command=lambda:__import__('conveniences').shortcut_dialog(self));hm.add_command(label='Programas e referências…',command=lambda:__import__('software_references').show(self));hm.add_command(label='Dependências e licenças…',command=lambda:__import__('dependency_info').show(self));hm.add_command(label='Sobre / limites',command=self.about);hm.add_command(label='Relatório de inicialização',command=self.startup_details)
        top=tk.Frame(self,bg='#efedf7',height=44);top.pack(fill='x');top.pack_propagate(False)
        theme_slot=ttk.Frame(top);theme_slot.pack(side='right')
        from branding import header_logo
        header_logo(top)
        tk.Label(top,text='MantiCora',font=('Segoe UI',16,'bold'),fg='#413858',bg='#efedf7').pack(side='left',padx=16)
        tk.Label(top,text='BIBLIOTECA MOLECULAR',font=('Segoe UI',10),fg='#6e687f',bg='#efedf7').pack(side='left',padx=12)
        tk.Label(top,text=VERSION,font=('Segoe UI',9),fg='#6e687f',bg='#efedf7').pack(side='right',padx=18)
        bar=ttk.Frame(self,padding=(5,2));bar.pack(fill='x')
        self.setup_toolbar(bar)
        panes=ttk.Panedwindow(self,orient='horizontal');panes.pack(fill='both',expand=True,padx=12)
        sidebar=ttk.Frame(panes,width=250,padding=8);panes.add(sidebar,weight=0)
        ttk.Label(sidebar,text='Biblioteca',font=('Segoe UI',10,'bold')).pack(anchor='w',pady=4)
        ttk.Button(sidebar,text='Buscar na biblioteca…',command=lambda:__import__('conveniences').search_library(self)).pack(fill='x',pady=2)
        self.count=ttk.Label(sidebar,text='0 sequências');self.count.pack_forget()
        library_holder=ttk.Frame(sidebar);library_holder.pack(fill='both',expand=True,pady=4)
        self.foldertree=ttk.Treeview(library_holder,show='tree',selectmode='extended',height=12)
        self.foldertree.column('#0',width=260,minwidth=160,stretch=True)
        ly=ttk.Scrollbar(library_holder,orient='vertical',command=self.foldertree.yview);ly.pack(side='right',fill='y')
        lx=ttk.Scrollbar(library_holder,orient='horizontal',command=self.foldertree.xview);lx.pack(side='bottom',fill='x')
        self.foldertree.configure(yscrollcommand=ly.set,xscrollcommand=lx.set);self.foldertree.pack(fill='both',expand=True)
        self.foldertree.bind('<<TreeviewSelect>>',self.select_folder)
        self.setup_folder_drag()
        from row_hover import add_row_hover
        self.folder_hover=add_row_hover(self.foldertree)
        from oligo_library import OligoTree
        self.oligo_library=OligoTree(sidebar,self,editable=True,tree=self.foldertree)
        main=ttk.Panedwindow(panes,orient='vertical');panes.add(main,weight=1)
        listing=ttk.Frame(main);main.add(listing,weight=1)
        from library_table import DocumentTable
        self.table=DocumentTable(listing);self.table.bind('<<TreeviewSelect>>',self.select_doc)
        self.table.bind('<Double-1>',self.open_document_double_click)
        viewer=ttk.Frame(main);main.add(viewer,weight=5)
        self.heading=ttk.Label(viewer,text='Importe uma sequência para começar',font=('Segoe UI',12,'bold'),padding=(8,12));self.heading.pack(anchor='w')
        self.tabs=ttk.Notebook(viewer);self.tabs.pack(fill='both',expand=True)
        self.seqtab=ttk.Frame(self.tabs);self.annottab=ttk.Frame(self.tabs);self.qtab=ttk.Frame(self.tabs);self.tracetab=ttk.Frame(self.tabs);self.infotab=ttk.Frame(self.tabs)
        for frame,title in [(self.seqtab,'Sequência / edição'),(self.annottab,'Anotações'),(self.tracetab,'Cromatograma detalhado'),(self.infotab,'Informações / histórico')]:self.tabs.add(frame,text=title)
        self.map=Canvas(self.seqtab,bg='white',height=130,highlightthickness=0);self.map.pack(fill='x');self.map.bind('<Configure>',lambda e:self.draw_map())
        tools=ttk.Frame(self.seqtab,padding=7);tools.pack(fill='x')
        ttk.Button(tools,text='Editar seleção…',command=self.edit_sequence).pack(side='left')
        ttk.Button(tools,text='Desfazer',command=self.undo).pack(side='left',padx=5);ttk.Button(tools,text='Refazer',command=self.redo).pack(side='left')
        self.findvar=tk.StringVar();ttk.Entry(tools,textvariable=self.findvar,width=22).pack(side='left',padx=(20,5));ttk.Button(tools,text='Buscar bases',command=self.search).pack(side='left')
        self.selection_label=ttk.Label(tools,text='Selecione bases com o mouse');self.selection_label.pack(side='right')
        holder=ttk.Frame(self.seqtab);holder.pack(fill='both',expand=True)
        self.text=tk.Text(holder,font=('Consolas',12),wrap='char',bg='white',fg='#263b4b',relief='flat',padx=16,pady=12,spacing1=3,spacing3=3,exportselection=False)
        scroll=ttk.Scrollbar(holder,command=self.text.yview);scroll.pack(side='right',fill='y');self.text.configure(yscrollcommand=scroll.set);self.text.pack(fill='both',expand=True)
        for b,color in COLORS.items():self.text.tag_configure(b,foreground=color)
        self.text.bind('<ButtonRelease-1>',self.selection_info);self.text.bind('<KeyRelease>',self.selection_info)
        self.map.pack_forget();tools.pack_forget();holder.pack_forget()
        self.sequence_editor=SequenceEditor(self,self.seqtab);self.sequence_editor.pack(fill='both',expand=True)
        self.integrated_editor=self.sequence_editor;self.sequence_windows=[];self.linked_windows=[]
        ab=ttk.Frame(self.annottab,padding=8);ab.pack(fill='x')
        for t,fn in [('Adicionar',self.add_feature),('Editar',lambda:self.add_feature(True)),('Excluir',self.delete_feature)]:ttk.Button(ab,text=t,command=fn).pack(side='left',padx=4)
        self.features=ttk.Treeview(self.annottab,columns=('label','type','start','end','strand','review'),show='headings')
        for c,t,w in [('label','Nome',260),('type','Tipo',110),('start','Início',80),('end','Fim',80),('strand','Fita',65),('review','Revisão',110)]:self.features.heading(c,text=t);self.features.column(c,width=w)
        self.features.pack(fill='both',expand=True);self.features.bind('<Double-1>',lambda e:self.add_feature(True))
        self.qfig=Figure(figsize=(9,3),dpi=100);self.qax=self.qfig.add_subplot();self.qcanvas=FigureCanvasTkAgg(self.qfig,master=self.qtab);self.qcanvas.get_tk_widget().pack(fill='both',expand=True)
        self.quality_label=ttk.Label(self.qtab,padding=8);self.quality_label.pack(fill='x')
        tr=ttk.Frame(self.tracetab,padding=7);tr.pack(fill='x')
        ttk.Label(tr,text='Base inicial:').pack(side='left');self.trace_start=tk.IntVar(value=1);ttk.Spinbox(tr,from_=1,to=100000,textvariable=self.trace_start,width=8).pack(side='left',padx=7)
        ttk.Label(tr,text='Bases na tela:').pack(side='left');self.trace_width=tk.IntVar(value=60);ttk.Spinbox(tr,from_=10,to=200,textvariable=self.trace_width,width=6).pack(side='left',padx=7)
        ttk.Button(tr,text='Atualizar',command=self.draw_trace).pack(side='left');ttk.Button(tr,text='←',command=lambda:self.move_trace(-1)).pack(side='left',padx=4);ttk.Button(tr,text='→',command=lambda:self.move_trace(1)).pack(side='left')
        self.tracefig=Figure(figsize=(9,3),dpi=100);self.traceax=self.tracefig.add_subplot();self.tracecanvas=FigureCanvasTkAgg(self.tracefig,master=self.tracetab);self.tracecanvas.get_tk_widget().pack(fill='both',expand=True)
        self.trace_editor=TraceEditor(self,self.tracetab);self.trace_editor.pack(fill='x',before=self.tracecanvas.get_tk_widget())
        self.tracecanvas.mpl_connect('button_press_event',self.trace_click)
        self.info=tk.Text(self.infotab,font=('Consolas',10),wrap='word',relief='flat',padx=16,pady=16);self.info.pack(fill='both',expand=True)
        self.status=tk.StringVar(value='Pronto · processamento local, sem envio de sequências')
        footer=ttk.Frame(self);footer.pack(fill='x');self.activity_bar=ttk.Progressbar(footer,mode='indeterminate',length=95);self._activity_on=False;self.after(200,self.activity_poll);self.save_status=tk.StringVar(value='Salvo');ttk.Label(footer,textvariable=self.save_status,padding=(8,3)).pack(side='right');ttk.Label(footer,textvariable=self.status,padding=(8,3)).pack(side='left',fill='x')

        self.setup_context_menus()
        from library_navigation import setup_document_drag
        setup_document_drag(self)
        self.build_folders()
        self.bind('<Control-o>',lambda e:self.import_files());self.bind('<Control-s>',lambda e:self.save());self.bind('<Control-z>',lambda e:self.undo());self.after(100,self.poll)
        self.library_store=None;self._saved_fingerprint=None;self._autosave_failed=False
        if persist:
            try:
                from library_store import LibraryStore,fingerprint
                if prepared_library is not None:
                    if prepared_library.get('error'):raise RuntimeError(prepared_library['error'])
                    self.library_store=prepared_library['store'];self.docs=prepared_library['docs'];self.folders=prepared_library['folders']
                else:
                    self.library_store=LibraryStore(library_path);self.docs,self.folders=self.library_store.load();self.library_store.backup_before_update(VERSION)
                self.build_folders();self.refresh(0 if self.docs else None);self._saved_fingerprint=fingerprint(self);self.after(1000,self.autosave_poll)
            except Exception as e:
                self.library_store=None;self._autosave_failed=True;self.last_save_error=str(e);self.save_status.set('Falha ao abrir biblioteca')
                from library_recovery import default_path,show_recovery
                recovery_path=prepared_library.get('path') if prepared_library else library_path or default_path()
                self.after(100,lambda p=recovery_path,error=str(e):show_recovery(self,p,error))

        from conveniences import install_shortcuts,restore_workspace
        install_shortcuts(self)
        from appearance import Appearance
        Appearance(self,theme_slot)
        if persist:self.after(200,lambda:restore_workspace(self))
        from updates import install_menu
        install_menu(self,hm,VERSION,persist)

    def startup_details(self):
        report=getattr(self,'startup_report',None)
        if not report:messagebox.showinfo('Inicialização','Abra pelo inicializador MantiCora para obter o relatório.',parent=self);return
        win=tk.Toplevel(self);win.title('Preparação das ferramentas · tempo por etapa');win.geometry('760x550');text=tk.Text(win,wrap='word',font=('Consolas',10),padx=12,pady=12);text.pack(fill='both',expand=True);text.insert('end',json.dumps(report,ensure_ascii=False,indent=2));text.config(state='disabled')
    def open_document_double_click(self,event):
        row=event.widget.identify_row(event.y)
        if not row or event.widget.identify_region(event.x,event.y) not in ('cell','tree'):return
        self.table.selection_set(row);self.table.focus(row);self.current=int(row);self.render()
        self.open_sequence_window();return 'break'
    def open_sequence_window(self):
        if self.current is not None and self.docs[self.current].analysis:return self.open_linked_window(self.docs[self.current])
        d=self.require()
        if not d:return
        for win in self.sequence_windows:
            if win.document is d:win.deiconify();win.lift();win.focus_set();return win
        from sequence_window import SequenceWindow
        win=SequenceWindow(self,d);self.sequence_windows.append(win);win.show_map();return win
    def open_linked_window(self,document):
        if document.analysis.get("kind")=="phylogeny":
            from phylo_results import open_files
            return __import__('model_results').show(self,document) if document.analysis.get('result',{}).get('kind')=='report' else open_files(self,document)
        for win in self.linked_windows:
            if win.document is document:win.deiconify();win.lift();return win
        from linked_view import LinkedView
        win=LinkedView(self,document);self.linked_windows.append(win);return win
    def insert_bases(self):
        d=self.require()
        if not d:return
        editor=self.sequence_editor
        if not editor.editable.get():self.status.set('Ative Permitir edição para inserir bases.');return
        pos=editor.cursor
        value=simpledialog.askstring('Inserir bases',f'Inserir antes da base {pos+1} (IUPAC):',parent=self)
        if value is None:return
        editor.anchor=editor.cursor=pos;editor.replace(value)

    def error(self,e):messagebox.showerror('MantiCora',str(e),parent=self)
    def require(self):
        if self.current is None:messagebox.showinfo('MantiCora','Selecione uma sequência.',parent=self);return None
        if self.docs[self.current].analysis:
            self.error('Abra o documento de montagem/alinhamento para editar suas leituras. O consenso é calculado a partir delas.');return None
        return self.docs[self.current]
    def build_folders(self,collapse=False):
        def opened_nodes(parent=""):
            result=set()
            for node in self.foldertree.get_children(parent):
                if self.foldertree.item(node,"open"):result.add(node)
                result.update(opened_nodes(node))
            return result
        opened=set() if collapse else opened_nodes()
        from library_icons import badge,file_kind
        self.folders.update(d.folder for d in self.docs)
        for f in list(self.folders):
            parts=f.split('/')
            for i in range(1,len(parts)):self.folders.add('/'.join(parts[:i]))
        self.foldertree.delete(*self.foldertree.get_children());self.foldertree.insert('','end',iid='__all__',text='Sequências',image=badge(self,'folder'),open='__all__' in opened)
        for path in sorted(self.folders,key=lambda x:(len(x.split('/')),x.casefold())):
            parent=path.rsplit('/',1)[0] if '/' in path else '__all__';self.foldertree.insert(parent,'end',iid=path,text=path.rsplit('/',1)[-1],image=badge(self,'folder'),open=path in opened)
        for i,d in enumerate(self.docs):self.foldertree.insert(d.folder,'end',iid='doc:'+str(i),text=d.record.id+'  ['+file_kind(d)+']',image=badge(self,file_kind(d)))
        if hasattr(self,'oligo_library'):
            self.oligo_library.reload(collapse=True)
            for node in opened:
                if self.foldertree.exists(node):self.foldertree.item(node,open=True)
        from protein_library import reload_tree
        reload_tree(self)
        self.foldertree.selection_set(self.active_folder if self.active_folder in self.folders else '__all__')
    def folder_counts(self):
        from library_icons import badge,file_kind
        if any(d.folder not in self.folders or not self.foldertree.exists(d.folder) for d in self.docs):self.build_folders();return
        for i,d in enumerate(self.docs):
            node='doc:'+str(i)
            if self.foldertree.exists(node):
                self.foldertree.item(node,text=d.record.id+'  ['+file_kind(d)+']',image=badge(self,file_kind(d)))
                if self.foldertree.parent(node)!=d.folder:self.foldertree.move(node,d.folder,'end')
            else:self.foldertree.insert(d.folder,'end',iid=node,text=d.record.id+'  ['+file_kind(d)+']',image=badge(self,file_kind(d)))
    def save_library(self):
        job=getattr(self,'_save_thread',None)
        if job:
            job.join()
            self._save_thread=None
            if hasattr(self,'_save_events'):
                try:self._save_events.get_nowait()
                except queue.Empty:pass
        if self.library_store is None:
            return not self._autosave_failed
        try:
            from library_store import fingerprint
            from oligo_library import store_for
            self.save_status.set('Salvando…');self.update_idletasks()
            from unified_recovery import protein_snapshot
            merged=self.library_store.save(self.docs,self.folders,store_for(self).all(),store_for(self).folders(),proteins=protein_snapshot(self))
            if merged:
                documents,folders=merged;existing={d.uid:d for d in self.docs};updated=[]
                for d in documents:
                    if d.uid in existing:existing[d.uid].__dict__.update(d.__dict__);d=existing[d.uid]
                    updated.append(d)
                self.docs=updated;self.folders=folders;self.current=None;self.build_folders();self.refresh()
            self._saved_fingerprint=fingerprint(self);self._autosave_failed=False;self.last_save_error='';self.save_status.set('Salvo')
            if self.library_store.conflicts:self.status.set('Versões de outra janela preservadas em Recuperação de conflitos; revise antes de continuar.')
            return True
        except Exception as e:
            self._autosave_failed=True;self.last_save_error=str(e);self.save_status.set('Falha ao salvar');self.status.set('Falha ao salvar: '+str(e))
            try:
                recovery=self.library_store.path.parent/'recovery';recovery.mkdir(exist_ok=True)
                (recovery/'last_error.txt').write_text(traceback.format_exc(),encoding='utf-8')
                target=recovery/('session_'+str(os.getpid())+'.seqstudio.json');save_project(self.docs,target,self.folders);self.recovery_path=str(target)
            except Exception:pass
            return False
    def activity_poll(self):
        active=bool(self.busy or getattr(self,'importing',False))
        if active!=self._activity_on:
            self._activity_on=active
            if active:self.activity_bar.pack(side='right',padx=6,pady=3);self.activity_bar.start(25)
            else:self.activity_bar.stop();self.activity_bar.pack_forget()
        self.after(200,self.activity_poll)
    def autosave_poll(self):
        if getattr(self,"_closing",False):return
        self._flush_changes()
        self.after(1000,self.autosave_poll)
    def _flush_changes(self):
        if getattr(self,"_closing",False):return
        from library_store import fingerprint
        from oligo_library import store_for
        if not hasattr(self,'_save_events'):self._save_events=queue.Queue()
        try:
            ok,value,fp=self._save_events.get_nowait();self._save_thread=None
            if ok:
                self._saved_fingerprint=fp;self._autosave_failed=False;self.save_status.set('Salvo' if fingerprint(self)==fp else 'Alterações pendentes')
            else:
                self._autosave_failed=True;self.last_save_error=value;self.save_status.set('Falha ao salvar');self.save_library()
        except queue.Empty:pass
        if self.library_store is None or getattr(self,'_save_thread',None):return
        fp=fingerprint(self)
        if fp!=self._saved_fingerprint:
            try:
                from library_store import detached_project
                payload=detached_project(self.docs,self.folders,self.library_store.base);payload['oligos']=store_for(self).all();payload['oligo_folders']=store_for(self).folders()
                from unified_recovery import protein_snapshot
                payload['proteins']=protein_snapshot(self)
                self.save_status.set('Salvando…')
                def work(snapshot=payload,saved_fp=fp):
                    try:self.library_store.save_prepared(snapshot);self._save_events.put((True,None,saved_fp))
                    except Exception as e:self._save_events.put((False,str(e),saved_fp))
                self._save_thread=threading.Thread(target=work,daemon=True);self._save_thread.start()
            except Exception:self.save_library()
    def _after_deletion(self):
        # Trash is already durable. Reuse the single autosave worker and close barrier.
        self.current=None
        self.library_dirty=True
        self.save_status.set('Alterações pendentes')
        self.after_idle(self._flush_changes)
        self.build_folders()
        self.refresh(folders_built=True)
    def choose_import_folder(self,callback):
        win=tk.Toplevel(self);win.title('Pasta de destino');win.geometry('430x185');win.transient(self)
        ttk.Label(win,text='Escolha uma pasta de sequências ou crie uma nova.',padding=12).pack(fill='x')
        value=tk.StringVar(value=self.active_folder if self.active_folder in self.folders else '');box=ttk.Combobox(win,textvariable=value,values=sorted(self.folders),state='readonly',width=42);box.pack(padx=12,fill='x')
        def create():
            name=self.folder_name('Nova pasta')
            if name:self.folders.add(name);box.configure(values=sorted(self.folders));value.set(name);self.build_folders()
        def accept():
            if value.get() not in self.folders:messagebox.showinfo('Pasta','Selecione ou crie uma pasta.',parent=win);return
            self.active_folder=value.get();win.destroy();callback(value.get())
        row=ttk.Frame(win,padding=12);row.pack(fill='x');ttk.Button(row,text='Nova pasta…',command=create).pack(side='left');ttk.Button(row,text='Importar aqui',command=accept).pack(side='right')
    def select_folder(self,event=None):
        selected=self.foldertree.selection()
        if not selected:return
        if selected[0]=='proteinroot' or selected[0].startswith(('protein:','proteinfolder:')):return
        if selected[0]=='oligoroot' or selected[0].startswith(('oligo:','folder:')):return
        if selected[0].startswith('doc:'):
            self.current=int(selected[0][4:]);self.active_folder=self.docs[self.current].folder;self.refresh(self.current);return
        if (selected[0]=='__all__' and self.active_folder is None) or selected[0]==self.active_folder:return
        self.active_folder=None if selected[0]=='__all__' else selected[0]
        ids=[i for i,d in enumerate(self.docs) if self.in_folder(d)]
        self.current=ids[0] if ids else None;self.refresh()
    def in_folder(self,d):return self.active_folder is None or d.folder==self.active_folder or d.folder.startswith(self.active_folder+'/')
    def folder_name(self,title,initial=''):
        name=simpledialog.askstring(title,'Nome da pasta (sem barras):',initialvalue=initial,parent=self)
        if name is None:return None
        name=name.strip()
        if not name or name in ('.','..','__all__','oligoroot','proteinroot') or name.startswith(('doc:','folder:','oligo:','protein:','proteinfolder:')) or '/' in name or '\\' in name:self.error('Informe um nome válido, sem barras.');return None
        return name
    def new_folder(self):
        name=self.folder_name('Nova subpasta' if self.active_folder else 'Nova pasta')
        if not name:return
        path=(self.active_folder+'/' if self.active_folder else '')+name
        if path in self.folders:self.error('Já existe uma pasta com esse nome.');return
        self.folders.add(path);self.active_folder=path;self.library_dirty=True;self.build_folders()
    def rename_folder(self):
        old=self.active_folder
        if not old:return
        name=self.folder_name('Renomear pasta',old.rsplit('/',1)[-1])
        if not name:return
        new=(old.rsplit('/',1)[0]+'/' if '/' in old else '')+name
        if new==old:return
        if new in self.folders:self.error('Já existe uma pasta com esse nome.');return
        change=lambda x:new+x[len(old):] if x==old or x.startswith(old+'/') else x
        self.folders={change(f) for f in self.folders}
        for d in self.docs:d.folder=change(d.folder)
        self.active_folder=new;self.library_dirty=True;self.build_folders()
    def delete_folder(self):
        old=self.active_folder
        if not old or old not in self.folders:return
        from library_safety import trash_documents
        docs=[d for d in self.docs if d.folder==old or d.folder.startswith(old+'/')];folders={f for f in self.folders if f==old or f.startswith(old+'/')}
        try:trash_documents(self,docs,folders)
        except Exception as e:self.error(e);return
        ids={d.uid for d in docs};self.docs=[d for d in self.docs if d.uid not in ids];self.folders-=folders;self.active_folder=None;self._after_deletion()
    def move_documents(self):
        ids=list(map(int,self.table.selection()))
        if not ids:self.error('Selecione documentos na tabela.');return
        win=self.dialog('Mover documentos');body=ttk.Frame(win,padding=20);body.pack()
        ttk.Label(body,text=f'Mover {len(ids)} documento(s) para:').pack(anchor='w',pady=6)
        cb=ttk.Combobox(body,values=sorted(self.folders),width=42,state='readonly');cb.pack(pady=8);cb.current(0)
        def apply():
            for i in ids:self.docs[i].folder=cb.get()
            self.library_dirty=True;win.destroy();self.current=None;self.build_folders();self.refresh()
        ttk.Button(body,text='Mover',command=apply,style='Accent.TButton').pack(anchor='e',pady=8)
    def refresh(self,select=None,*,folders_built=False):
        from linked_analysis import analysis_state
        for doc in self.docs:
            if doc.analysis:analysis_state(doc,self.docs)
        if select is None:select=self.current
        self.table.delete(*self.table.get_children())
        for i,d in enumerate(self.docs):
            if not self.in_folder(d):continue
            from library_table import document_values
            from library_icons import badge,file_kind
            self.table.insert('','end',iid=str(i),values=document_values(d),image=badge(self,file_kind(d)))
        if self.table.sort_column:self.table.sort_by(self.table.sort_column,toggle=False)
        self.count.config(text='')
        if not folders_built:self.folder_counts()
        if select is not None and self.table.exists(str(select)):self.table.selection_set(str(select));self.table.focus(str(select));self.current=select
        else:self.current=None
        self.render()
        for win in self.linked_windows:win.sync()
    def import_files(self):
        paths=filedialog.askopenfilenames(title='Importar sequências ou projeto',filetypes=[('Sequências','*.fasta *.fa *.fna *.gb *.gbk *.genbank *.ab1 *.fastq *.fq *.json'),('Todos','*.*')])
        if paths:self.import_paths(paths)
    def import_paths(self,paths,destination=None):
        if destination is None and all(str(p).lower().endswith('.json') for p in paths):destination='__preserve_project__'
        if destination is None:
            self.choose_import_folder(lambda folder:self.import_paths(paths,folder));return
        if getattr(self,'importing',False):self.status.set('Aguarde a importação atual terminar.');return
        self.importing=True;self.status.set('Lendo arquivos…');result=queue.Queue();folder=destination
        def worker():
            documents=[];folders=set();errors=[];project=False
            for path in paths:
                try:
                    ds=read_documents(path)
                    if Path(path).suffix.lower()=='.json':
                        data=json.loads(Path(path).read_text(encoding='utf-8'));folders.update(data.get('folders',[]));folders.update(d.folder for d in ds);project=True
                    else:
                        for d in ds:d.folder=folder
                    documents.extend(ds)
                except Exception as e:errors.append(f'{Path(path).name}: {e}')
            result.put((documents,folders,errors,project))
        def finish():
            try:documents,folders,errors,project=result.get_nowait()
            except queue.Empty:self.after(50,finish);return
            self.importing=False;existing={d.uid for d in self.docs};fresh=[]
            for d in documents:
                if d.uid not in existing:fresh.append(d);existing.add(d.uid)
            self.docs.extend(fresh);self.folders.update(folders)
            if project:self.active_folder=None
            if fresh:self.library_dirty=True
            self.build_folders(collapse=True);self.refresh(len(self.docs)-1 if self.docs else None);self.status.set(f'{len(fresh)} sequência(s) importada(s).'+(' Arquivos com erro: '+str(len(errors)) if errors else ''))
            if errors:self.error('\n'.join(errors))
        threading.Thread(target=worker,daemon=True).start();self.after(50,finish)
    def select_doc(self,e=None):
        ids=self.table.selection()
        if not ids:return
        focus=self.table.focus();self.current=int(focus if focus in ids else ids[0]);self.trace_start.set(1);self.render()
    def render(self):
        d=self.docs[self.current] if self.current is not None else None
        self.text.configure(state='normal');self.text.delete('1.0','end');self.features.delete(*self.features.get_children())
        if d:
            self.heading.config(text=f'{d.record.id}   ·   {len(d.record):,} nt')
            seq=str(d.record.seq);self.text.insert('1.0',seq)
            for i,f in enumerate(d.record.features):
                if f.location:self.features.insert('','end',iid=str(i),values=(feature_name(f),f.type,int(f.location.start)+1,int(f.location.end),'−' if f.location.strand==-1 else '+','Revisar' if f.qualifiers.get('seqstudio_review') else ''))
            info=f'ID: {d.record.id}\nDescrição: {d.record.description}\nOrigem: {d.source or "Demonstração"}\nComprimento: {len(d.record)} nt\nBases ambíguas: {sum(c not in "ACGT" for c in str(d.record.seq))}\n\nHistórico\n'+('\n'.join(d.history) or 'Nenhuma edição nesta sessão.')
        else:self.heading.config(text='Importe uma sequência para começar');info='Importe FASTA, GenBank, AB1 ou FASTQ.\n\nAB1: cromatograma + qualidade Phred.\nSalve em projeto para preservar todos os dados.'
        self.text.configure(state='disabled');self.info.configure(state='normal');self.info.delete('1.0','end');self.info.insert('1.0',info);self.info.configure(state='disabled')
        self.integrated_editor.load(d)
        for win in self.sequence_windows:win.sync()
        self.trace_editor.load(d)
        self.draw_map();self.draw_quality();self.draw_trace()
    def draw_map(self):
        self.map.delete('all')
        if self.current is None:return
        d=self.docs[self.current];w=max(self.map.winfo_width(),400);left,right=45,w-40;n=len(d.record);scale=(right-left)/n
        self.map.create_line(left,75,right,75,fill='#384a59',width=2);self.map.create_text(left-18,75,text='5′');self.map.create_text(right+17,75,text='3′')
        for i in range(6):
            p=round(n*i/5);x=left+p*scale;self.map.create_line(x,80,x,85);self.map.create_text(x,100,text=str(max(1,p)),font=('Segoe UI',8),fill='#667788')
        palette=['#9fc9db','#e8c194','#a8d0b6','#c8b4dc']
        for i,f in enumerate(d.record.features):
            if f.type=='source' or f.location is None:continue
            y=47 if f.location.strand!=-1 else 78
            for part in f.location.parts:
                a=left+int(part.start)*scale;b=left+int(part.end)*scale
                item=self.map.create_rectangle(a,y,b,y+24,fill=palette[i%4],outline='white');self.map.tag_bind(item,'<Button-1>',lambda e,f=f:self.highlight(int(f.location.start),int(f.location.end)))
            if (int(f.location.end)-int(f.location.start))*scale>35:self.map.create_text((left+int(f.location.start)*scale+left+int(f.location.end)*scale)/2,y+12,text=feature_name(f)[:22],font=('Segoe UI',8))
    def highlight(self,lo,hi):
        self.text.tag_remove('sel','1.0','end');self.text.tag_add('sel',f'1.0+{lo}c',f'1.0+{hi}c');self.text.see(f'1.0+{lo}c');self.tabs.select(self.seqtab);self.sequence_editor.select(lo,hi);self.selection_info()
    def selection_info(self,e=None):
        try:
            lo=len(self.text.get('1.0','sel.first'));hi=len(self.text.get('1.0','sel.last'));self.selection_label.config(text=f'nt {lo+1}–{hi} · {hi-lo} bases')
        except (tk.TclError,TypeError):self.selection_label.config(text='Selecione bases com o mouse')
    def search(self):
        d=self.require()
        if not d:return
        needle=''.join(self.findvar.get().split()).upper()
        if not needle:return
        start=0
        try:start=len(self.text.get('1.0','sel.last'))
        except (tk.TclError,TypeError):pass
        i=str(d.record.seq).find(needle,start)
        if i<0:i=str(d.record.seq).find(needle)
        if i<0:messagebox.showinfo('Busca','Trecho não encontrado. A busca é literal.',parent=self)
        else:self.highlight(i,i+len(needle))
    def undo(self):
        d=self.require()
        if d and d.undo():self.refresh()
    def redo(self):
        d=self.require()
        if d and d.redo():self.refresh()
    def dialog(self,title):
        win=tk.Toplevel(self);win.title(title);win.transient(self);win.grab_set();win.configure(bg='#edf1f5');return win
    def edit_sequence(self):
        if len(getattr(self.sequence_editor,'selected_parts',[]))>1:self.error('Selecione um trecho contínuo para editar por coordenadas.');return
        d=self.require()
        if not d:return
        lo,hi=self.sequence_editor.selection()
        if lo==hi:lo,hi=0,min(60,len(d.record))
        try:lo=len(self.text.get('1.0','sel.first'));hi=len(self.text.get('1.0','sel.last'))
        except (tk.TclError,TypeError):pass
        win=self.dialog('Editar bases');win.geometry('680x400');body=ttk.Frame(win,padding=18);body.pack(fill='both',expand=True)
        ttk.Label(body,text='Coordenadas inclusivas, começando em 1. Para inserir: fim = início − 1.').pack(anchor='w')
        row=ttk.Frame(body);row.pack(fill='x',pady=12);sv=tk.IntVar(value=lo+1);ev=tk.IntVar(value=hi)
        for label,var in [('Início',sv),('Fim',ev)]:ttk.Label(row,text=label).pack(side='left');ttk.Entry(row,textvariable=var,width=10).pack(side='left',padx=8)
        editor=tk.Text(body,height=6,font=('Consolas',11),wrap='char');editor.pack(fill='both',expand=True);editor.insert('1.0',str(d.record.seq[lo:hi]))
        ttk.Label(body,text='Texto vazio remove o intervalo. Anotações afetadas serão marcadas para revisão.\nBases digitadas recebem Q=0 quando há qualidade; o sinal original será preservado.',wraplength=620).pack(anchor='w',pady=10)
        def apply():
            try:d.replace(sv.get()-1,ev.get(),editor.get('1.0','end'));win.destroy();self.refresh()
            except Exception as e:self.error(e)
        ttk.Button(body,text='Aplicar edição',command=apply,style='Accent.TButton').pack(anchor='e')
    def add_feature(self,edit=False):
        if not edit and len(getattr(self.sequence_editor,'selected_parts',[]))>1:self.error('Para uma nova anotação, selecione um trecho contínuo. A seleção atual contém vários trechos.');return
        d=self.require()
        if not d:return
        index=None;f=None
        selected_lo,selected_hi=self.sequence_editor.selection()
        if selected_lo==selected_hi:selected_lo,selected_hi=0,len(d.record)
        if edit:
            ids=self.features.selection()
            if not ids:return
            index=int(ids[0]);f=d.record.features[index]
            if len(f.location.parts)>1:messagebox.showinfo('Anotação composta','Esta versão preserva anotações compostas, mas edita pelo formulário apenas intervalos simples.',parent=self);return
        win=self.dialog('Editar anotação' if edit else 'Nova anotação');body=ttk.Frame(win,padding=20);body.pack()
        vals={'Nome':tk.StringVar(value=feature_name(f) if f else 'gene'),'Tipo':tk.StringVar(value=f.type if f else 'CDS'),'Início':tk.StringVar(value=str(int(f.location.start)+1) if f else str(selected_lo+1)),'Fim':tk.StringVar(value=str(int(f.location.end)) if f else str(selected_hi)),'Fita':tk.StringVar(value='−' if f and f.location.strand==-1 else '+'),'Nota':tk.StringVar(value='; '.join(f.qualifiers.get('note',[])) if f else '')}
        for row,(label,var) in enumerate(vals.items()):
            ttk.Label(body,text=label).grid(row=row,column=0,sticky='w',pady=7)
            if label in ('Tipo','Fita'):widget=ttk.Combobox(body,textvariable=var,values=['CDS','gene','misc_feature','primer_bind'] if label=='Tipo' else ['+','−'],width=38,state='readonly')
            else:widget=ttk.Entry(body,textvariable=var,width=41)
            widget.grid(row=row,column=1,padx=10)
        def apply():
            try:
                a,b=int(vals['Início'].get()),int(vals['Fim'].get());name=vals['Nome'].get().strip()
                if not 1<=a<=b<=len(d.record) or not name:raise ValueError('Informe nome e coordenadas válidas.')
                nf=copy.deepcopy(f) if f else SeqFeature()
                nf.location=SimpleLocation(a-1,b,strand=-1 if vals['Fita'].get()=='−' else 1);nf.type=vals['Tipo'].get();nf.qualifiers['label']=[name];nf.qualifiers['note']=[vals['Nota'].get()];nf.qualifiers.pop('translation',None);nf.qualifiers.pop('seqstudio_review',None)
                d.checkpoint(f'Anotação {name}: nt {a}–{b}.')
                if index is None:d.record.features.append(nf)
                else:d.record.features[index]=nf
                win.destroy();self.refresh()
                if hasattr(self,'tabs'):self.tabs.select(self.annottab)
            except Exception as e:self.error(e)
        ttk.Button(body,text='Salvar anotação',command=apply,style='Accent.TButton').grid(row=7,column=1,sticky='e',pady=14)
    def delete_feature(self):
        d=self.require();ids=self.features.selection()
        if not d or not ids:return
        d.checkpoint('Anotações selecionadas removidas.')
        for i in sorted(map(int,ids),reverse=True):del d.record.features[i]
        self.refresh()
    def draw_quality(self):
        ax=self.qax;ax.clear();d=self.docs[self.current] if self.current is not None else None;q=d.record.letter_annotations.get('phred_quality') if d else None
        if q is None:ax.text(.5,.5,'Sem escores Phred neste documento.\nImporte AB1 ou FASTQ para avaliar qualidade.',ha='center',va='center',transform=ax.transAxes);ax.set_axis_off();self.quality_label.config(text='A qualidade não é estimada a partir da sequência.')
        else:
            ax.set_axis_on();ax.fill_between(range(1,len(q)+1),q,color='#9fc9db',alpha=.7);ax.plot(range(1,len(q)+1),q,color='#287e9c',lw=.8);ax.axhline(20,color='#c17b35',ls='--',lw=1);ax.set_xlabel('Posição (nt)');ax.set_ylabel('Phred Q');ax.set_ylim(bottom=0);ax.grid(alpha=.15)
            self.quality_label.config(text=f'Média Q: {sum(q)/len(q):.1f}  ·  Q ≥ 20: {100*sum(v>=20 for v in q)/len(q):.1f}%  ·  Linha tracejada: Q20')
        self.qfig.tight_layout();self.qcanvas.draw_idle()
    def trace_click(self,event):
        if event.inaxes is not self.traceax or event.xdata is None or self.current is None:return
        d=self.docs[self.current]
        if not d.trace:return
        positions=[i for i,o in enumerate(d.origins) if o is not None]
        if not positions:return
        i=min(positions,key=lambda j:abs(d.trace['peaks'][d.origins[j]]-event.xdata))
        text=self.trace_editor.text;text.focus_set();text.tag_remove('sel','1.0','end');text.tag_add('sel',f'1.0+{i}c',f'1.0+{i+1}c');text.mark_set('insert',f'1.0+{i}c');text.see('insert')
        self.trace_editor.label.configure(text=f'Base {i+1} selecionada · digite para substituir')
    def move_trace(self,direction):
        try:self.trace_start.set(max(1,self.trace_start.get()+direction*self.trace_width.get()));self.draw_trace()
        except Exception as e:self.error(e)
    def draw_trace(self):
        ax=self.traceax;ax.clear();d=self.docs[self.current] if self.current is not None else None
        if not d or not d.trace:ax.text(.5,.5,'Sem cromatograma associado.\nImporte um arquivo AB1 para visualizar os picos.',ha='center',va='center',transform=ax.transAxes);ax.set_axis_off()
        else:
            try:lo=max(0,min(len(d.record)-1,self.trace_start.get()-1));hi=min(len(d.record),lo+max(10,min(200,self.trace_width.get())))
            except tk.TclError:return
            mapped=[i for i in range(lo,hi) if d.origins[i] is not None]
            if not mapped:
                ax.text(.5,.5,'Trecho inserido manualmente: sem picos associados.',ha='center',transform=ax.transAxes);self.tracecanvas.draw_idle();return
            peaks=d.trace['peaks'];start=max(0,peaks[d.origins[mapped[0]]]-12);end=peaks[d.origins[mapped[-1]]]+13
            ax.set_axis_on()
            for base,signal in d.trace['channels'].items():
                stop=min(end,len(signal));ax.plot(range(start,stop),signal[start:stop],color=COLORS.get(base,'gray'),lw=1,label=base)
            ymax=ax.get_ylim()[1]
            for i in mapped:ax.text(peaks[d.origins[i]],ymax*.94,str(d.record.seq[i]),ha='center',fontsize=8,color=COLORS.get(str(d.record.seq[i]),'gray'))
            positions=mapped[::max(1,len(mapped)//12)];ax.set_xticks([peaks[d.origins[i]] for i in positions]);ax.set_xticklabels([str(i+1) for i in positions]);ax.set_xlim(start,end);ax.set_xlabel('Base chamada (coordenadas atuais)');ax.set_ylabel('Intensidade');ax.legend(loc='upper right',ncol=4,fontsize=8)
        self.tracefig.tight_layout();self.tracecanvas.draw_idle()
    def trim_dialog(self):
        from trim_ui import trim_dialog
        trim_dialog(self)
    def save(self):
        path=filedialog.asksaveasfilename(title='Salvar projeto com sequências, qualidades e traços',defaultextension='.seqstudio.json',filetypes=[('Projeto MantiCora','*.seqstudio.json')])
        if not path:return
        try:
            if any(d.source and Path(path).resolve()==Path(d.source).resolve() for d in self.docs):raise ValueError('Escolha outro caminho para preservar o arquivo original.')
            save_project(self.docs,path,self.folders);self.library_dirty=False
            for d in self.docs:d.dirty=False
            from library_store import fingerprint
            self._exported_fingerprint=fingerprint(self)
            self.refresh();self.status.set('Projeto salvo: '+path)
        except Exception as e:self.error(e)
    def export(self):
        d=self.require()
        if not d:return
        path=filedialog.asksaveasfilename(title='Exportar cópia da sequência',initialfile=d.record.id+'_editado.gb',defaultextension='.gb',filetypes=[('GenBank','*.gb'),('FASTA','*.fasta'),('FASTQ com qualidades','*.fastq')])
        if not path:return
        try:
            if d.source and Path(path).resolve()==Path(d.source).resolve():raise ValueError('Escolha outro nome: o original é preservado.')
            ext=Path(path).suffix.lower()
            if ext in ('.fastq','.fq'):
                if 'phred_quality' not in d.record.letter_annotations:raise ValueError('Não há qualidade Phred para exportar FASTQ.')
                SeqIO.write(d.record,path,'fastq')
            elif ext in ('.fasta','.fa','.fna'):SeqIO.write(d.record,path,'fasta')
            else:Path(path).write_text(genbank_text(d.record),encoding='utf-8')
            self.status.set('Cópia exportada: '+path)
        except Exception as e:self.error(e)
    def remove_docs(self):
        ids=sorted(map(int,self.table.selection()),reverse=True)
        if not ids:return
        from library_safety import trash_documents
        try:trash_documents(self,[self.docs[i] for i in ids])
        except Exception as e:self.error(e);return
        for i in ids:del self.docs[i]
        self._after_deletion()
    def close(self):
        if self.busy or getattr(self,'importing',False):messagebox.showinfo('MantiCora','Aguarde a análise ou importação terminar antes de fechar.',parent=self);return
        from shutdown_ui import close_app
        close_app(self)
    def about(self):messagebox.showinfo('MantiCora '+VERSION,'Copyright © 2026 Matheus Potsclam Barro.\nCódigo próprio: GNU GPLv3. Software livre e gratuito.\n\nEditor local de DNA e leituras Sanger.\n\nEdição integrada, ORFs, corte terminal com prévia, identidade DNA/AA, MAFFT, IQ-TREE/ModelFinder, MrBayes, BLAST local, Primer3, PCR e digestão virtual.\n\nMontagem Sanger interna: sobreposições sem indels. CAP3 é externo; SPAdes requer WSL e instalação própria. Consulte LEIA_ME.md para os limites de cada análise.\n\nNão realiza base-calling. Não reproduz o algoritmo do SimPlot. Salve em projeto MantiCora para preservar sinais, qualidades e histórico.',parent=self)
    def demo(self):
        import random
        rng=random.Random(17);s=''.join(rng.choice('ACGT') for _ in range(1200));r=SeqRecord(Seq(s),id='Demo_DNA',description='Sequência sintética demonstrativa, sem interpretação biológica')
        r.annotations['molecule_type']='DNA';r.features=[SeqFeature(SimpleLocation(90,570,strand=1),type='misc_feature',qualifiers={'label':['Região A']}),SeqFeature(SimpleLocation(720,1050,strand=-1),type='misc_feature',qualifiers={'label':['Região B']})]
        r.letter_annotations['phred_quality']=[8]*35+[rng.randint(25,42) for _ in range(1100)]+[7]*65
        d=Document(r);d.folder=destination;d.history=['Demonstração: sequência e qualidades artificiais, não provenientes de sequenciamento.'];self.docs.append(d);self.library_dirty=True;self.refresh(len(self.docs)-1)
    def compare_dialog(self):
        if self.busy:self.error('Já há uma análise em andamento.');return
        if len(self.docs)<2:self.error('Importe pelo menos duas sequências.');return
        win=self.dialog('Identidade por janelas — estilo SimPlot');body=ttk.Frame(win,padding=20);body.pack(fill='both',expand=True)
        labels=[f'{i+1}. {d.record.id} ({len(d.record)} nt)' for i,d in enumerate(self.docs)]
        chosen=list(map(int,self.table.selection()));chosen=chosen[:2] if len(chosen)>=2 else [0,1]
        picks=[]
        for row,label in enumerate(['Referência — segmento 1','Consulta — segmento 1','Referência — segmento 2 (opcional)','Consulta — segmento 2 (opcional)']):
            ttk.Label(body,text=label).grid(row=row,column=0,sticky='w',pady=5)
            cb=ttk.Combobox(body,values=labels if row<2 else ['Não usar']+labels,state='readonly',width=48);cb.grid(row=row,column=1,padx=10,pady=5);cb.current(chosen[row] if row<2 else 0);picks.append(cb)
        mode=tk.StringVar(value='Nucleotídeos');ttk.Label(body,text='Análise').grid(row=4,column=0,sticky='w');mc=ttk.Combobox(body,textvariable=mode,values=['Nucleotídeos','Aminoácidos de uma CDS'],state='readonly',width=48);mc.grid(row=4,column=1,pady=8)
        gene_picks=[];gene_indices=[[],[]]
        for row,label in enumerate(['CDS da referência','CDS da consulta'],5):
            ttk.Label(body,text=label).grid(row=row,column=0,sticky='w');cb=ttk.Combobox(body,state='disabled',width=48);cb.grid(row=row,column=1,pady=5);gene_picks.append(cb)
        vs=[tk.IntVar(value=v) for v in [200,20,60]]
        for row,(label,var) in enumerate(zip(['Janela (nt / aa)','Passo (nt / aa)','Eixo Y mínimo (%)'],vs),7):ttk.Label(body,text=label).grid(row=row,column=0,sticky='w',pady=5);ttk.Entry(body,textvariable=var,width=12).grid(row=row,column=1,sticky='w',padx=10)
        def sync(e=None):
            protein=mode.get()!='Nucleotídeos'
            if e and e.widget==mc:vs[0].set(50 if protein else 200);vs[1].set(5 if protein else 20)
            for k,cb in enumerate(gene_picks):
                r=self.docs[picks[k].current()].record;inds=[i for i,f in enumerate(r.features) if f.type=='CDS'];gene_indices[k]=inds;cb.configure(values=[f'{i}: {feature_name(r.features[i])}' for i in inds],state='readonly' if protein else 'disabled')
                if inds:cb.current(0)
            for cb in picks[2:]:cb.configure(state='disabled' if protein else 'readonly')
        for cb in picks[:2]:cb.bind('<<ComboboxSelected>>',sync)
        mc.bind('<<ComboboxSelected>>',sync);sync()
        ttk.Label(body,text='Alinhamento global; gaps contam como diferenças; posições indefinidas excluídas.\nSem correção automática de CDS ou corte de pontas. Dois segmentos: apenas DNA.\nSelecione correspondências homólogas. A tradução usa as anotações existentes.',wraplength=660).grid(row=10,column=0,columnspan=2,pady=14)
        def run():
            try:
                window,step,ymin=[v.get() for v in vs]
                if window<1 or step<1 or not 0<=ymin<=90 or ymin%10:raise ValueError('Janela/passo positivos; eixo mínimo múltiplo de 10 entre 0 e 90.')
                protein=mode.get()!='Nucleotídeos';pairs=[(picks[0].current(),picks[1].current())]
                if not protein:
                    second=[cb.current()-1 for cb in picks[2:]]
                    if (second[0]>=0)!=(second[1]>=0):raise ValueError('Escolha as duas sequências do segundo segmento.')
                    if second[0]>=0:pairs.append(tuple(second))
                rf=qf=None
                if protein:
                    if any(cb.current()<0 for cb in gene_picks):raise ValueError('As duas sequências precisam de uma CDS selecionada.')
                    rf,qf=[gene_indices[i][gene_picks[i].current()] for i in range(2)]
                from trimming import effective_record
                snapshots=[(effective_record(self.docs[a].record),effective_record(self.docs[b].record)) for a,b in pairs]
                self.busy=True;self.status.set('Alinhando sequências… a interface continua disponível.');win.destroy()
                def worker():
                    try:self.events.put(('result',[compare(a,b,window,step,protein,rf,qf) for a,b in snapshots],ymin))
                    except Exception as e:self.events.put(('error',str(e)))
                threading.Thread(target=worker,daemon=True).start()
            except Exception as e:self.error(e)
        ttk.Button(body,text='Calcular identidade',style='Accent.TButton',command=run).grid(row=11,column=1,sticky='e')
    def poll(self):
        try:
            while True:
                event=self.events.get_nowait();self.busy=False
                if event[0]=='error':self.error(event[1]);self.status.set('A análise não foi concluída.')
                else:self.show_result(event[1],event[2]);self.status.set('Análise concluída. Exporte o gráfico e os dados na janela de resultados.')
        except queue.Empty:pass
        self.after(100,self.poll)
    def show_result(self,results,ymin):
        win=tk.Toplevel(self);win.title('MantiCora — resultado de identidade');win.geometry('1200x760')
        fig=plot_results(results,ymin);canvas=FigureCanvasTkAgg(fig,master=win);canvas.get_tk_widget().pack(fill='both',expand=True);NavigationToolbar2Tk(canvas,win).update()
        allv=[w['identity'] for r in results for w in r['windows'] if w['identity'] is not None]
        below=sum(v<ymin for v in allv)
        label=f'{below} janela(s) abaixo do limite do eixo; todos os valores permanecem no JSON.' if below else 'Todas as janelas válidas estão dentro do eixo exibido.'
        ttk.Label(win,text=label,padding=6).pack(fill='x')
        def export():
            path=filedialog.asksaveasfilename(parent=win,title='Salvar gráfico e dados',defaultextension='.png',filetypes=[('PNG','*.png'),('SVG','*.svg')])
            if not path:return
            try:
                p=Path(path);fig.savefig(p,dpi=220);p.with_suffix('.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
                p.with_suffix('.fasta').write_text(''.join(f">pair{i+1}_reference_{r['reference']}\n{r['aligned_reference']}\n>pair{i+1}_query_{r['query']}\n{r['aligned_query']}\n" for i,r in enumerate(results)),encoding='utf-8')
                messagebox.showinfo('Exportado','Gráfico, JSON com parâmetros/janelas e alinhamento FASTA salvos.',parent=win)
            except Exception as e:self.error(e)
        ttk.Button(win,text='Exportar gráfico + dados + alinhamento',command=export,style='Accent.TButton').pack(pady=8);canvas.draw()

if __name__=='__main__':
    app=App()
    if '--demo' in sys.argv:app.after(200,app.demo)
    paths=[p for p in sys.argv[1:] if not p.startswith('--')]
    if paths:app.after(250,lambda:app.import_paths(paths))
    app.mainloop()




