# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Validate an in-project MrBayes block, preserving user model/MCMC settings."""
import re

def validate_block(code,ntax=None,nchar=None):
    # Comments may contain semicolons; nested comments are rejected explicitly.
    depth=0;plain=[]
    for c in code:
        if c=='[':
            depth+=1
            if depth>1:raise ValueError('Comentários aninhados não são aceitos.')
        elif c==']':
            depth-=1
            if depth<0:raise ValueError('Comentário não balanceado.')
        elif depth==0:plain.append(c)
    if depth:raise ValueError('Comentário sem fechamento ].')
    text=''.join(plain).strip()
    if not text.endswith(';'):raise ValueError('Finalize o bloco com end;')
    commands=[c.strip() for c in text.split(';') if c.strip()]
    if not commands or commands[0].lower()!='begin mrbayes' or commands[-1].lower()!='end':raise ValueError('Use um único bloco begin mrbayes; ... end;')
    allowed={'outgroup','charset','partition','set','lset','prset','link','unlink','mcmcp','mcmc','sump','sumt'}
    charsets={};partitions={};active=None;seen=set()
    for command in commands[1:-1]:
        verb=command.split()[0].lower();seen.add(verb)
        if verb not in allowed:raise ValueError('Comando não permitido neste editor: '+verb)
        if re.search(r'\b(filename|append|startparams)\s*=',command,re.I):raise ValueError('Os arquivos de saída e a retomada são controlados pelo programa; remova filename/append/startparams.')
        if verb=='outgroup':
            args=command.split()[1:]
            if len(args)!=1 or not args[0].isdigit():raise ValueError('Use outgroup com o número do táxon mostrado na lista.')
            if int(args[0])<1 or (ntax is not None and int(args[0])>ntax):raise ValueError(f'Outgroup fora da lista de {ntax} táxons.')
        elif verb=='charset':
            match=re.fullmatch(r'charset\s+(\w+)\s*=\s*(.+)',command,re.I)
            if not match:raise ValueError('Charset inválido: '+command)
            name,regions=match.groups();name=name.lower()
            if name in charsets:raise ValueError('Charset repetido: '+name)
            for token in regions.split():
                m=re.fullmatch(r'(\d+)(?:-(\d+|\.))?(?:\\(\d+))?',token)
                if not m:raise ValueError('Use intervalos como 1-263 ou 1-1265\\3 nos charsets.')
                start=int(m[1]);end=nchar if m[2]=='.' else int(m[2] or m[1])
                if start<1 or (end is not None and (end<start or nchar is not None and end>nchar)) or m[3]=='0':raise ValueError('Intervalo fora do alinhamento: '+token)
            charsets[name]=regions
        elif verb=='partition':
            m=re.fullmatch(r'partition\s+(\w+)\s*=\s*(\d+)\s*:\s*(.+)',command,re.I)
            if not m:raise ValueError('Declaração de partição inválida.')
            name,count,items=m.groups();items=[x.strip().lower() for x in items.split(',')]
            if int(count)!=len(items):raise ValueError(f'A partição {name} declara {count} partes, mas lista {len(items)}. Corrija o número ou adicione o gene faltante.')
            if any(x not in charsets for x in items):raise ValueError('A partição utiliza um charset ainda não definido.')
            partitions[name.lower()]=int(count)
        elif verb=='set':
            m=re.fullmatch(r'set\s+partition\s*=\s*(\w+)',command,re.I)
            if not m or m[1].lower() not in partitions:raise ValueError('Neste editor, use set partition = nome de uma partição já definida;')
            active=partitions[m[1].lower()]
        elif verb in ('lset','prset','link','unlink'):
            m=re.search(r'applyto\s*=\s*\(([^)]+)\)',command,re.I)
            if m and m[1].lower().strip()!='all':
                for token in m[1].split(','):
                    if not token.strip().isdigit() or not 1<=int(token)<= (active or 1):raise ValueError('applyto referencia uma partição inexistente: '+token)
    if not {'mcmc','sump','sumt'}<=seen:raise ValueError('Inclua mcmc, sump e sumt para gerar a análise e a árvore consenso.')
    # Explicit absolute burn-in must not be ignored by MrBayes' relative default.
    for i,command in enumerate(commands):
        if re.match(r'^(sump|sumt)\b',command,re.I) and re.search(r'\bburnin\s*=',command,re.I) and not re.search(r'\brelburnin\s*=',command,re.I):commands[i]=command+' relburnin=no'
    return ';\n'.join(commands)+';\n'

DEFAULT_CODE='''begin mrbayes;
[O número do outgroup corresponde à lista de táxons ao lado.]
[lset/prset definem o modelo; adicione charsets e partições se necessário.]
lset nst=6 rates=gamma ngammacat=4;
prset statefreqpr=dirichlet(1,1,1,1);
mcmc ngen=1000000 nruns=2 nchains=4 samplefreq=1000 printfreq=1000 savebrlens=yes starttree=random;
sump relburnin=no burnin=100;
sumt relburnin=no burnin=100;
end;
'''

def build_editor(win,parent):
    import tkinter as tk
    from tkinter import ttk,messagebox
    win.use_custom_code=tk.BooleanVar(value=False)
    win.use_custom_code.trace_add('write',lambda *args:win.prealign.set(False) if win.use_custom_code.get() else None)
    ttk.Checkbutton(parent,text='Usar este código em vez das configurações do formulário',variable=win.use_custom_code).pack(anchor='w',padx=8,pady=6)
    ttk.Label(parent,text='Código usa o alinhamento atual, sem excluir colunas. burnin=N descarta N amostras; burninfrac usa relburnin=yes.\nA semente vem do formulário. Saídas ficam na pasta desta execução.',wraplength=610).pack(fill='x',padx=8)
    pane=ttk.Panedwindow(parent,orient='horizontal');pane.pack(fill='both',expand=True,padx=8,pady=6)
    codeframe=ttk.Frame(pane);taxaframe=ttk.Frame(pane);pane.add(codeframe,weight=3);pane.add(taxaframe,weight=1)
    win.custom_code=tk.Text(codeframe,wrap='none',font=('Consolas',9),undo=True,width=50,height=15)
    sy=ttk.Scrollbar(codeframe,command=win.custom_code.yview);sy.pack(side='right',fill='y');sx=ttk.Scrollbar(codeframe,orient='horizontal',command=win.custom_code.xview);sx.pack(side='bottom',fill='x');win.custom_code.configure(yscrollcommand=sy.set,xscrollcommand=sx.set);win.custom_code.pack(fill='both',expand=True);win.custom_code.insert('1.0',DEFAULT_CODE)
    ttk.Label(taxaframe,text='Ordem dos táxons').pack()
    taxa=tk.Text(taxaframe,width=19,font=('Consolas',9),wrap='word');ys=ttk.Scrollbar(taxaframe,command=taxa.yview);ys.pack(side='right',fill='y');taxa.configure(yscrollcommand=ys.set);taxa.pack(fill='both',expand=True)
    taxa.insert('1.0','\n'.join(f'{i+1}: {r.id}' for i,r in enumerate(win.records)));taxa.configure(state='disabled')
    def check():
        try:
            validate_block(win.custom_code.get('1.0','end'),len(win.records),None if win.prealign.get() else len(win.records[0]) if win.records else 0)
            messagebox.showinfo('Verificação','Estrutura, partições e referências válidas. A validação completa dos parâmetros ocorre no MrBayes.',parent=win)
        except Exception as e:messagebox.showerror('Código MrBayes',str(e),parent=win)
    ttk.Button(parent,text='Verificar código',command=check).pack(anchor='e',padx=8,pady=4)
