# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Move library documents with a left-button drag; never move source files."""
from tooltips import Tooltip
from drag_feedback import cue

def setup_document_drag(app):
    app._document_drag=None
    def start(event):
        if event.state&5:return
        row=event.widget.identify_row(event.y)
        if event.widget is app.foldertree:
            if not row.startswith('doc:'):return
            docs=[app.docs[int(row[4:])]]
        else:
            if not row:return
            if row not in app.table.selection():app.table.selection_set(row)
            docs=app.selected_documents()
        app._document_drag=(docs,event.x_root,event.y_root,False)
    def motion(event):
        state=app._document_drag
        if not state:return
        docs,x,y,active=state
        if abs(event.x_root-x)+abs(event.y_root-y)<7:return
        app._document_drag=(docs,x,y,True);app.configure(cursor='hand2')
        tree=app.foldertree;px=event.x_root-tree.winfo_rootx();py=event.y_root-tree.winfo_rooty();target=tree.identify_row(py) if 0<=px<tree.winfo_width() and 0<=py<tree.winfo_height() else ''
        if target.startswith('doc:'):target=app.docs[int(target[4:])].folder
        cue(tree).show(target if target in app.folders else '')
    def finish(event):
        cue(app.foldertree).clear()
        state=app._document_drag;app._document_drag=None;app.configure(cursor='')
        if not state or not state[3]:return
        tree=app.foldertree;x=event.x_root-tree.winfo_rootx();y=event.y_root-tree.winfo_rooty()
        if not (0<=x<tree.winfo_width() and 0<=y<tree.winfo_height()):return
        target=tree.identify_row(y)
        if target.startswith('doc:'):target=app.docs[int(target[4:])].folder
        if target in app.folders:
            for d in state[0]:d.folder=target
            app.library_dirty=True;app.active_folder=target;app.build_folders();app.refresh();app.status.set('Sequências movidas para '+target)
        return 'break'
    for widget in (app.table,app.table.details,app.foldertree):
        widget.bind('<ButtonPress-1>',start,add='+');widget.bind('<B1-Motion>',motion,add='+');widget.bind('<ButtonRelease-1>',finish,add='+')
    def cancel(event=None):
        app._document_drag=None;app.configure(cursor='');cue(app.foldertree).clear()
    app.bind('<Escape>',cancel,add='+')
    def open_tree(event):
        row=app.foldertree.identify_row(event.y)
        if row.startswith('protein:'):return __import__('protein_library').open_node(app,row)
        if row.startswith('oligo:'):app.oligo_library.edit();return 'break'
        if row.startswith('doc:'):app.current=int(row[4:]);app.open_sequence_window();return 'break'
    app.foldertree.bind('<Double-1>',open_tree)
    Tooltip(app.table,'Arraste uma ou mais sequências para a pasta desejada na biblioteca. Dois cliques abrem edição e mapa.')
