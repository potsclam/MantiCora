# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Persistent oligos and ungapped IUPAC search; no hybridization prediction."""
import sqlite3,json,uuid,os,io
from datetime import datetime,timezone
from contextlib import contextmanager
from pathlib import Path
from Bio import SeqIO
from Bio.Seq import Seq
from Bio.SeqRecord import SeqRecord
from Bio.Data.IUPACData import ambiguous_dna_values
from core import clean_dna

def normalize(item):
    name=str(item.get('name','')).strip();sequence=clean_dna(str(item.get('sequence','')))
    if not name or len(name)>100:raise ValueError('Nome: de 1 a 100 caracteres.')
    if not 4<=len(sequence)<=120:raise ValueError('Oligo: de 4 a 120 bases IUPAC.')
    return dict(id=str(item.get('id') or uuid.uuid4().hex),name=name,sequence=sequence,note=str(item.get('note',''))[:4000],folder=str(item.get('folder','Sem pasta')).strip() or 'Sem pasta')

class OligoStore:
    def __init__(self,path=None):
        self.path=Path(path) if path else Path(os.environ.get('LOCALAPPDATA',Path.home()))/'MantiCora'/'oligos.sqlite3'
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS oligos(id TEXT PRIMARY KEY,name TEXT NOT NULL,sequence TEXT NOT NULL,note TEXT NOT NULL,folder TEXT NOT NULL DEFAULT \'Sem pasta\')')
            if 'folder' not in [r[1] for r in db.execute('PRAGMA table_info(oligos)')]:db.execute("ALTER TABLE oligos ADD COLUMN folder TEXT NOT NULL DEFAULT 'Sem pasta'")
            db.execute('CREATE TABLE IF NOT EXISTS oligo_trash(id TEXT PRIMARY KEY,created TEXT,label TEXT,payload TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS oligo_folders(name TEXT PRIMARY KEY)')
            db.execute("INSERT OR IGNORE INTO oligo_folders VALUES('Sem pasta')")
            db.execute('INSERT OR IGNORE INTO oligo_folders SELECT DISTINCT folder FROM oligos')
    @contextmanager
    def connect(self):
        db=sqlite3.connect(self.path)
        try:
            with db:yield db
        finally:db.close()
    def all(self):
        with self.connect() as db:return [dict(zip(['id','name','sequence','note','folder'],row)) for row in db.execute('SELECT id,name,sequence,note,folder FROM oligos ORDER BY name COLLATE NOCASE,id')]
    def put(self,item):
        row=normalize(item)
        with self.connect() as db:db.execute('INSERT INTO oligos(id,name,sequence,note,folder) VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,sequence=excluded.sequence,note=excluded.note,folder=excluded.folder',tuple(row[k] for k in ['id','name','sequence','note','folder']))
        return row
    def folders(self):
        with self.connect() as db:return sorted({r[0] for r in db.execute('SELECT name FROM oligo_folders')}|{r['folder'] for r in self.all()})
    def add_folder(self,name):
        name=name.strip().strip('/')
        if not name or any(not p.strip() for p in name.split('/')):raise ValueError('Nome de pasta inválido.')
        with self.connect() as db:db.execute('INSERT OR IGNORE INTO oligo_folders VALUES(?)',(name,))
    def rename_folder(self,old,new):
        new=new.strip().strip('/')
        if not new or new==old or new.startswith(old+'/'):raise ValueError('Destino inválido.')
        if new in self.folders():raise ValueError('Já existe uma pasta com esse nome.')
        with self.connect() as db:
            for folder in self.folders():
                if folder==old or folder.startswith(old+'/'):
                    target=new+folder[len(old):];db.execute('UPDATE oligos SET folder=? WHERE folder=?',(target,folder));db.execute('DELETE FROM oligo_folders WHERE name=?',(folder,));db.execute('INSERT OR IGNORE INTO oligo_folders VALUES(?)',(target,))
    def remove_folder(self,name):
        rows=[r for r in self.all() if r['folder']==name or r['folder'].startswith(name+'/')]
        folders=[f for f in self.folders() if f==name or f.startswith(name+'/')]
        with self.connect() as db:
            self._trash(db,'Pasta de oligos: '+name,rows,folders)
            db.executemany('DELETE FROM oligos WHERE id=?',[(r['id'],) for r in rows])
            db.executemany('DELETE FROM oligo_folders WHERE name=?',[(f,) for f in folders])
    def _trash(self,db,label,rows,folders=()):
        db.execute('INSERT INTO oligo_trash VALUES(?,?,?,?)',(uuid.uuid4().hex,datetime.now(timezone.utc).isoformat(),label,json.dumps({'rows':rows,'folders':list(folders)},ensure_ascii=False)))
    def delete(self,ids,to_trash=True):
        rows=[r for r in self.all() if r['id'] in ids]
        with self.connect() as db:
            if rows and to_trash:self._trash(db,f'{len(rows)} oligo(s)',rows)
            db.executemany('DELETE FROM oligos WHERE id=?',[(i,) for i in ids])
    def trash(self):
        with self.connect() as db:return db.execute('SELECT id,created,label FROM oligo_trash ORDER BY created DESC').fetchall()
    def restore_trash(self,key):
        with self.connect() as db:
            data=json.loads(db.execute('SELECT payload FROM oligo_trash WHERE id=?',(key,)).fetchone()[0])
            for r in data['rows']:
                if db.execute('SELECT 1 FROM oligos WHERE id=?',(r['id'],)).fetchone():r['id']=uuid.uuid4().hex;r['name']+=' (restaurado)'
                db.execute('INSERT INTO oligos VALUES(?,?,?,?,?)',tuple(r[k] for k in ['id','name','sequence','note','folder']))
            db.executemany('INSERT OR IGNORE INTO oligo_folders VALUES(?)',[(f,) for f in data['folders']]);db.execute('DELETE FROM oligo_trash WHERE id=?',(key,))
    def import_items(self,items):
        rows=[normalize(dict(item,id=uuid.uuid4().hex)) for item in items];seen={(r['name'],r['sequence'],r['note'],r['folder']) for r in self.all()};added=[]
        with self.connect() as db:
            for r in rows:
                key=(r['name'],r['sequence'],r['note'],r['folder'])
                if key in seen:continue
                db.execute('INSERT INTO oligos(id,name,sequence,note,folder) VALUES(?,?,?,?,?)',tuple(r[k] for k in ['id','name','sequence','note','folder']));seen.add(key);added.append(r)
        return added

def import_file(path):
    p=Path(path)
    if p.suffix.lower()=='.json':
        data=json.loads(p.read_text(encoding='utf-8-sig'))
        rows=data if isinstance(data,list) else data.get('oligos',data.get('primers',[]))
        if not isinstance(rows,list) or not rows:raise ValueError('JSON sem lista de oligos reconhecida.')
        return [normalize(r) for r in rows]
    with p.open(encoding='utf-8-sig') as handle:rows=[normalize(dict(name=r.id,sequence=str(r.seq),note=r.description[len(r.id):].strip())) for r in SeqIO.parse(handle,'fasta')]
    if not rows:raise ValueError('FASTA sem oligos.')
    return rows

def export_file(rows,path):
    if Path(path).suffix.lower()=='.json':Path(path).write_text(json.dumps({'format':'MantiCora-oligos-1','oligos':rows},ensure_ascii=False,indent=2),encoding='utf-8')
    else:
        with Path(path).open('w',encoding='utf-8') as handle:SeqIO.write([SeqRecord(Seq(r['sequence']),id=r['name'].replace(' ','_'),description=r['note']) for r in rows],handle,'fasta')

def search_motifs(sequence,primers,circular=False,strands=(1,-1),mode='average',threshold=75,best_only=False,exact3=0,region=None,region_mode='all',max_hits=2000,cancel=lambda:False):
    import numpy as np
    seq=clean_dna(sequence);n=len(seq)
    if mode not in ('average','min','max'):raise ValueError('Modo IUPAC inválido.')
    if not 0<=float(threshold)<=100 or not 0<=int(exact3)<=120:raise ValueError('Revise similaridade e tamanho da ponta 3′.')
    if not strands or set(strands)-{1,-1}:raise ValueError('Selecione uma ou ambas as fitas.')
    if region_mode not in ('all','inside','outside'):raise ValueError('Filtro de região inválido.')
    if region_mode!='all' and (not region or not 1<=region[0]<=region[1]<=n):raise ValueError('Intervalo deve estar dentro da sequência, começando em 1.')
    if not 1<=int(max_hits)<=20000:raise ValueError('Limite de resultados inválido.')
    sets={ord(k):set(v) for k,v in ambiguous_dna_values.items()};table=np.zeros((128,128))
    for a,x in sets.items():
        for b,y in sets.items():
            common=len(x&y);table[a,b]=bool(common) if mode=='max' else (len(x)==len(y)==common==1) if mode=='min' else common/(len(x)*len(y))
    coded=np.frombuffer(seq.encode('ascii'),dtype=np.uint8);hits=[];total=0
    for raw in primers:
        p=normalize(raw);m=len(p['sequence'])
        if exact3>m:raise ValueError('A ponta 3′ exigida é maior que '+p['name'])
        if m>n:continue
        count=n if circular else n-m+1;source=np.concatenate((coded,coded[:m-1])) if circular else coded;candidate=[]
        for strand in strands:
            if cancel():raise RuntimeError('Busca cancelada.')
            pattern=p['sequence'] if strand==1 else str(Seq(p['sequence']).reverse_complement());score=np.zeros(count);valid=np.ones(count,dtype=bool)
            for j,base in enumerate(pattern):
                if cancel():raise RuntimeError('Busca cancelada.')
                target=source[j:j+count];score+=table[ord(base),target]
                if exact3 and (j>=m-exact3 if strand==1 else j<exact3):valid&=(target==ord(base)) if base in 'ACGT' else False
            score*=100/m
            if region_mode!='all':
                inside=(np.arange(count)+1>=region[0])&(np.arange(count)+1<=region[1]);valid&=inside if region_mode=='inside' else ~inside
            if not best_only:valid&=score+1e-8>=threshold
            if best_only and valid.any():valid&=np.isclose(score,score[valid].max(),atol=1e-8,rtol=0)
            indices=np.flatnonzero(valid);candidate.append((strand,score,indices))
        best=max((float(score[idx].max()) for _,score,idx in candidate if len(idx)),default=-1)
        for strand,score,indices in candidate:
            if best_only:indices=indices[np.isclose(score[indices],best,atol=1e-8,rtol=0)]
            total+=len(indices)
            # Take top scores before bounding memory; coordinate breaks ties.
            order=np.lexsort((indices,-score[indices]))[:max_hits]
            for offset in indices[order]:
                a=int(offset);end=(a+m-1)%n+1
                hits.append(dict(primer_id=p['id'],name=p['name'],primer=p['sequence'],start=a+1,end=end,length=m,strand=strand,wrap=a+m>n,similarity=round(float(score[a]),2),three_prime=end if strand==1 else a+1))
            hits.sort(key=lambda h:(-h['similarity'],h['start'],h['name'],h['strand']));hits=hits[:max_hits]
    return dict(hits=hits,total=total,truncated=total>len(hits),parameters=dict(circular=circular,strands=list(strands),mode=mode,threshold=threshold,best_only=best_only,exact3=exact3,region=region,region_mode=region_mode,max_hits=max_hits))

def hit_parts(hit,n):
    a=hit['start']-1;b=a+hit['length']
    return [(a,n),(0,b-n)] if b>n else [(a,b)]
