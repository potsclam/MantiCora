# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Tool-specific preferences rendered as an option/settings table."""
import tkinter as tk
from tooltips import Tooltip

def populate(win,method,section,row,check):
    v={};win.phylo_vars=v
    def field(key,label,default,choices=None,tip=''):
        var=tk.StringVar(value=str(default));v[key]=var;line=row(label,var,choices)
        if tip:Tooltip(win.option_widgets[label],tip)
        return var
    def boolean(key,label,default=False):
        var=tk.BooleanVar(value=default);v[key]=var;check(label,var)
    section('Dados · DNA / IUPAC')
    field('gap_mode','Gaps e ambiguidades','Manter',['Manter','Excluir colunas com gaps/ambiguidades'], 'Manter: o motor trata gaps como dados ausentes. Excluir: remove qualquer coluna com gap ou base ambígua em alguma sequência.')
    if method!='MrBayes':
        section('ModelFinder · modelos candidatos')
        v['criterion']=win.criterion;row('Critério do modelo',win.criterion,['BIC','AIC','AICc'])
        field('model_set','Conjunto de modelos','JC,F81,K80,HKY,SYM,GTR',['JC,F81,K80,HKY,SYM,GTR','DNA completo'],'DNA completo testa os modelos de DNA disponíveis no IQ-TREE. O conjunto reduzido limita as famílias comparadas.')
        field('rate_set','Taxas candidatas','E,I,G,I+G',['E,I,G,I+G','E,G','E'],'E: uniforme; I: sítios invariáveis; G: gamma (4 categorias na seleção automática).')
    if method!='ModelFinder':
        section('Modelo de substituição')
        model=field('model','Modelo','GTR' if method=='MrBayes' else 'Automático',(['Automático'] if method=='ML' else [])+['JC','F81','K80','HKY','SYM','GTR'])
        field('rates','Variação entre sítios','Gamma',['Uniforme','Invariáveis','Gamma','Invariáveis + Gamma'])
        field('gamma','Categorias gamma',4,tip='Número de categorias para aproximar a distribuição gamma no modelo definido manualmente.')
    if method=='ML':
        section('Suporte dos ramos')
        support=field('support','Bootstrap','Ultrarrápido',['Nenhum','Ultrarrápido','Padrão'])
        v['bootstrap']=win.boot;row('Réplicas bootstrap',win.boot)
        boolean('bnni','Refinar UFBoot com BNNI')
        field('alrt','Réplicas SH-aLRT',0,tip='0 desativa o teste; use pelo menos 1000 para executá-lo. É um suporte distinto do bootstrap.')
        section('Busca da árvore')
        field('ninit','Árvores iniciais',100,tip='Número de árvores iniciais usadas pela busca do IQ-TREE.')
        field('nstop','Iterações sem melhoria',100,tip='Limite de iterações sem melhoria para parar a busca do IQ-TREE.')
        def update(*args):
            auto=model.get()=='Automático'
            for label in ('Critério do modelo','Conjunto de modelos','Taxas candidatas'):win.option_widgets[label].configure(state='readonly' if auto else 'disabled')
            for label in ('Variação entre sítios','Categorias gamma'):win.option_widgets[label].configure(state=('readonly' if label=='Variação entre sítios' else 'normal') if not auto else 'disabled')
            win.option_widgets['Réplicas bootstrap'].configure(state='disabled' if support.get()=='Nenhum' else 'normal')
            if support.get()!='Ultrarrápido':v['bnni'].set(False)
        model.trace_add('write',update);support.trace_add('write',update);update()
    if method=='MrBayes':
        section('MCMC · amostragem bayesiana')
        v['generations']=win.generations;row('Gerações MrBayes',win.generations)
        field('nruns','Corridas independentes',2,tip='Duas ou mais corridas permitem comparar a convergência entre elas.')
        field('nchains','Cadeias por corrida',4,tip='Uma cadeia fria e as demais aquecidas. Não representa número de CPUs.')
        field('temperature','Temperatura das cadeias',0.2,tip='Controla o aquecimento das cadeias; não é temperatura física.')
        field('samplefreq','Amostrar a cada N gerações',100)
        field('diagnfreq','Diagnóstico a cada N gerações',1000)
        v['burnin']=win.burnin;row('Burn-in MrBayes (fração)',win.burnin)
    section('Reprodutibilidade e recursos')
    v['seed']=win.seed;row('Semente aleatória',win.seed)
    if method!='MrBayes':v['threads']=win.threads;row('CPUs',win.threads)
