# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Compact common controls and scoped wheel handling."""
import tkinter.font as font

def install_style(app,style):
    for name in ['TkDefaultFont','TkTextFont','TkMenuFont','TkHeadingFont','TkCaptionFont']:
        try:font.nametofont(name).configure(size=9)
        except Exception:pass
    for orient in ['Vertical','Horizontal']:
        style.layout(orient+'.TScrollbar',[(orient+'.Scrollbar.trough',{'sticky':'ns' if orient=='Vertical' else 'we','children':[(orient+'.Scrollbar.thumb',{'expand':'1','sticky':'nswe'})]})])
        style.configure(orient+'.TScrollbar',width=9,arrowsize=9,background='#969b9f',troughcolor='#f4f5f6',borderwidth=0,relief='flat')
        style.map(orient+'.TScrollbar',background=[('active','#737b82')])

def bind_wheel(widget,canvas):
    def wheel(e):canvas.yview_scroll(-1 if e.delta>0 else 1,'units');return 'break'
    widget.bind('<MouseWheel>',wheel)
    for child in widget.winfo_children():bind_wheel(child,canvas)
