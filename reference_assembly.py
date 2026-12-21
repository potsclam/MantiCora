# SPDX-License-Identifier: GPL-3.0-only
"""Reference placement of Sanger reads with explicit rejected/ambiguous hits."""
import json
from collections import defaultdict
from Bio import SeqIO
from Bio.Seq import Seq
from Bio.SeqRecord import SeqRecord
from engines_api import locate
from linked_analysis import row_map,compute_group

def assemble(runner,records,docs,p):
    if runner.cancelled.is_set():raise RuntimeError('Montagem guiada cancelada.')
    if len(docs)!=len(records) or len(docs)<2:raise ValueError('Selecione uma referência e pelo menos uma leitura da biblioteca.')
    ref=next((d for d in docs if d.uid==p.get('reference_uid')),None)
    if ref is None:raise ValueError('Escolha a referência entre as sequências selecionadas.')
    if ref.record.annotations.get('topology')=='circular':raise ValueError('Nesta versão, a montagem guiada requer referência linear.')
    minimum=int(p['overlap']);identity=float(p['identity']);coverage=float(p.get('reference_coverage',70))
    if minimum<1 or not 0<identity<=100 or not 0<coverage<=100:raise ValueError('Revise comprimento, identidade e cobertura mínimos.')
    if any(set(str(d.record.seq).upper())-set('ACGTRYSWKMBDHVN') for d in docs):raise ValueError('Use DNA sem gaps como referência e leituras.')
    reads=[d for d in docs if d is not ref];names={f'Q{i}':d for i,d in enumerate(reads)}
    SeqIO.write([SeqRecord(d.record.seq,id=k,description='') for k,d in names.items()],runner.folder/'reads.fasta','fasta')
    SeqIO.write([SeqRecord(ref.record.seq,id='REF',description='')],runner.folder/'reference.fasta','fasta')
    runner.command([locate('blast'),'-query','reads.fasta','-subject','reference.fasta','-task','blastn','-dust','no','-evalue','1e-5','-num_threads',str(p.get('threads',1)),'-out','placements.tsv','-outfmt','6 qseqid pident length qstart qend sstart send bitscore qseq sseq'])
    hits=defaultdict(list)
    for line in (runner.folder/'placements.tsv').read_text().splitlines():
        q,ident,length,qs,qe,ss,se,score,qseq,sseq=line.split('\t');d=names[q]
        if int(length)>=minimum and float(ident)>=identity and 100*(abs(int(qe)-int(qs))+1)/len(d.record)>=coverage:
            hits[q].append((float(score),int(qs),int(qe),int(ss),int(se),qseq,sseq,float(ident)))
    placements=[];rejected=[];insertions=defaultdict(int);report=[]
    for q,d in names.items():
        if runner.cancelled.is_set():raise RuntimeError('Montagem guiada cancelada.')
        choices=sorted(hits[q],reverse=True)
        reason='Sem alinhamento que atenda aos limites'
        if choices:
            best=choices[0];lo,hi=sorted(best[3:5]);others=[h for h in choices[1:] if abs(min(h[3:5])-lo)>10 or abs(max(h[3:5])-hi)>10]
            if others and others[0][0]>=.98*best[0]:reason='Posicionamento ambíguo: múltiplos alinhamentos semelhantes'
            else:
                score,qs,qe,ss,se,qa,sa,ident=best
                indices=list(range(qs-1,qe,1)) if qe>=qs else list(range(qs-1,qe-2,-1))
                if ss>se:qa=str(Seq(qa).reverse_complement());sa=str(Seq(sa).reverse_complement());indices.reverse()
                strand=1 if len(indices)<2 or indices[1]>indices[0] else -1
                cursor=iter(indices);pos=min(ss,se)-1;mapping={};ins=0
                for qb,sb in zip(qa,sa):
                    bid=d.base_ids[next(cursor)] if qb!='-' else None
                    if sb=='-':
                        mapping[('I',pos,ins)]=bid;ins+=1;insertions[pos]=max(insertions[pos],ins)
                    else:
                        if bid is not None:mapping[('R',pos)]=bid
                        pos+=1;ins=0
                placements.append((d,mapping,strand));report.append(dict(name=getattr(d,'_source_name',d.record.id),status='alinhada',start=lo,end=hi,strand=strand,identity=ident,query_start=min(qs,qe),query_end=max(qs,qe)));continue
        rejected.append(d);report.append(dict(name=getattr(d,'_source_name',d.record.id),status=reason))
    if not placements:raise ValueError('Nenhuma leitura passou nos critérios de alinhamento à referência.')
    columns=[]
    for pos in range(len(ref.record)+1):
        columns.extend(('I',pos,i) for i in range(insertions[pos]))
        if pos<len(ref.record):columns.append(('R',pos))
    refrow=row_map(ref,[ref.base_ids[k[1]] if k[0]=='R' else None for k in columns]);refrow['is_reference']=True
    rows=[refrow]+[row_map(d,[m.get(k) for k in columns],strand) for d,m,strand in placements]
    group=dict(name='Montagem guiada · '+getattr(ref,'_source_name',ref.record.id),length=len(columns),rows=rows,baseline='',reference_uid=ref.uid)
    lookup={d.uid:d for d in docs};group['baseline']=compute_group(group,lookup)['consensus']
    groups=[group]+[dict(name='Não posicionada · '+getattr(d,'_source_name',d.record.id),length=len(d.record),rows=[row_map(d,d.base_ids[:])],baseline=str(d.record.seq),unplaced_reference=True) for d in rejected]
    (runner.folder/'reference_layout.json').write_text(json.dumps(groups,ensure_ascii=False),encoding='utf-8')
    (runner.folder/'placement_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    output=runner.folder/'contigs.fasta';SeqIO.write([SeqRecord(Seq(g['baseline']),id=f'contig_{i+1}',description=g['name']) for i,g in enumerate(groups)],output,'fasta')
    runner.log(f'{len(placements)} leituras posicionadas; {len(rejected)} não posicionadas. A referência não vota no consenso.\n')
    for item in report:
        if item['status']!='alinhada':runner.log(item['name']+': '+item['status']+'\n')
    return dict(kind='assembly',path=str(output),method='Guiada por referência · BLASTn',reference_uid=ref.uid,notes='Referência linear; melhor alinhamento local por leitura. Pontas não alinhadas omitidas. Inserções posicionadas pela borda esquerda; revisar regiões complexas. Sem cobertura: N; referência excluída do consenso.')
