# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Pairwise identity analysis. No sequence correction or end trimming is implicit."""
import numpy as np
from Bio import Align
from Bio.Align import substitution_matrices
from core import feature_name

def translate_feature(record, index):
    f=record.features[index]
    if f.type!='CDS': raise ValueError('Escolha uma CDS para traduzir.')
    if f.qualifiers.get('seqstudio_review'):
        raise ValueError('A CDS foi afetada por uma edição/corte. Revise e salve sua anotação antes de traduzir.')
    nt=f.extract(record.seq)[int(f.qualifiers.get('codon_start',['1'])[0])-1:]
    if len(nt)%3:raise ValueError('CDS com comprimento não divisível por 3. Revise a anotação; o programa não corrige limites automaticamente.')
    aa=str(nt.translate(table=int(f.qualifiers.get('transl_table',['1'])[0])))
    if aa.endswith('*'):aa=aa[:-1]
    if '*' in aa:raise ValueError('A tradução contém stop interno. Revise a CDS e o quadro de leitura.')
    return aa,feature_name(f)

def compare(ref,query,window=200,step=20,protein=False,ref_feature=None,query_feature=None):
    gene=None
    if protein:
        a,gene=translate_feature(ref,ref_feature);b,query_gene=translate_feature(query,query_feature)
        alphabet=set('ACDEFGHIKLMNPQRSTVWY');aligner=Align.PairwiseAligner(mode='global',substitution_matrix=substitution_matrices.load('BLOSUM62'),open_gap_score=-10,extend_gap_score=-.5)
    else:
        a,b=str(ref.seq),str(query.seq);alphabet=set('ACGT');aligner=Align.PairwiseAligner(mode='global',match_score=2,mismatch_score=-1,open_gap_score=-10,extend_gap_score=-.5)
    if len(a)*len(b)>160_000_000:raise ValueError('Este protótipo limita cada par a 160 milhões de células de alinhamento. Divida sequências grandes em regiões.')
    if not 1<=window<=len(a) or step<1:raise ValueError('Janela deve caber na referência e passo deve ser positivo.')
    aln=aligner.align(a,b)[0];x,y=aln[0],aln[1];pos=np.cumsum([c!='-' for c in x])
    valid=np.array([(c in alphabet or c=='-') and (d in alphabet or d=='-') for c,d in zip(x,y)])
    equal=np.array([c==d and c in alphabet for c,d in zip(x,y)])
    def stats(mask):
        m=mask&valid;n=int(m.sum());same=int((equal&m).sum())
        return {'identity':100*same/n if n else None,'columns':n,'matches':same,'excluded':int((mask&~valid).sum())}
    global_s=stats(np.ones(len(x),dtype=bool));rows=[]
    if not protein:
        for f in ref.features:
            if f.type!='CDS' or f.location is None:continue
            mask=np.zeros(len(x),dtype=bool)
            for p in f.location.parts:mask|=(pos>int(p.start))&(pos<=int(p.end))
            rows.append(dict(name=feature_name(f),start=int(f.location.start)+1,end=int(f.location.end),**stats(mask)))
    windows=[]
    for s in range(1,len(a)-window+2,step):
        # Leading insertions at coordinate zero belong to the first window.
        mask=(pos>=s)&(pos<s+window)
        if s==1:mask|=pos==0
        windows.append(dict(start=s,end=s+window-1,center=s+(window-1)/2,**stats(mask)))
    return dict(reference=ref.id,query=query.id,gene=gene,query_gene=query_gene if protein else None,protein=protein,length=len(a),query_length=len(b),global_stats=global_s,genes=rows,windows=windows,aligned_reference=x,aligned_query=y,parameters=dict(window=window,step=step,mode='global',matrix='BLOSUM62' if protein else 'match=2 mismatch=-1',gap_open=-10,gap_extend=-.5,undefined='excluded',gaps='differences'))

def plot_results(results,ymin=60):
    from matplotlib.figure import Figure
    fig=Figure(figsize=(12,6),dpi=100)
    ag,ax=fig.subplots(2,1,sharex=True,gridspec_kw={'height_ratios':[1.1,3]})
    fig.subplots_adjust(left=.075,right=.97,bottom=.18,top=.86,hspace=.04)
    protein=results[0]['protein'];unit='aa' if protein else 'nt';offset=0;gap=max(r['length'] for r in results)*.07
    title='Identidade de aminoácidos' if protein else 'Identidade nucleotídica'
    fig.suptitle(title,fontsize=16,fontweight='bold',y=.97)
    colors=['#a9cddd','#e8c59f','#a8cfb5','#c8b4dc','#b3c9ec']
    ticks=[];labels=[]
    for n,r in enumerate(results):
        ag.plot([offset+1,offset+r['length']],[0,0],color='#253344',lw=1.2)
        g=r['global_stats']['identity']; gtext=f'{g:.2f}%' if g is not None else 'sem bases válidas'
        ag.text(offset+r['length']/2,1.1,f"{r['reference']} × {r['query']}\n{r['gene'] or 'Sequência completa'} · {gtext}",ha='center',fontsize=9)
        # Alternate overlapping feature tracks; stagger labels for readable short genes.
        last_end=-1
        for j,f in enumerate(r['genes']):
            bottom=-.22 if f['start']<=last_end else 0;last_end=f['end']
            ag.broken_barh([(offset+f['start'],f['end']-f['start']+1)],(bottom,.22),facecolors=colors[j%len(colors)])
            center=offset+(f['start']+f['end'])/2
            ag.text(center,bottom+.11,f['name'][:25],ha='center',va='center',fontsize=7)
            v=f['identity'];ag.text(center,.4 if j%2==0 else .65,f'{v:.2f}%' if v is not None else 'NA',ha='center',fontsize=7)
        ax.plot([offset+w['center'] for w in r['windows']],[float('nan') if w['identity'] is None else w['identity'] for w in r['windows']],color='#287e9c',lw=1.5)
        spacing=max(1,int(r['length']/5)); local=[1]+list(range(spacing,r['length']+1,spacing))
        ticks += [offset+t for t in local];labels += [str(t) for t in local]
        if n<len(results)-1:ag.text(offset+r['length']+gap/2,0,'/',ha='center',fontsize=22)
        offset+=r['length']+gap
    ag.set_ylim(-.35,1.75);ag.axis('off');ax.set_xlim(1,offset-gap);ax.set_ylim(ymin,100.5);ax.set_yticks(list(range(int(ymin),101,10)));ax.set_ylabel('Identidade (%)');ax.set_xlabel(f'Posição na referência ({unit}) — coordenadas independentes por segmento');ax.set_xticks(ticks);ax.set_xticklabels(labels,fontsize=8);ax.grid(alpha=.18)
    p=results[0]['parameters']
    fig.text(.075,.055,f"Janela: {p['window']} {unit} | Passo: {p['step']} {unit} | Gaps contam como diferenças; posições indefinidas excluídas.\nSem corte automático de pontas. Alinhamentos independentes. MantiCora 0.1.",fontsize=8)
    return fig
