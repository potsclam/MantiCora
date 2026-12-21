# SPDX-License-Identifier: GPL-3.0-only
"""Separate local protein bank; translations retain nucleotide provenance."""
import tkinter as tk
from tkinter import ttk,filedialog,simpledialog,messagebox
from pathlib import Path
from Bio import SeqIO
from Bio.Seq import Seq
from Bio.SeqRecord import SeqRecord
from core import Document,feature_name
from library_store import LibraryStore
from app_paths import DATA_ROOT

def bank(app):
    app=getattr(app,'owner',app)
    if not hasattr(app,'protein_bank'):
        store=LibraryStore(DATA_ROOT/'proteins.sqlite3');docs,folders=store.load()
        app.protein_bank=(store,docs,folders)
    return app.protein_bank

def reload_tree(app):
    store,docs,folders=bank(app)
    from library_icons import badge
    tree=app.foldertree
    tree.insert('','end',iid='proteinroot',text='Proteínas',image=badge(app,'folder'),open=False)
    paths=set(folders)|{d.folder for d in docs}
    for path in list(paths):
        parts=path.split('/')
        paths.update('/'.join(parts[:i]) for i in range(1,len(parts)))
    for path in sorted(paths,key=lambda p:(p.count('/'),p.casefold())):
        parent='proteinfolder:'+path.rsplit('/',1)[0] if '/' in path else 'proteinroot'
        tree.insert(parent,'end',iid='proteinfolder:'+path,text=path.rsplit('/',1)[-1],image=badge(app,'folder'),open=False)
    for doc in docs:tree.insert('proteinfolder:'+doc.folder,'end',iid='protein:'+doc.uid,text=doc.record.id,image=badge(app,'Proteína'))

def translate_record(document,parts):
    features=[f for f in [*document.record.features,*getattr(document,'_orf_preview',[])] if f.type in ('CDS','ORF') and f.location and sorted((int(p.start),int(p.end)) for p in f.location.parts)==sorted(parts)]
    feature=features[0] if features else None
    nucleotide=feature.extract(document.record.seq) if feature else Seq(''.join(str(document.record.seq[a:b]) for a,b in parts))
    offset=int(feature.qualifiers.get('codon_start',['1'])[0])-1 if feature else 0
    table=int(feature.qualifiers.get('transl_table',['1'])[0]) if feature else 1
    nucleotide=nucleotide[offset:];remainder=len(nucleotide)%3
    usable=nucleotide[:len(nucleotide)-remainder] if remainder else nucleotide
    if not usable:raise ValueError('Selecione pelo menos um códon completo.')
    record=SeqRecord(usable.translate(table=table,to_stop=False),id=document.record.id+' — '+(feature_name(feature) if feature else 'tradução'),description=f'Tradução; código {table}; {remainder} nt terminais incompletos não traduzidos.')
    record.annotations.update(molecule_type='protein',manticora_protein_origin=dict(source_uid=document.uid,source_name=document.record.id,parts=parts,strand=feature.location.strand if feature else 1,codon_start=offset+1,table=table,remainder=remainder))
    return record

def translate_selection(app):
    document=app.require()
    if not document:return
    editor=app.sequence_editor;lo,hi=editor.selection();parts=getattr(editor,'selected_parts',[]) or [(lo,hi)]
    try:record=translate_record(document,parts)
    except Exception as e:messagebox.showerror('Traduzir seleção',str(e),parent=app);return
    win=tk.Toplevel(app);win.title('Traduzir e salvar proteína');win.geometry('680x330')
    ttk.Label(win,text=record.description,wraplength=640,padding=10).pack(fill='x')
    text=tk.Text(win,wrap='char',height=8,font=('Consolas',11));text.pack(fill='both',expand=True,padx=10);text.insert('1.0',str(record.seq));text.config(state='disabled')
    def save():
        name=simpledialog.askstring('Salvar proteína','Nome:',initialvalue=record.id,parent=win)
        if not name:return
        record.id=name;record.name=name
        owner=getattr(app,'owner',app);store,docs,folders=bank(owner)
        doc=Document(record,source=name+'.faa',folder='Proteínas');docs.append(doc);folders.add('Proteínas')
        store.save(docs,folders);owner.build_folders();win.destroy();open_protein(owner,doc)
    ttk.Button(win,text='Salvar no banco de proteínas',command=save).pack(pady=10)

def open_protein(app,doc):
    win=tk.Toplevel(app);win.title('Proteína · '+doc.record.id);win.geometry('760x440')
    ttk.Label(win,text=f'{doc.record.id} · {len(doc.record)} aa',padding=10).pack(anchor='w')
    text=tk.Text(win,wrap='char',font=('Consolas',11));text.pack(fill='both',expand=True,padx=10);text.insert('1.0',str(doc.record.seq));text.config(state='disabled')
    def export():
        path=filedialog.asksaveasfilename(parent=win,initialfile=doc.record.id+'.faa',defaultextension='.faa',filetypes=[('FASTA proteína','*.faa *.fasta')])
        if path:SeqIO.write(doc.record,path,'fasta')
    ttk.Button(win,text='Exportar FASTA…',command=export).pack(pady=8)

def open_node(app,node):
    doc=next((d for d in bank(app)[1] if 'protein:'+d.uid==node),None)
    if doc:return open_protein(app,doc)
