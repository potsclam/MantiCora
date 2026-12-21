# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""MantiCora: local sequence editing primitives; coordinates internally zero-based."""
from __future__ import annotations
import copy, io, json, math, uuid
from datetime import datetime,timezone
from dataclasses import dataclass, field
from pathlib import Path
from Bio import SeqIO
from Bio.Seq import Seq
from Bio.SeqFeature import SeqFeature, SimpleLocation, CompoundLocation

DNA = set('ACGTRYSWKMBDHVN')

def clean_dna(text):
    seq = ''.join(text.split()).upper().replace('U', 'T')
    bad = set(seq) - DNA
    if bad:
        raise ValueError('Símbolos não aceitos para DNA: ' + ', '.join(sorted(bad)))
    return seq

def feature_name(f):
    for key in ('label', 'gene', 'product', 'locus_tag'):
        if f.qualifiers.get(key):
            return f.qualifiers[key][0]
    return f.type

def revised(f, reason):
    f.qualifiers.pop('translation', None)
    f.qualifiers.setdefault('note', []).append('MantiCora: ' + reason + '; revisar anotação.')
    if f.type == 'CDS':
        f.qualifiers['seqstudio_review'] = ['required']
    return f

def trim_features(features, lo, hi):
    result = []
    for original in features:
        if original.location is None:
            continue
        parts = []
        lost = False
        for p in original.location.parts:
            a, b = max(int(p.start), lo), min(int(p.end), hi)
            if a < b:
                parts.append(SimpleLocation(a-lo, b-lo, strand=p.strand))
            if a != int(p.start) or b != int(p.end):
                lost = True
        if not parts:
            continue
        f = copy.deepcopy(original)
        f.location = parts[0] if len(parts) == 1 else CompoundLocation(parts, operator=original.location.operator)
        if lost:
            revised(f, 'CDS/feature parcialmente cortada')
        result.append(f)
    return result

@dataclass(eq=False)
class Document:
    record: object
    source: str = ''
    trace: dict | None = None
    origins: list = field(default_factory=list)
    history: list = field(default_factory=list)
    undo_stack: list = field(default_factory=list, repr=False)
    redo_stack: list = field(default_factory=list, repr=False)
    dirty: bool = False
    folder: str = 'Sem pasta'
    uid: str = field(default_factory=lambda:uuid.uuid4().hex)
    base_ids: list = field(default_factory=list)
    next_base_id: int = 0
    orientation: int = 1
    analysis: dict | None = None
    modified_at: str = ""

    def __post_init__(self):
        if not self.modified_at:
            try:self.modified_at=datetime.fromtimestamp(Path(self.source).stat().st_mtime,timezone.utc).isoformat() if self.source else datetime.now(timezone.utc).isoformat()
            except OSError:self.modified_at=datetime.now(timezone.utc).isoformat()
        if not self.origins:
            self.origins = list(range(len(self.record)))
        self.record.annotations.setdefault('molecule_type', 'DNA')
        motifs=self.record.annotations.get('manticora_motifs',{})
        if motifs.get('sequence')==str(self.record.seq):
            self._motif_hits=motifs.get('result',{}).get('hits',[]);self._motif_sequence=motifs['sequence']
        if not self.base_ids:self.base_ids=list(range(len(self.record)))
        if len(self.base_ids)!=len(self.record) or len(set(self.base_ids))!=len(self.base_ids):raise ValueError('Identificadores de bases inválidos.')
        self.next_base_id=max(self.next_base_id,max(self.base_ids,default=-1)+1)

    def snapshot(self):
        return copy.deepcopy((self.record, self.trace, self.origins, self.history, self.dirty, self.base_ids, self.orientation))

    def checkpoint(self, message):
        self.undo_stack.append(self.snapshot())
        self.undo_stack = self.undo_stack[-30:]
        self.redo_stack.clear()
        self.modified_at=datetime.now(timezone.utc).isoformat()
        self.history.append(message)
        self.dirty = True

    def undo(self):
        if not self.undo_stack: return False
        self.redo_stack.append(self.snapshot())
        self.record, self.trace, self.origins, self.history, self.dirty, self.base_ids, self.orientation = self.undo_stack.pop()
        self.modified_at=datetime.now(timezone.utc).isoformat()
        return True

    def redo(self):
        if not self.redo_stack: return False
        self.undo_stack.append(self.snapshot())
        self.record, self.trace, self.origins, self.history, self.dirty, self.base_ids, self.orientation = self.redo_stack.pop()
        self.modified_at=datetime.now(timezone.utc).isoformat()
        return True

    def reverse_complement(self):
        """Reverse the complete molecule, with features, Phred and signal coordinates."""
        self.checkpoint('Reverso complementar da sequência inteira (5′ → 3′).')
        self.base_ids=list(reversed(self.base_ids));self.orientation*=-1
        self.record=self.record.reverse_complement(id=True,name=True,description=True,
            features=True,annotations=True,letter_annotations=True,dbxrefs=True)
        if 'seqstudio_trim' in self.record.annotations:
            a,b=self.record.annotations['seqstudio_trim'];self.record.annotations['seqstudio_trim']=[len(self.record)-b,len(self.record)-a]
        for e in self.record.annotations.get('seqstudio_edits',[]):
            e['position']=max(0,len(self.record)-e['position']-len(e['new']));e['old']=str(Seq(e['old']).reverse_complement());e['new']=str(Seq(e['new']).reverse_complement())
        if self.trace:
            n=len(self.trace['peaks']);length=max(map(len,self.trace['channels'].values()))
            complement={'A':'T','T':'A','C':'G','G':'C'}
            self.trace={'peaks':[length-1-p for p in reversed(self.trace['peaks'])],
                'channels':{complement[b]:list(reversed(v+[0]*(length-len(v)))) for b,v in self.trace['channels'].items()}}
            self.origins=[None if o is None else n-1-o for o in reversed(self.origins)]
        else:
            self.origins=list(reversed(self.origins))

    def trim(self, lo, hi):
        if not 0 <= lo < hi <= len(self.record):
            raise ValueError('Intervalo de corte inválido.')
        self.checkpoint(f'Corte: mantidos nt {lo+1}–{hi} nas coordenadas anteriores.')
        old = self.record
        r = copy.deepcopy(old)
        r.letter_annotations = {}
        r.seq = old.seq[lo:hi]
        r.letter_annotations = {k:v[lo:hi] for k,v in old.letter_annotations.items()}
        r.features = trim_features(old.features, lo, hi)
        r.annotations['topology'] = 'linear'
        events=[]
        for e in r.annotations.get('seqstudio_edits',[]):
            if lo<=e['position']<=hi:
                item=copy.deepcopy(e);item['position']-=lo;events.append(item)
        r.annotations['seqstudio_edits']=events
        r.annotations.pop('seqstudio_trim',None)
        self.record = r
        self.origins = self.origins[lo:hi]
        self.base_ids=self.base_ids[lo:hi]

    def replace(self, lo, hi, text):
        new = clean_dna(text)
        old = self.record
        if not 0 <= lo <= hi <= len(old): raise ValueError('Intervalo inválido.')
        if len(old)-(hi-lo)+len(new) == 0: raise ValueError('A sequência não pode ficar vazia.')
        if str(old.seq[lo:hi]) == new: return
        self.checkpoint(f'Edição nt {lo+1}–{hi}: {hi-lo} bases substituídas por {len(new)}.')
        delta = len(new)-(hi-lo)
        fs=[]
        for original in old.features:
            if original.location is None: continue
            parts=[]; touched=False
            for p in original.location.parts:
                a,b=int(p.start),int(p.end)
                if b <= lo:
                    na,nb=a,b
                elif a >= hi:
                    na,nb=a+delta,b+delta
                else:
                    touched=True
                    na = a if a < lo else lo
                    nb = b+delta if b > hi else lo+len(new)
                if na < nb: parts.append(SimpleLocation(na,nb,strand=p.strand))
            if parts:
                f=copy.deepcopy(original)
                f.location=parts[0] if len(parts)==1 else CompoundLocation(parts,operator=original.location.operator)
                if touched: revised(f,'sequência editada dentro da feature')
                fs.append(f)
        qualities=old.letter_annotations.get('phred_quality')
        r=copy.deepcopy(old);r.letter_annotations={};r.seq=Seq(str(old.seq[:lo])+new+str(old.seq[hi:]));r.features=fs
        if qualities is not None:
            r.letter_annotations['phred_quality']=qualities[:lo]+[0]*len(new)+qualities[hi:]
        events=[]
        for e in r.annotations.get('seqstudio_edits',[]):
            item=copy.deepcopy(e);pos=item['position'];item['position']=pos if pos<lo else pos+delta if pos>=hi else lo;events.append(item)
        events.append({'position':lo,'old':str(old.seq[lo:hi]),'new':new})
        r.annotations['seqstudio_edits']=events[-200:]
        if r.annotations.pop('seqstudio_trim',None) is not None:
            r.features=[f for f in r.features if not f.qualifiers.get('seqstudio_trim')];self.history.append('Corte marcado invalidado pela edição; refazer prévia.')
        self.record=r
        mapped = self.origins[lo:hi] if len(new) == hi-lo else [None]*len(new)
        self.origins=self.origins[:lo]+mapped+self.origins[hi:]
        ids=self.base_ids[lo:hi] if len(new)==hi-lo else list(range(self.next_base_id,self.next_base_id+len(new)))
        self.next_base_id+=len(new) if len(new)!=hi-lo else 0
        self.base_ids=self.base_ids[:lo]+ids+self.base_ids[hi:]


def propose_trim(qualities, threshold=20, window=10, min_length=50):
    """Terminal trim: retain from first to last passing full mean-Phred window."""
    if qualities is None: raise ValueError('Este arquivo não contém qualidade Phred. FASTA/GenBank não permitem inferi-la.')
    if not 0 <= threshold <= 93 or window < 1 or min_length < 1:
        raise ValueError('Use Q entre 0 e 93, janela e comprimento mínimo positivos.')
    if len(qualities)<window: raise ValueError('A sequência é menor que a janela.')
    prefix=[0]
    for q in qualities:
        if q is None or not math.isfinite(q) or q<0: raise ValueError('Qualidades inválidas.')
        prefix.append(prefix[-1]+q)
    passing=[i for i in range(len(qualities)-window+1) if (prefix[i+window]-prefix[i])/window>=threshold]
    if not passing: raise ValueError('Nenhuma janela atinge o limiar. Nenhum corte aplicado.')
    lo,hi=passing[0],passing[-1]+window
    if hi-lo<min_length: raise ValueError(f'Restariam {hi-lo} nt, abaixo do mínimo de {min_length}. Nenhum corte aplicado.')
    return lo,hi

def read_documents(path):
    p=Path(path)
    if p.suffix.lower()=='.json':
        data=json.loads(p.read_text(encoding='utf-8'))
        if data.get('format')!='SeqStudio-1':raise ValueError('Este JSON não é um projeto MantiCora.')
        ds=[]
        for x in data['documents']:
            r=SeqIO.read(io.StringIO(x['genbank']),'genbank')
            r.id=x.get('record_id',r.id);r.name=x.get('record_name',r.name)
            if x.get('qualities') is not None:r.letter_annotations['phred_quality']=x['qualities']
            r.annotations['seqstudio_edits']=x.get('edits',[])
            r.annotations.update(x.get('manticora_metadata',{}))
            if x.get('molecule_type'):r.annotations['molecule_type']=x['molecule_type']
            if x.get('trim') is not None:r.annotations['seqstudio_trim']=x['trim']
            d=Document(r,x.get('source',''),x.get('trace'),x.get('origins',[]),x.get('history',[]));d.folder=x.get('folder','Sem pasta');d.uid=x.get('uid',d.uid);d.base_ids=x.get('base_ids',d.base_ids);d.next_base_id=x.get('next_base_id',max(d.base_ids,default=-1)+1);d.orientation=x.get('orientation',1);d.analysis=x.get('analysis');d.modified_at=x.get('modified_at',d.modified_at);d.__post_init__();ds.append(d)
        return ds
    ext=p.suffix.lower()
    fmt='abi' if ext=='.ab1' else 'genbank' if ext in ('.gb','.gbk','.genbank') else 'fastq' if ext in ('.fq','.fastq') else 'fasta'
    result=[]
    with p.open('rb' if fmt=='abi' else 'r') as handle:
        parsed=list(SeqIO.parse(handle,fmt))
    for r in parsed:
        seq=clean_dna(str(r.seq))
        if not seq: continue
        r.seq=Seq(seq)
        raw=r.annotations.pop('abif_raw',None);trace=None
        if raw:
            order=raw.get('FWO_1',b'GATC')
            if isinstance(order,bytes):order=order.decode('ascii')
            peaks=raw.get('PLOC2',raw.get('PLOC1'))
            channels={base:list(raw.get(f'DATA{i+9}',[])) for i,base in enumerate(order)}
            if peaks is not None and len(peaks)==len(r) and all(channels.values()):
                trace={'peaks':list(peaks),'channels':channels}
            r.annotations={k:v for k,v in r.annotations.items() if isinstance(v,(str,int,float,list,dict))}
        result.append(Document(r,str(p.resolve()),trace))
    if not result: raise ValueError('Nenhuma sequência reconhecida no arquivo.')
    return result

def genbank_text(record):
    r=copy.deepcopy(record)
    import re
    r.id=re.sub(r'[^A-Za-z0-9_.-]','_',r.id) or 'sequence'
    r.name=re.sub(r'[^A-Za-z0-9_.-]','_',r.name if r.name!='<unknown name>' else r.id) or 'sequence'
    r.annotations.setdefault('molecule_type','DNA')
    r.annotations.pop('abif_raw',None)
    buf=io.StringIO();SeqIO.write(r,buf,'genbank');return buf.getvalue()

def project_data(documents,folders=None):
    data={'format':'SeqStudio-1','folders':sorted(set(folders or [d.folder for d in documents])),'documents':[]}
    for d in documents:
        signature=(id(d.record),d.modified_at,d.record.id,d.record.name,len(d.history),len(d.record.features),str(d.record.seq))
        if getattr(d,'_serialized_signature',None)!=signature:d._serialized_genbank=genbank_text(d.record);d._serialized_signature=signature
        data['documents'].append(dict(molecule_type=d.record.annotations.get('molecule_type','DNA'),modified_at=d.modified_at,record_id=d.record.id,record_name=d.record.name,uid=d.uid,base_ids=d.base_ids,next_base_id=d.next_base_id,orientation=d.orientation,analysis=d.analysis,genbank=d._serialized_genbank,qualities=d.record.letter_annotations.get('phred_quality'),source=d.source,trace=d.trace,origins=d.origins,history=d.history,folder=d.folder,edits=d.record.annotations.get('seqstudio_edits',[]),trim=d.record.annotations.get('seqstudio_trim'),manticora_metadata={k:v for k,v in d.record.annotations.items() if k.startswith('manticora_')}))
    return data

def save_project(documents,path,folders=None):
    data=project_data(documents,folders)
    target=Path(path);temporary=target.with_name(target.name+'.tmp');temporary.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8');temporary.replace(target)

