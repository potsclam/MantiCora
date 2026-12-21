# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Validated DNA phylogeny settings shared by the GUI and runners."""
import re
from Bio.Seq import Seq

BASES=('JC','F81','K80','HKY','SYM','GTR')
RATES={'Uniforme':'','Invariáveis':'+I','Gamma':'+G','Invariáveis + Gamma':'+I+G'}

def validate(method,o):
    if method not in ('ML','ModelFinder','MrBayes'):raise ValueError('Método desconhecido.')
    def integer(key,low,high):
        value=int(o[key])
        if not low<=value<=high:raise ValueError(f'{key}: informe um valor entre {low} e {high}.')
    integer('seed',1,2147483646)
    if method=='MrBayes' and o.get('custom_code'):
        from mrbayes_editor import validate_block
        validate_block(o['custom_code']);return
    if o['gap_mode'] not in ('Manter','Excluir colunas com gaps/ambiguidades'):raise ValueError('Tratamento de gaps inválido.')
    if method!='MrBayes':
        integer('threads',1,64)
        if o['criterion'] not in ('BIC','AIC','AICc'):raise ValueError('Critério inválido.')
        if o['model_set'] not in ('DNA completo','JC,F81,K80,HKY,SYM,GTR'):raise ValueError('Conjunto inválido.')
        if o['rate_set'] not in ('E,I,G,I+G','E,G','E'):raise ValueError('Conjunto de taxas inválido.')
    if method!='ModelFinder':
        if o['model'] not in BASES and not (method=='ML' and o['model']=='Automático'):raise ValueError('Modelo inválido.')
        if o['rates'] not in RATES:raise ValueError('Taxas inválidas.')
        integer('gamma',2,16)
    if method=='ML':
        if o['support'] not in ('Nenhum','Ultrarrápido','Padrão'):raise ValueError('Suporte inválido.')
        if o['support']!='Nenhum':integer('bootstrap',1000 if o['support']=='Ultrarrápido' else 100,100000)
        integer('alrt',0,100000)
        if 0<int(o['alrt'])<1000:raise ValueError('SH-aLRT: use 0 ou pelo menos 1000 réplicas.')
        integer('ninit',1,10000);integer('nstop',1,10000)
        if o['bnni'] and o['support']!='Ultrarrápido':raise ValueError('BNNI requer bootstrap ultrarrápido.')
    if method=='MrBayes':
        integer('generations',1000,2000000000);integer('nruns',1,20);integer('nchains',1,64)
        integer('samplefreq',1,int(o['generations'])//10);integer('diagnfreq',1,int(o['generations']))
        if not 0<float(o['temperature'])<=1:raise ValueError('Temperatura: maior que 0 e até 1.')
        if not 0<=float(o['burnin'])<1:raise ValueError('Burn-in: de 0 até menos de 1.')
        if (int(o['generations'])//int(o['samplefreq'])+1)*(1-float(o['burnin']))<10:raise ValueError('Mantenha pelo menos dez amostras após o burn-in.')

def run(runner,records,method,o):
    from engines_api import locate,mb_model
    validate(method,o)
    if len(records)<4 or len({len(r) for r in records})!=1:raise ValueError('Selecione pelo menos quatro sequências alinhadas de mesmo comprimento.')
    if o['gap_mode']!='Manter':
        columns=[i for i in range(len(records[0])) if all(str(r.seq[i]).upper() in 'ACGT' for r in records)]
        if not columns:raise ValueError('Nenhuma coluna restou após excluir gaps e ambiguidades.')
        records=[r[:] for r in records]
        for r in records:r.letter_annotations={};r.seq=Seq(''.join(str(r.seq[i]) for i in columns))
        (runner.folder/'retained_columns.txt').write_text('\n'.join(str(i+1) for i in columns))
    if len({str(r.seq) for r in records})<4:raise ValueError('São necessárias quatro sequências distintas após o filtro.')
    data=runner.input(records)
    if method=='MrBayes':
        matrix='\n'.join(r.id+' '+str(r.seq) for r in data)
        prefix=f'#NEXUS\nbegin data; dimensions ntax={len(data)} nchar={len(data[0])}; format datatype=dna missing=? gap=-; matrix\n{matrix}\n; end;\n'
        setup=f'begin mrbayes;\nset autoclose=yes nowarn=yes seed={int(o["seed"])} swapseed={int(o["seed"])+1};\nmcmcp filename=bayes;\n'
        if o.get('custom_code'):
            from mrbayes_editor import validate_block
            block=validate_block(o['custom_code'],len(data),len(data[0]))
            script=prefix+re.sub(r'^begin\s+mrbayes;',lambda m:setup,block,count=1,flags=re.I);model='Código personalizado'
            (runner.folder/'custom_block.nex').write_text(o['custom_code'],encoding='utf-8')
        else:
            model=o['model']+RATES[o['rates']];lset,prset=mb_model(model);lset=lset.replace('ngammacat=4',f'ngammacat={int(o["gamma"])}')
            script=prefix+setup+f'lset {lset}; prset {prset};\nmcmcp ngen={int(o["generations"])} nruns={int(o["nruns"])} nchains={int(o["nchains"])} temp={float(o["temperature"])} samplefreq={int(o["samplefreq"])} printfreq={int(o["diagnfreq"])} diagnfreq={int(o["diagnfreq"])}; mcmc;\nsump relburnin=yes burninfrac={float(o["burnin"])}; sumt relburnin=yes burninfrac={float(o["burnin"])}; end;\n'
        (runner.folder/'analysis.nex').write_text(script,encoding='ascii');runner.command([locate('mrbayes'),'analysis.nex'])
        tree=runner.folder/'bayes.con.tre'
        if not tree.exists():raise ValueError('MrBayes não gerou a árvore consenso.')
        from phylo_results import named_mrbayes_outputs
        named=named_mrbayes_outputs(runner.folder,o.get('alignment_name','Alinhamento'))
        return dict(**named,model=model,tree=str(tree),format='nexus',support='probabilidade posterior',convergence='Revisar ASDSF, PSRF, ESS e estacionariedade. Conclusão da execução não comprova convergência.')
    automatic=method=='ModelFinder' or o['model']=='Automático'
    model=('MF' if method=='ModelFinder' else 'MFP') if automatic else o['model']+RATES[o['rates']].replace('G',f'G{int(o["gamma"])}')
    args=[locate('iqtree'),'-s','input.fasta','-st','DNA','-m',model,'-nt',str(o['threads']),'-seed',str(o['seed']),'-keep-ident','-pre','model']
    if automatic:
        args+=['-merit',o['criterion'],'-mrate',o['rate_set']]
        if o['model_set']!='DNA completo':args+=['-mset',o['model_set']]
    if method=='ML':
        args+=['-ninit',str(o['ninit']),'-nstop',str(o['nstop'])]
        if o['support']!='Nenhum':args+=['-B' if o['support']=='Ultrarrápido' else '-b',str(o['bootstrap'])]
        if o['bnni']:args+=['-bnni']
        if int(o['alrt']):args+=['-alrt',str(o['alrt'])]
    runner.command(args)
    if automatic:
        report=(runner.folder/'model.iqtree').read_text(errors='replace');match=re.search(r'Best-fit model according to\s+[^:]+:\s*(\S+)',report)
        if not match:raise ValueError('Modelo não identificado no relatório IQ-TREE.')
        model=match.group(1)
    if method=='ModelFinder':return dict(model=model,report=str(runner.folder/'model.iqtree'))
    support={'Nenhum':'sem bootstrap','Padrão':'bootstrap padrão','Ultrarrápido':'bootstrap ultrarrápido'}[o['support']]
    if int(o['alrt']):support+=' / SH-aLRT'
    return dict(model=model,tree=str(runner.folder/'model.treefile'),format='newick',support=support)
