# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Transactional library with revision merge, recovery logging and bounded snapshots."""
import json,sqlite3,zlib,os,io,copy,time,uuid
from pathlib import Path
from datetime import datetime,timezone
from Bio import SeqIO
from core import Document,project_data

def unpack(data):
    docs=[]
    for x in data['documents']:
        r=SeqIO.read(io.StringIO(x['genbank']),'genbank');r.id=x.get('record_id',r.id);r.name=x.get('record_name',r.name)
        if x.get('qualities') is not None:r.letter_annotations['phred_quality']=x['qualities']
        r.annotations['seqstudio_edits']=x.get('edits',[])
        r.annotations.update(x.get('manticora_metadata',{}))
        if x.get('molecule_type'):r.annotations['molecule_type']=x['molecule_type']
        if x.get('trim') is not None:r.annotations['seqstudio_trim']=x['trim']
        d=Document(r,x.get('source',''),x.get('trace'),x.get('origins',[]),x.get('history',[]));d.folder=x.get('folder','Sem pasta');d.uid=x.get('uid',d.uid);d.base_ids=x.get('base_ids',d.base_ids);d.next_base_id=x.get('next_base_id',d.next_base_id);d.orientation=x.get('orientation',1);d.analysis=x.get('analysis');d.modified_at=x.get('modified_at',d.modified_at);d.__post_init__();docs.append(d)
    return docs,set(data.get('folders',[]))

def merge(base,local,remote):
    """Three-way merge; conflicting versions survive as a separately labelled copy."""
    maps=[{d['uid']:d for d in x.get('documents',[])} for x in (base,local,remote)];b,l,r=maps;merged=[];conflicts=0
    for uid in dict.fromkeys([*l,*r]):
        old,left,right=b.get(uid),l.get(uid),r.get(uid)
        if left==old:value=right
        elif right==old or left==right:value=left
        else:
            value=left or right
            if left and right:
                other=copy.deepcopy(right);other['uid']=uuid.uuid4().hex;other['record_id']+=' (versão de outra janela)';other['folder']='Recuperação de conflitos'
                # Keep the complete remote project snapshot in backups for linked-source conflicts.
                merged.append(other)
            conflicts+=1
        if value is not None:merged.append(value)
    folders=(set(remote.get('folders',[]))|set(local.get('folders',[]))) - (set(base.get('folders',[]))-set(local.get('folders',[]))-set(remote.get('folders',[])))
    return dict(local,documents=merged,folders=sorted(folders|{x['folder'] for x in merged})),conflicts

class LibraryStore:
    def __init__(self,path=None):
        from library_recovery import selected_path,default_path
        self.path=selected_path(Path(path) if path else default_path());self.path.parent.mkdir(parents=True,exist_ok=True)
        with sqlite3.connect(self.path) as db:
            db.execute('CREATE TABLE IF NOT EXISTS library(id INTEGER PRIMARY KEY,revision INTEGER NOT NULL,payload BLOB NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS backups(id INTEGER PRIMARY KEY AUTOINCREMENT,created TEXT NOT NULL,revision INTEGER NOT NULL,payload BLOB NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS trash(id TEXT PRIMARY KEY,created TEXT NOT NULL,label TEXT NOT NULL,payload BLOB NOT NULL)')
        self.revision=0;self.base={'documents':[],'folders':[]};self.last_backup=0;self.conflicts=0
    def load(self):
        with sqlite3.connect(self.path) as db:row=db.execute('SELECT revision,payload FROM library WHERE id=1').fetchone()
        if not row:return [],set()
        data=json.loads(zlib.decompress(row[1]));docs,folders=unpack(data);self.revision=row[0];self.base=copy.deepcopy(data);return docs,folders
    def save(self,docs,folders,oligos=None,oligo_folders=None,proteins=None):
        self.conflicts=0
        data=project_data(docs,folders)
        if oligos is not None:data['oligos']=oligos
        if proteins is not None:data['proteins']=proteins
        if oligo_folders is not None:data['oligo_folders']=oligo_folders
        merged=False
        with sqlite3.connect(self.path,timeout=10) as db:
            db.execute('BEGIN IMMEDIATE');row=db.execute('SELECT revision,payload FROM library WHERE id=1').fetchone();current=row[0] if row else 0
            if current!=self.revision:
                remote=json.loads(zlib.decompress(row[1]));data,self.conflicts=merge(self.base,data,remote);merged=True
            if row and (data.get('proteins')!=self.base.get('proteins') or data.get('oligos')!=self.base.get('oligos') or merged or time.time()-self.last_backup>300 or len(data['documents'])!=len(self.base.get('documents',[])) or set(data['folders'])!=set(self.base.get('folders',[]))):
                db.execute('INSERT INTO backups(created,revision,payload) VALUES(?,?,?)',(datetime.now(timezone.utc).isoformat(),current,row[1]));self.last_backup=time.time()
                db.execute('DELETE FROM backups WHERE id NOT IN (SELECT id FROM backups ORDER BY id DESC LIMIT 50)')
            payload=zlib.compress(json.dumps(data,ensure_ascii=False).encode('utf-8'));revision=current+1
            db.execute('INSERT OR REPLACE INTO library VALUES(1,?,?)',(revision,payload))
        self.revision=revision;self.base=copy.deepcopy(data)
        return unpack(data) if merged else None
    def save_prepared(self,data):
        """Worker-only transaction on a detached snapshot; merge remains explicit."""
        payload=zlib.compress(json.dumps(data,ensure_ascii=False).encode('utf-8'))
        with sqlite3.connect(self.path,timeout=10) as db:
            db.execute('BEGIN IMMEDIATE');row=db.execute('SELECT revision,payload FROM library WHERE id=1').fetchone();current=row[0] if row else 0
            if current!=self.revision:raise RuntimeError('Biblioteca alterada por outra janela; salvamento será conciliado.')
            if row and (data.get('proteins')!=self.base.get('proteins') or time.time()-self.last_backup>300 or len(data['documents'])!=len(self.base.get('documents',[])) or data.get('folders')!=self.base.get('folders') or data.get('oligos')!=self.base.get('oligos')):
                db.execute('INSERT INTO backups(created,revision,payload) VALUES(?,?,?)',(datetime.now(timezone.utc).isoformat(),current,row[1]));self.last_backup=time.time()
                db.execute('DELETE FROM backups WHERE id NOT IN (SELECT id FROM backups ORDER BY id DESC LIMIT 50)')
            db.execute('INSERT OR REPLACE INTO library VALUES(1,?,?)',(current+1,payload))
        self.revision=current+1;self.base=data;self.conflicts=0

    def checkpoint(self):
        with sqlite3.connect(self.path) as db:
            row=db.execute('SELECT revision,payload FROM library WHERE id=1').fetchone()
            if row:db.execute('INSERT INTO backups(created,revision,payload) VALUES(?,?,?)',(datetime.now(timezone.utc).isoformat(),row[0],row[1]))

    def backup_before_update(self,version):
        marker=self.path.with_suffix('.version')
        previous=marker.read_text(encoding='utf-8').strip() if marker.exists() else ''
        if previous!=version:
            # SQLite backup API includes committed journal contents; never copy a live DB raw.
            target=self.path.parent/('before_update_'+version+'.sqlite3')
            if not target.exists():
                with sqlite3.connect(self.path) as src,sqlite3.connect(target) as dest:src.backup(dest)
            self.checkpoint();marker.write_text(version,encoding='utf-8')

    def snapshots(self):
        with sqlite3.connect(self.path) as db:return db.execute('SELECT id,created,revision FROM backups ORDER BY id DESC').fetchall()
    def snapshot(self,key):
        with sqlite3.connect(self.path) as db:row=db.execute('SELECT payload FROM backups WHERE id=?',(key,)).fetchone()
        return json.loads(zlib.decompress(row[0]))
    def put_trash(self,label,data):
        with sqlite3.connect(self.path) as db:db.execute('INSERT INTO trash VALUES(?,?,?,?)',(uuid.uuid4().hex,datetime.now(timezone.utc).isoformat(),label,zlib.compress(json.dumps(data,ensure_ascii=False).encode('utf-8'))))
    def trash(self):
        with sqlite3.connect(self.path) as db:return db.execute('SELECT id,created,label FROM trash ORDER BY created DESC').fetchall()
    def restore_trash(self,key):
        with sqlite3.connect(self.path) as db:row=db.execute('SELECT payload FROM trash WHERE id=?',(key,)).fetchone()
        return json.loads(zlib.decompress(row[0]))
    def delete_trash(self,key):
        with sqlite3.connect(self.path) as db:db.execute('DELETE FROM trash WHERE id=?',(key,))

def fingerprint(app):
    store=getattr(app,'oligo_store',None);oligos=tuple(tuple(r[k] for k in ('id','name','sequence','note','folder')) for r in store.all()) if store else ()
    proteins=tuple((d.uid,d.modified_at,d.folder) for d in getattr(app,'protein_bank',(None,[],set()))[1]);protein_folders=tuple(sorted(getattr(app,'protein_bank',(None,[],set()))[2]))
    return (proteins,protein_folders,oligos,tuple(sorted(app.folders)),tuple((d.uid,d.record.id,d.folder,id(d.record),len(d.history),len(d.record.features),d.dirty,d.modified_at) for d in app.docs))


def detached_project(docs,folders,baseline):
    """Reuse immutable saved documents; detach only entries changed since last commit."""
    current=project_data(docs,folders);previous={d['uid']:d for d in baseline.get('documents',[])}
    current['documents']=[previous[d['uid']] if d['uid'] in previous and d==previous[d['uid']] else copy.deepcopy(d) for d in current['documents']]
    return current

