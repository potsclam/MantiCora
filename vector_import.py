# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Read-only importer for Vector NTI text database backups."""
from pathlib import Path
from collections import defaultdict
import re,json,hashlib
from Bio.Seq import Seq
from Bio.SeqRecord import SeqRecord
from Bio.SeqFeature import SeqFeature,Location,SimpleLocation,CompoundLocation
from core import Document
from oligos import normalize

def fields(path):
    raw=Path(path).read_bytes()
    try:text=raw.decode('utf-8-sig')
    except UnicodeDecodeError:text=raw.decode('cp1252')
    return [line.strip() for line in text.splitlines() if line.strip()]

def values(lines):
    out=defaultdict(list)
    for line in lines:
        k,sep,v=line.partition('|')
        if sep:out[k].append(v)
    return out

def first(v,k,default=''):return v.get(str(k),[default])[0]

def collections(path):
    groups={};current=None
    for line in fields(path):
        if line.startswith('200|'):current=line[4:];groups[current]=[]
        elif line.startswith('201|') and current:groups[current].extend(line[4:].split('|'))
    return groups

def scan(root,progress=lambda s:None):
    root=Path(root);out={'root':str(root),'items':[],'issues':[],'collections':{},'proteins':len(list((root/'ProData').glob('*.pro')))}
    for kind,folder,ext,table,ctable,namekey in [('sequence','MolData','mol','MolList','MSList',25),('oligo','OligData','olg','OligList','OSList',12),('protein','ProData','pro','ProList','PSList',25)]:
        if not (root/folder).is_dir():continue
        groups=collections(root/'Tables'/(ctable+'.vdb')) if (root/'Tables'/(ctable+'.vdb')).exists() else {}; out['collections'][kind]=list(groups)
        aliases={};current=None
        for line in fields(root/'Tables'/(table+'.vdb')) if (root/'Tables'/(table+'.vdb')).exists() else []:
            if line.startswith('195|'):current=format(int(line[4:]),'x')
            elif line.startswith('196|') and current:aliases[current]=line[4:]
        for i,p in enumerate(sorted((root/folder).glob('*.'+ext))):
            if i%40==0:progress(f'Lendo {folder}: {i} registros…')
            try:
                lines=fields(p);v=values(lines);name=first(v,namekey)
                if not name:raise ValueError('Nome ausente')
                sequence=''.join((p.parent/'Seq'/(p.stem+'.seq')).read_text().split()).upper() if kind in ('sequence','protein') else first(v,13).upper()
                alphabet='ACDEFGHIKLMNPQRSTVWYBXZJUO*' if kind=='protein' else 'ACGTRYSWKMBDHVNU'
                if not sequence or set(sequence)-set(alphabet):raise ValueError('Sequência vazia ou símbolos não reconhecidos')
                if kind in ('sequence','protein') and len(sequence)!=int(first(v,33)):raise ValueError('Comprimento divergente')
                names={name,aliases.get(p.stem,name)}
                member=[g for g,members in groups.items() if any(m in names or re.sub(r'@\d+$','',m) in names for m in members)]
                item={'kind':kind,'name':name,'sequence':sequence,'collections':member or ['Sem coleção'],'path':str(p),'fields':v,'lines':lines}
                if kind=='oligo':normalize(dict(name=name,sequence=sequence))
                out['items'].append(item)
            except Exception as e:out['issues'].append({'file':str(p),'issue':str(e)})
    out['proteins_read']=sum(item['kind']=='protein' for item in out['items'])
    return out

def feature_records(item,issues):
    blocks=[];block=None
    for line in item['lines']:
        if line=='45':block=[]
        elif line=='50' and block is not None:blocks.append(values(block));block=None
        elif block is not None:block.append(line)
    features=[];n=len(item['sequence'])
    for v in blocks:
        label=first(v,52);raw=first(v,285);code=first(v,51)
        try:
            start=int(first(v,55));end=int(first(v,56));strand=-1 if first(v,53)=='1' else 1
            if not (1<=start<=n and 1<=end<=n):raise ValueError('coordenadas nativas fora da sequência')
            if start<=end:loc=SimpleLocation(start-1,end,strand=strand)
            elif first(item['fields'],27)=='0':
                parts=[SimpleLocation(start-1,n,strand=strand),SimpleLocation(0,end,strand=strand)]
                loc=CompoundLocation(parts if strand==1 else list(reversed(parts)))
            else:raise ValueError('intervalo invertido em sequência linear')
            if raw and ('join' in raw or 'order' in raw or '<' in raw or '>' in raw):
                parsed=Location.fromstring(raw,n,circular=first(item['fields'],27)=='0')
                if parsed is not None and int(parsed.start)==int(loc.start) and int(parsed.end)==int(loc.end) and parsed.strand==strand:loc=parsed
                else:raise ValueError('anotação complexa com coordenadas antigas divergentes; revisar')
            # These numeric keys are verified against qualifier-bearing records in this backup.
            types={'269':'source'} if item['kind']=='protein' else {'4':'CDS','60':'gene','98':'source','96':'variation','28':'primer_bind'}
            if item['kind']=='protein':loc.strand=None
            qualifiers={'label':[label or 'Anotação'],'vector_nti_type':[code],'vector_nti_location':[raw or str(loc)],'vector_nti_native':[f'{start}..{end}; strand={strand}; flag57={first(v,57)}']}
            for text in v.get('286',[]):
                for key,value in re.findall(r'/([\w-]+)(?:=("[^"]*"|[^|]*))?',text):qualifiers.setdefault(key,[]).append(value.strip('"'))
            if first(v,54):qualifiers.setdefault('note',[]).append(first(v,54))
            if code not in types:qualifiers.setdefault('note',[]).append('Tipo Vector NTI '+code+' preservado como misc_feature; revisar classificação.')
            features.append(SeqFeature(loc,type=types.get(code,'misc_feature'),qualifiers=qualifiers))
        except Exception as e:issues.append({'file':item['path'],'annotation':label,'location':raw,'issue':str(e)})
    return features

def prepare(data,selected,prefix='Vector NTI',existing_docs=(),existing_oligos=(),skip=True):
    docs=[];oligos=[];issues=list(data['issues']);skipped=0
    seen_docs={(d.record.id,str(d.record.seq).upper(),d.folder) for d in existing_docs};seen_oligos={(r['name'],r['sequence'],r['folder']) for r in existing_oligos}
    expanded=[dict(item,selected_collection=g) for item in data['items'] for g in item['collections'] if (item['kind'],g) in selected]
    for item in expanded:
        members=[item['selected_collection']]
        if not members:continue
        key=(item['name'],item['sequence'] if item['kind']=='protein' else item['sequence'].replace('U','T'));seen=seen_docs if item['kind'] in ('sequence','protein') else seen_oligos
        folder=prefix+'/'+{'sequence':'Sequências','protein':'Proteínas','oligo':'Oligos'}[item['kind']]+'/'+members[0].replace('/',' ∕ ').replace('\\',' ∕ ')
        if skip and (*key,folder) in seen:skipped+=1;continue
        note='Importado do Vector NTI: '+item['path']+'\nColeções originais: '+json.dumps(item['collections'],ensure_ascii=False)
        if item['kind'] in ('sequence','protein'):
            r=SeqRecord(Seq(key[1]),id=item['name'],name=item['name'],description=first(item['fields'],34,item['name']))
            topology=first(item['fields'],27)
            r.annotations={'molecule_type':'protein' if item['kind']=='protein' else 'DNA','comment':note+'\nCampos originais: '+json.dumps(dict(item['fields']),ensure_ascii=False),'topology':{'0':'circular','1':'linear'}.get(topology,'linear')}
            if topology not in ('0','1'):issues.append({'file':item['path'],'issue':'Topologia desconhecida; assumida linear, revisar.'})
            r.features=feature_records(item,issues);d=Document(r,source=item['path'],folder=folder);d.dirty=True;docs.append(d)
        else:oligos.append(normalize(dict(name=item['name'],sequence=key[1],note=note,folder=folder)))
        seen.add((*key,folder))
    return docs,oligos,{'sequences':sum(d.record.annotations.get('molecule_type')!='protein' for d in docs),'proteins':sum(d.record.annotations.get('molecule_type')=='protein' for d in docs),'oligos':len(oligos),'duplicates_skipped':skipped,'issues':issues,'note':'Análises legadas não importadas. Proteínas preservadas como aminoácidos. Tipos de anotação desconhecidos preservados como misc_feature; campos originais preservados no comentário da sequência. Registros em várias coleções são copiados em cada pasta selecionada; cópias são editadas independentemente.'}
