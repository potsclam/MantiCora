# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Portable phylogeny result documents; outputs survive removal of run folders."""
import base64,zlib,uuid,json,io,zipfile
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox

def named_mrbayes_outputs(folder,alignment_name):
    """Export aliases preserve the exact engine output and its annotations."""
    import re
    folder=Path(folder)
    stem=re.sub(r'[<>:"/\\|?*\x00-\x1f]','_',str(alignment_name)).strip(' .')[:150] or 'Alinhamento'
    for suffix in ('.fasta','.fas','.fa','.nexus','.nex'):
        if stem.lower().endswith(suffix):stem=stem[:-len(suffix)];break
    if stem.upper() in {'CON','PRN','AUX','NUL',*[f'COM{i}' for i in range(1,10)],*[f'LPT{i}' for i in range(1,10)]}:stem='_'+stem
    stem=stem or 'Alinhamento'
    names=[stem+'.bayes.con.tre',stem+'.nex']
    for source,name in zip(('bayes.con.tre','analysis.nex'),names):
        (folder/name).write_bytes((folder/source).read_bytes())
    return dict(alignment_name=alignment_name,primary_files=names)

def bundle(result):
    folder=Path(result['folder']);files={}
    for p in sorted(folder.iterdir()):
        if p.is_file() and p.name!='run_state.json':files[p.name]=base64.b64encode(zlib.compress(p.read_bytes())).decode('ascii')
    return dict(kind='phylogeny',sources=[],result=dict(result),files=files)

def data(meta,name):return zlib.decompress(base64.b64decode(meta['files'][name]))

def attach(app,result):
    from core import Document
    from Bio.Seq import Seq
    from Bio.SeqRecord import SeqRecord
    meta=result.pop('_archive',None) or bundle(result)
    uid=uuid.uuid5(uuid.NAMESPACE_URL,str(Path(result['folder']).resolve())+'/phylogeny').hex
    if not any(d.uid==uid for d in app.docs):
        method='ModelFinder' if result['kind']=='report' else 'MrBayes' if result.get('format')=='nexus' else 'IQ-TREE'
        doc=Document(SeqRecord(Seq('N'),id=method+' — '+result.get('model','resultado'),description='Arquivos de filogenia'));doc.uid=uid;doc.folder='Análises/Filogenia';doc.analysis=meta;app.docs.append(doc)
        app.folders.add(doc.folder);app.library_dirty=True;app.build_folders();app.refresh()
    return next(d for d in app.docs if d.uid==uid)

def open_files(app,doc):
    meta=doc.analysis;win=tk.Toplevel(app);win.title('Filogenia · '+doc.record.id);win.geometry('750x470')
    ttk.Label(win,text='Arquivos preservados na biblioteca · selecione para exportar',padding=10).pack(anchor='w')
    tree=ttk.Treeview(win,columns=('size',),show='tree headings',selectmode='extended');tree.heading('#0',text='Arquivo');tree.heading('size',text='Tamanho');tree.column('size',width=100);scroll=ttk.Scrollbar(win,command=tree.yview);scroll.pack(side='right',fill='y');tree.configure(yscrollcommand=scroll.set);tree.pack(fill='both',expand=True,padx=8)
    primary=[n for n in meta['result'].get('primary_files',[]) if n in meta['files']]
    for name in primary+[n for n in meta['files'] if n not in primary]:tree.insert('','end',iid=name,text=name,values=(f'{len(data(meta,name)):,} bytes',))
    if primary:tree.selection_set(primary);tree.see(primary[0])
    def export():
        names=tree.selection()
        if not names:return
        if len(names)==1:
            p=filedialog.asksaveasfilename(parent=win,initialfile=names[0])
            if p:Path(p).write_bytes(data(meta,names[0]))
        else:
            p=filedialog.askdirectory(parent=win,title='Exportar arquivos selecionados')
            if p:
                for name in names:
                    dest=Path(p)/name
                    if dest.exists() and not messagebox.askyesno('Substituir arquivo',f'Substituir {name}?',parent=win):continue
                    dest.write_bytes(data(meta,name))
    def export_zip():
        p=filedialog.asksaveasfilename(parent=win,defaultextension='.zip',initialfile='filogenia.zip')
        if p:
            with zipfile.ZipFile(p,'w',zipfile.ZIP_DEFLATED) as archive:
                for name in meta['files']:archive.writestr(name,data(meta,name))
    def tree_export():
        from engines_api import read_tree
        from Bio import Phylo
        import tempfile
        r=meta['result'];name=Path(r.get('tree','')).name
        if name not in meta['files']:return
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/name;p.write_bytes(data(meta,name));treeobj=read_tree(p,r['format'])
        mapping=json.loads(data(meta,'names.json')) if 'names.json' in meta['files'] else {}
        for leaf in treeobj.get_terminals():leaf.name=mapping.get(leaf.name,leaf.name)
        p=filedialog.asksaveasfilename(parent=win,defaultextension='.nwk',filetypes=[('Newick','*.nwk'),('NEXUS','*.nex')])
        if p:Phylo.write(treeobj,p,'nexus' if Path(p).suffix.lower()=='.nex' else 'newick')
    bar=ttk.Frame(win,padding=8);bar.pack(fill='x');ttk.Button(bar,text='Ficha / repetir…',command=lambda:__import__('analysis_card').show(app,meta['result'].get('provenance'))).pack(side='left');ttk.Button(bar,text='Exportar selecionados…',command=export).pack(side='left');ttk.Button(bar,text='Exportar tudo ZIP…',command=export_zip).pack(side='left',padx=5)
    if meta['result'].get('kind')=='report':ttk.Button(bar,text='Tabela de modelos…',command=lambda:__import__('model_results').show(app,doc)).pack(side='left')
    if meta['result'].get('tree'):ttk.Button(bar,text='Exportar árvore com nomes…',command=tree_export).pack(side='left')
    return win
