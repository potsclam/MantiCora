# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""A visible arrow on the current valid drop destination."""
import tkinter as tk
class DropCue:
    def __init__(self,tree):
        self.tree=tree;self.row=None;self.label=tk.Label(tree,text='➜',fg='#176fc1',bg='#d7eafb',font=('Segoe UI',14,'bold'),borderwidth=0)
        tree.tag_configure('drop_arrow',background='#d7eafb')
    def show(self,row):
        self.clear()
        if not row or not self.tree.exists(row):return
        box=self.tree.bbox(row)
        if not box:return
        self.row=row;tags=list(self.tree.item(row,'tags'));self.tree.item(row,tags=tags+['drop_arrow']);self.label.place(x=1,y=box[1],width=23,height=box[3]);self.label.lift()
    def clear(self):
        if self.row and self.tree.exists(self.row):self.tree.item(self.row,tags=[t for t in self.tree.item(self.row,'tags') if t!='drop_arrow'])
        self.row=None;self.label.place_forget()

def cue(tree):
    if not hasattr(tree,'_drop_cue'):tree._drop_cue=DropCue(tree)
    return tree._drop_cue
