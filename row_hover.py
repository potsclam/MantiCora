# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Lightweight row hover: update only when the pointed row changes."""
def add_row_hover(*trees):
    current=[None]
    for tree in trees:tree.tag_configure('row_hover',background='#e7e9ec')
    def clear(event=None):
        row=current[0]
        if row:
            for tree in trees:
                if tree.exists(row):tree.item(row,tags=tuple(t for t in tree.item(row,'tags') if t!='row_hover'))
        current[0]=None
    def motion(event):
        row=event.widget.identify_row(event.y)
        if row==current[0] and all(not tree.exists(row) or 'row_hover' in tree.item(row,'tags') for tree in trees):return
        clear()
        if not row:return
        current[0]=row
        for tree in trees:
            if tree.exists(row):
                tags=tuple(tree.item(row,'tags'))
                if 'drop_target' not in tags:tree.item(row,tags=tags+('row_hover',))
    for tree in trees:
        tree.bind('<Motion>',motion,add='+');tree.bind('<Leave>',clear,add='+')
    return motion,clear
