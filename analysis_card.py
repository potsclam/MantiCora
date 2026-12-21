# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Portable analysis provenance and explicit, reviewable replay."""
import base64,copy,hashlib,json,platform,zlib
from datetime import datetime,timezone
from pathlib import Path

def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def pack(value):return base64.b64encode(zlib.compress(json.dumps(value,ensure_ascii=False).encode())).decode()
def unpack(value):return json.loads(zlib.decompress(base64.b64decode(value)))

def begin(win,indices,params):
    from core import project_data
    from app import VERSION
    from engines_api import locate,ROOT
    records=[win.records[i] for i in indices]
    docs=[win.docs[i] for i in indices] if win.docs else []
    card=dict(schema=1,id=win.runner.folder.name,created=datetime.now(timezone.utc).isoformat(),kind=win.kind,
              parent=getattr(win,'repeat_parent',None),parameters=copy.deepcopy(params),manticora=VERSION,
              python=platform.python_version(),platform=platform.platform(),engines={},external_inputs=[],
              inputs=[dict(name=r.id,length=len(r),sha256=hashlib.sha256(str(r.seq).encode()).hexdigest(),
                           uid=docs[i].uid if docs else None) for i,r in enumerate(records)],
              snapshot=pack(project_data(docs) if docs else {'records':[{'name':r.id,'sequence':str(r.seq)} for r in records]}))
    names=[]
    if win.kind=='alignment' or params.get('prealign'):names.append('mafft')
    if win.kind in ('tree','automation'):names.append('mrbayes' if params['method']=='MrBayes' else 'iqtree')
    if 'CAP3' in params.get('assembler',''):names.append('cap3')
    if params.get('assembler','').startswith('Guiada'):names.append('blast')
    catalog=ROOT/'DEPENDENCIAS.json'
    known=json.loads(catalog.read_text(encoding='utf-8')).get('engines',[]) if catalog.exists() else []
    for name in names:
        try:
            p=locate(name);sha=digest(p);match=next((v for v in known if v['name']==name and v.get('sha256')==sha),{})
            card['engines'][name]=dict(path=str(p),sha256=sha,version=match.get('version','Não identificada; binário registrado por SHA256'))
        except Exception as e:card['engines'][name]={'error':str(e)}
    for key in ('r1','r2'):
        if params.get(key):
            p=Path(params[key]);card['external_inputs'].append(dict(key=key,path=str(p),sha256=digest(p)))
    if 'SPAdes' in params.get('assembler',''):
        if 'Windows' in params['assembler']:
            from spades_native import provenance
            card['engines']['spades']=provenance()
        else:card['engines']['spades']={'version':'Não identificada (WSL externo)','path':params.get('spades'),'distro':params.get('distro')}
    card['snapshot_sha256']=hashlib.sha256(card['snapshot'].encode()).hexdigest()
    win.runner.card=card
    save(win.runner)
    return card

def save(runner):
    card=getattr(runner,'card',None)
    if not card:return
    card['status']=copy.deepcopy(runner.run_state)
    commands=runner.folder/'commands.jsonl'
    card['commands']=[json.loads(s) for s in commands.read_text(encoding='utf-8').splitlines() if s.strip()] if commands.exists() else []
    p=runner.folder/'analysis_card.json';tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(card,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(p)

def repeat(app,card):
    from analysis_windows import AnalysisWindow
    from library_store import unpack as load_documents
    from Bio.Seq import Seq
    from Bio.SeqRecord import SeqRecord
    for item in card.get('external_inputs',[]):
        if not Path(item['path']).is_file() or digest(item['path'])!=item['sha256']:
            raise ValueError('Arquivo externo ausente ou alterado: '+item['path']+'\nRestaure o arquivo original antes de repetir.')
    if card.get('snapshot_sha256') and hashlib.sha256(card['snapshot'].encode()).hexdigest()!=card['snapshot_sha256']:
        raise ValueError('A cópia das entradas não corresponde à assinatura registrada.')
    value=unpack(card['snapshot']);p=card['parameters']
    if 'documents' in value:
        docs,_=load_documents(value)
        # Never reattach old snapshots over edited live documents.
        import uuid
        ref_index=next((i for i,d in enumerate(docs) if d.uid==p.get('reference_uid')),None)
        for doc in docs:doc.uid=uuid.uuid4().hex
        win=AnalysisWindow(app,card['kind'],source_documents=docs,method=p.get('method','ML'))
    else:
        records=[SeqRecord(Seq(r['sequence']),id=r['name'],description='') for r in value['records']]
        win=AnalysisWindow(app,card['kind'],records=records,source_documents=[],method=p.get('method','ML'))
    if 'documents' in value and ref_index is not None and hasattr(win,'reference_choices'):
        win.reference_choice.set(next(k for k,v in win.reference_choices.items() if v==docs[ref_index].uid))
    aliases={'bootstrap':'boot'}
    for key,value in p.items():
        target=getattr(win,aliases.get(key,key),None)
        if hasattr(target,'set'):target.set(value)
        if key in win.values:win.values[key].set(value)
    for key,value in p.get('phylo_options',{}).items():
        if key in getattr(win,'phylo_vars',{}):win.phylo_vars[key].set(value)
    code=p.get('phylo_options',{}).get('custom_code')
    if code:
        win.custom_code.delete('1.0','end');win.custom_code.insert('1.0',code);win.use_custom_code.set(True)
    win.repeat_parent=card['id'];win.activity.set('Repetição das entradas originais · revise e clique Executar. Ferramentas atuais serão usadas.')
    return win

def show(app,card=None,folder=None):
    import tkinter as tk
    from tkinter import ttk,messagebox,filedialog
    if card is None and folder:
        p=Path(folder)/'analysis_card.json'
        if p.exists():card=json.loads(p.read_text(encoding='utf-8'))
    if not card:
        messagebox.showinfo('Ficha da análise','Esta execução anterior não tem ficha completa. Consulte parâmetros e logs na pasta original.',parent=app);return
    win=tk.Toplevel(app);win.title('Ficha da análise · '+card['id']);win.geometry('800x610')
    book=ttk.Notebook(win);book.pack(fill='both',expand=True,padx=8,pady=8)
    sections={'Resumo':{k:v for k,v in card.items() if k not in ('snapshot','parameters','inputs','commands','engines')},'Entradas':card['inputs'],'Parâmetros':card['parameters'],'Versões / comandos':{'engines':card['engines'],'commands':card.get('commands',[])}}
    for name,value in sections.items():
        frame=ttk.Frame(book);book.add(frame,text=name);text=tk.Text(frame,wrap='word',font=('Consolas',9));scroll=ttk.Scrollbar(frame,command=text.yview);scroll.pack(side='right',fill='y');text.configure(yscrollcommand=scroll.set);text.pack(fill='both',expand=True);text.insert('end',json.dumps(value,ensure_ascii=False,indent=2));text.configure(state='disabled')
    def again():
        try:repeat(app,card)
        except Exception as e:messagebox.showerror('Repetir análise',str(e),parent=win)
    def export():
        p=filedialog.asksaveasfilename(parent=win,initialfile='ficha_'+card['id']+'.json',defaultextension='.json')
        if p:Path(p).write_text(json.dumps({k:v for k,v in card.items() if k!='snapshot'},ensure_ascii=False,indent=2),encoding='utf-8')
    bar=ttk.Frame(win,padding=8);bar.pack(fill='x');ttk.Button(bar,text='Repetir · revisar configurações…',command=again).pack(side='left');ttk.Button(bar,text='Exportar ficha JSON…',command=export).pack(side='left',padx=8)
    return win
