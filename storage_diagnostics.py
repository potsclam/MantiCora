# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Opt-in packaged-runtime diagnostic; writes only into the requested test directory."""
import os,json,traceback,warnings
from pathlib import Path

def storage_check(folder):
    folder=Path(folder).resolve();folder.mkdir(parents=True,exist_ok=True);os.environ['LOCALAPPDATA']=str(folder/'settings');os.environ.pop('MANTICORA_LIBRARY_DB',None)
    result={};app=None
    try:
        warnings.simplefilter('ignore')
        from app import App
        from core import read_documents,Document
        from Bio.Seq import Seq
        from Bio.SeqRecord import SeqRecord
        app=App(library_path=folder/'library.sqlite3');app.withdraw()
        app.docs=read_documents(folder/'input.seqstudio.json') if (folder/'input.seqstudio.json').exists() else [Document(SeqRecord(Seq('ACGT'*50),id='Teste de salvamento'),folder='Teste/Subpasta')]
        app.folders={d.folder for d in app.docs};assert app.save_library(),getattr(app,'last_save_error','save failed')
        count=len(app.docs);app.destroy();app=None
        from library_store import LibraryStore
        loaded,folders=LibraryStore(folder/'library.sqlite3').load();assert len(loaded)==count
        result={'ok':True,'documents':count,'folders':len(folders),'path':str(folder/'library.sqlite3')}
    except Exception:result={'ok':False,'error':traceback.format_exc()}
    finally:
        if app is not None:app.destroy()
        (folder/'storage_check.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
