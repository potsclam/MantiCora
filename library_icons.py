# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Small original folder and format badges, native Tk images."""
import tkinter as tk
from pathlib import Path
COLORS={'folder':'#dfa63b','FASTA':'#389870','GB':'#6776c3','FASTQ':'#bf7b37','AB1':'#b95b94','SEQ':'#5c93b4','oligo':'#369ca4'}
COLORS.update({'Proteína':'#af687f','Alinhamento':'#398cab','Montagem':'#bd8138','Árvore':'#458b60','ModelFinder':'#8863b6'})
def file_kind(d):
    analysis=getattr(d,'analysis',None) or {}
    kind=analysis.get('kind')
    if kind=='alignment':return 'Alinhamento'
    if kind=='assembly':return 'Montagem'
    if kind=='phylogeny':return 'ModelFinder' if analysis.get('result',{}).get('kind')=='report' else 'Árvore'
    if d.record.annotations.get('molecule_type')=='protein':return 'Proteína'
    ext=Path(d.source).suffix.lower()
    return {'.gb':'GB','.gbk':'GB','.genbank':'GB','.fa':'FASTA','.fas':'FASTA','.fasta':'FASTA','.fna':'FASTA','.fastq':'FASTQ','.fq':'FASTQ','.ab1':'AB1'}.get(ext,'SEQ')
def badge(widget,kind):
    root=widget.winfo_toplevel()
    if not hasattr(root,'_file_badges'):root._file_badges={}
    if kind in root._file_badges:return root._file_badges[kind]
    image=tk.PhotoImage(master=root,width=18,height=18);color=COLORS.get(kind,COLORS['SEQ'])
    if kind=='folder':image.put(color,to=(1,5,17,15));image.put(color,to=(2,3,8,6))
    else:
        image.put(color,to=(3,1,15,17))
        if kind=='Alinhamento':
            for y in (5,8,11):
                image.put('white',to=(5,y,13,y+1));image.put(color,to=(8,y,9,y+1))
            image.put('#ffe29a',to=(10,4,11,13))
        elif kind=='Montagem':
            for x,y,end in ((5,5,10),(8,8,13),(6,11,12)):image.put('white',to=(x,y,end,y+2))
        elif kind=='Árvore':
            for rect in ((5,8,8,9),(7,4,8,13),(7,4,13,5),(7,12,13,13),(10,8,11,13),(10,8,13,9)):image.put('white',to=rect)
        elif kind=='ModelFinder':
            for rect in ((5,10,7,14),(8,7,10,14),(11,4,13,14)):image.put('white',to=rect)
        else:
            for y in (5,8,11):image.put('white',to=(5,y,13,y+1))
            if kind=='AB1':image.put('#ffd575',to=(8,3,10,15))
    root._file_badges[kind]=image;return image
