# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Folder-based oligos, shared by the library and compact selection dialogs."""
import tkinter as tk
from tkinter import ttk,messagebox,simpledialog,filedialog
from oligos import import_file,export_file

def store_for(app):
    from oligo_ui import store_of
    return store_of(app)
def refresh_library(app):
    owner=getattr(app,'owner',app)
    if hasattr(owner,'oligo_library'):owner.oligo_library.reload()

class OligoTree(ttk.Frame):
    def __init__(self,parent,app,height=7,editable=False,tree=None):
        super().__init__(parent);self.app=app;self.editable=editable
        self.shared=tree is not None
        if self.shared:
            self.tree=tree
        else:
            self.tree=ttk.Treeview(self,columns=('length',),show='tree',height=height,selectmode='extended');self.tree.heading('#0',text='Pastas / iniciadores');self.tree.column('#0',width=190);self.tree.heading('length',text='nt');self.tree.column('length',width=40,stretch=False)
            scroll=ttk.Scrollbar(self,command=self.tree.yview);scroll.pack(side='right',fill='y');self.tree.configure(yscrollcommand=scroll.set);self.tree.pack(fill='both',expand=True)
        from row_hover import add_row_hover
        self.hover=add_row_hover(self.tree)
        if editable:
            if not self.shared:self.tree.bind('<Button-3>',self.context);self.tree.bind('<Double-1>',lambda e:self.edit())
            self.setup_drag()
        self.reload()
    def setup_drag(self):
        self.dragged=None
        def target_at(event):
            if not (0<=event.x<self.tree.winfo_width() and 0<=event.y<self.tree.winfo_height()):return ''
            target=self.tree.identify_row(event.y)
            if target.startswith('oligo:'):target=self.tree.parent(target)
            if target!='oligoroot' and not target.startswith('folder:'):return ''
            if self.dragged and self.dragged[0]=='folder':
                old=self.dragged[1]
                if target=='folder:'+old or target.startswith('folder:'+old+'/'):return ''
            return target
        def down(event):
            self.dragged=None
            row=self.tree.identify_row(event.y)
            if 'indicator' in self.tree.identify_element(event.x,event.y):return
            if row.startswith('oligo:'):
                if row not in self.tree.selection():self.tree.selection_set(row)
                self.dragged=('oligos',self.selected(),event.x,event.y,False)
            elif row.startswith('folder:'):
                self.dragged=('folder',row[7:],event.x,event.y,False)
        def motion(event):
            if not self.dragged:return
            kind,items,x,y,active=self.dragged
            if not active and abs(event.x-x)+abs(event.y-y)<=7:return
            self.dragged=(kind,items,x,y,True);self.tree.configure(cursor='hand2')
            from drag_feedback import cue
            target=target_at(event);cue(self.tree).show(target)
            if target:self.tree.item(target,open=True)
            if event.y<20:self.tree.yview_scroll(-1,'units')
            elif event.y>self.tree.winfo_height()-20:self.tree.yview_scroll(1,'units')
            return 'break'
        def up(event):
            from drag_feedback import cue
            state=self.dragged;target=target_at(event)
            cue(self.tree).clear();self.dragged=None;self.tree.configure(cursor='')
            if not state or not state[4]:return
            if not target:return 'break'
            try:
                store=store_for(self.app)
                if state[0]=='folder':
                    old=state[1];new=(target[7:]+'/' if target.startswith('folder:') else '')+old.rsplit('/',1)[-1]
                    if new!=old:store.rename_folder(old,new)
                    selected=['folder:'+new]
                else:
                    folder=target[7:] if target.startswith('folder:') else 'Sem pasta'
                    for r in state[1]:store.put(dict(r,folder=folder))
                    selected=['oligo:'+r['id'] for r in state[1]]
                self.reload()
                for node in selected:
                    if self.tree.exists(node):self.tree.selection_add(node)
                if selected and self.tree.exists(selected[0]):self.tree.see(selected[0])
                owner=getattr(self.app,'owner',self.app)
                if hasattr(owner,'status'):owner.status.set('Oligos/pasta movidos na biblioteca.')
            except Exception as e:messagebox.showerror('Mover oligos',str(e),parent=self)
            return 'break'
        def cancel(event=None):
            from drag_feedback import cue
            self.dragged=None;self.tree.configure(cursor='');cue(self.tree).clear()
        self.tree.bind('<Escape>',cancel,add='+')
        self.tree.bind('<ButtonPress-1>',down,add='+');self.tree.bind('<B1-Motion>',motion,add='+');self.tree.bind('<ButtonRelease-1>',up,add='+')
    def reload(self,collapse=False):
        def opened_nodes(parent='oligoroot'):
            if not self.tree.exists(parent):return set()
            result={parent} if self.tree.item(parent,'open') else set()
            for node in self.tree.get_children(parent):result.update(opened_nodes(node))
            return result
        opened=set() if collapse else opened_nodes()
        if self.tree.exists('oligoroot'):self.tree.delete('oligoroot')
        store=store_for(self.app);self.rows={r['id']:r for r in store.all()}
        from library_icons import badge
        self.tree.insert('','end',iid='oligoroot',text='Oligos',image=badge(self,'folder'),open='oligoroot' in opened)
        def folder(name):
            iid='folder:'+name
            if self.tree.exists(iid):return iid
            parent=folder(name.rsplit('/',1)[0]) if '/' in name else 'oligoroot'
            self.tree.insert(parent,'end',iid=iid,text=name.rsplit('/',1)[-1],image=badge(self,'folder'),open=iid in opened);return iid
        for name in store.folders():folder(name)
        for r in self.rows.values():self.tree.insert(folder(r['folder']),'end',iid='oligo:'+r['id'],text=r['name'],image=badge(self,'oligo'),values=(len(r['sequence']),))
    def selected(self):return [self.rows[i[6:]] for i in self.tree.selection() if i.startswith('oligo:')]
    def folder(self):
        ids=self.tree.selection()
        if not ids or ids[0]=='oligoroot':return 'Sem pasta'
        i=ids[0];return i[7:] if i.startswith('folder:') else self.rows[i[6:]]['folder']
    def edit(self):
        rows=self.selected()
        if len(rows)==1:OligoEdit(self.app,rows[0],on_saved=lambda r:self.reload())
    def context(self,event):
        row=self.tree.identify_row(event.y)
        if row and row not in self.tree.selection():self.tree.selection_set(row)
        menu=tk.Menu(self,tearoff=False)
        menu.add_command(label='Adicionar oligo…',command=lambda:OligoEdit(self.app,{'folder':self.folder()},on_saved=lambda r:self.reload()))
        menu.add_command(label='Adicionar pasta…',command=self.new_folder)
        menu.add_separator();menu.add_command(label='Editar oligo…',command=self.edit,state='normal' if len(self.selected())==1 else 'disabled')
        menu.add_command(label='Mover oligos…',command=self.move,state='normal' if self.selected() else 'disabled')
        menu.add_command(label='Excluir oligos…',command=self.delete,state='normal' if self.selected() else 'disabled')
        if row.startswith('folder:'):
            menu.add_separator();menu.add_command(label='Renomear pasta…',command=self.rename_folder);menu.add_command(label='Enviar pasta à lixeira…',command=self.delete_folder)
        menu.add_separator();menu.add_command(label='Importar FASTA / JSON…',command=self.import_rows);menu.add_command(label='Exportar oligos…',command=self.export_rows)
        try:menu.tk_popup(event.x_root,event.y_root)
        finally:menu.grab_release()
    def new_folder(self):
        name=simpledialog.askstring('Nova pasta de oligos','Nome (use / para subpastas):',parent=self)
        if name:
            try:store_for(self.app).add_folder(name);self.reload()
            except Exception as e:messagebox.showerror('Oligos',str(e),parent=self)
    def rename_folder(self):
        old=self.folder();name=simpledialog.askstring('Renomear pasta','Novo caminho:',initialvalue=old,parent=self)
        if name and name!=old:
            try:store_for(self.app).rename_folder(old,name);self.reload()
            except Exception as e:messagebox.showerror('Oligos',str(e),parent=self)
    def delete_folder(self):
        try:store_for(self.app).remove_folder(self.folder());self.reload()
        except Exception as e:messagebox.showerror('Oligos',str(e),parent=self)
    def move(self):
        rows=self.selected();win=tk.Toplevel(self);win.title('Mover iniciadores');win.geometry('380x120');value=tk.StringVar(value=self.folder());ttk.Combobox(win,textvariable=value,values=store_for(self.app).folders(),state='readonly',width=40).pack(padx=12,pady=15)
        def apply():
            for r in rows:store_for(self.app).put(dict(r,folder=value.get()))
            self.reload();win.destroy()
        ttk.Button(win,text='Mover',command=apply).pack()
    def delete(self):
        rows=self.selected()
        if rows and messagebox.askyesno('Excluir oligos',f'Excluir {len(rows)} iniciador(es)?',parent=self):store_for(self.app).delete([r['id'] for r in rows]);self.reload()
    def import_rows(self):
        path=filedialog.askopenfilename(parent=self,filetypes=[('Oligos','*.fasta *.fa *.json')])
        if path:
            try:store_for(self.app).import_items([r if path.lower().endswith('.json') else dict(r,folder=self.folder()) for r in import_file(path)]);self.reload(collapse=True)
            except Exception as e:messagebox.showerror('Importação',str(e),parent=self)
    def export_rows(self):
        path=filedialog.asksaveasfilename(parent=self,defaultextension='.json',filetypes=[('JSON','*.json'),('FASTA','*.fasta')])
        if path:export_file(self.selected() or list(self.rows.values()),path)

class OligoEdit(tk.Toplevel):
    def __init__(self,app,initial=None,on_saved=None):
        super().__init__(app);self.app=app;self.initial=initial or {};self.on_saved=on_saved;self.title('Editar iniciador' if self.initial.get('id') else 'Adicionar iniciador');self.geometry('560x260');self.fields={}
        body=ttk.Frame(self,padding=12);body.pack(fill='both',expand=True);body.columnconfigure(1,weight=1)
        for i,(key,label) in enumerate([('name','Nome'),('sequence','Sequência 5′ → 3′'),('folder','Pasta'),('note','Observações')]):
            ttk.Label(body,text=label).grid(row=i,column=0,sticky='w',pady=6);v=tk.StringVar(value=self.initial.get(key,'Sem pasta' if key=='folder' else ''));self.fields[key]=v
            widget=ttk.Combobox(body,textvariable=v,values=store_for(app).folders(),state='readonly') if key=='folder' else ttk.Entry(body,textvariable=v)
            widget.grid(row=i,column=1,sticky='ew',padx=8)
        ttk.Button(body,text='Salvar',command=self.save).grid(row=4,column=1,sticky='e',pady=10)
    def save(self):
        try:
            row=store_for(self.app).put(dict(id=self.initial.get('id'),**{k:v.get() for k,v in self.fields.items()}));refresh_library(self.app)
            if self.on_saved:self.on_saved(row)
            self.destroy()
        except Exception as e:messagebox.showerror('Iniciador',str(e),parent=self)

class OligoPicker(tk.Toplevel):
    def __init__(self,app,on_pick):
        super().__init__(app);self.title('Selecionar iniciadores');self.geometry('510x390');self.minsize(380,280);self.on_pick=on_pick
        ttk.Label(self,text='Iniciadores cadastrados no programa · selecione nas pastas',padding=10).pack(fill='x');self.library=OligoTree(self,app,height=9);self.library.pack(fill='both',expand=True,padx=10)
        ttk.Button(self,text='Usar selecionados',command=self.pick).pack(anchor='e',padx=10,pady=10)
    def pick(self):
        rows=self.library.selected()
        if rows:self.on_pick(rows);self.destroy()
