# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Local external-tool jobs. All paths and parameters are passed as arguments."""
import json,os,subprocess,threading,queue,uuid
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from Bio import SeqIO

class WorkflowPanel(ttk.Frame):
    def __init__(self,app,parent):
        super().__init__(parent,padding=12);self.app=app;self.jobs=queue.Queue();self.process=None;self.running=False
        self.values={}
        ttk.Label(self,text='Ferramentas locais · selecione os executáveis instalados',font=('Segoe UI',12,'bold')).pack(anchor='w')
        fields=[('engine','Executável / script'),('input','FASTA de entrada / FASTQ R1'),('mate','FASTQ R2 (NGS, opcional)'),('output','Pasta para resultados')]
        for key,label in fields:
            row=ttk.Frame(self);row.pack(fill='x',pady=3);ttk.Label(row,text=label,width=32).pack(side='left');v=tk.StringVar();self.values[key]=v;ttk.Entry(row,textvariable=v).pack(side='left',fill='x',expand=True)
            ttk.Button(row,text='Escolher',command=lambda k=key:self.choose(k)).pack(side='right')
        row=ttk.Frame(self);row.pack(fill='x',pady=8)
        self.mode=tk.StringVar(value='Alinhamento MAFFT');ttk.Combobox(row,textvariable=self.mode,state='readonly',width=31,values=['Alinhamento MAFFT','Montagem Sanger — CAP3','Montagem NGS — SPAdes/WSL','Modelo — IQ-TREE','Árvore ML — IQ-TREE','Árvore Bayesiana — MrBayes']).pack(side='left')
        self.criterion=tk.StringVar(value='BIC');ttk.Combobox(row,textvariable=self.criterion,values=['BIC','AIC','AICc'],state='readonly',width=7).pack(side='left',padx=8)
        self.cores=tk.IntVar(value=2);ttk.Label(row,text='CPUs').pack(side='left');ttk.Spinbox(row,from_=1,to=64,textvariable=self.cores,width=5).pack(side='left')
        self.boot=tk.IntVar(value=1000);ttk.Label(row,text='Bootstrap ML (0 ou ≥1000)').pack(side='left',padx=8);ttk.Entry(row,textvariable=self.boot,width=7).pack(side='left')
        row=ttk.Frame(self);row.pack(fill='x',pady=4)
        self.model=tk.StringVar(value='GTR');ttk.Label(row,text='Modelo MrBayes').pack(side='left');ttk.Combobox(row,textvariable=self.model,values=['JC','F81','K80','HKY','SYM','GTR'],state='readonly',width=7).pack(side='left')
        self.rate=tk.StringVar(value='gamma');ttk.Combobox(row,textvariable=self.rate,values=['equal','gamma','propinv','invgamma'],state='readonly',width=10).pack(side='left',padx=7)
        self.generations=tk.IntVar(value=1000000);ttk.Label(row,text='Gerações (2 corridas, 4 cadeias)').pack(side='left');ttk.Entry(row,textvariable=self.generations,width=10).pack(side='left')
        self.distro=tk.StringVar(value='Ubuntu');ttk.Label(row,text='WSL').pack(side='left',padx=7);ttk.Entry(row,textvariable=self.distro,width=12).pack(side='left')
        ttk.Label(self,text='Filogenia: forneça FASTA já alinhado, DNA, ≥4 táxons. ModelFinder compara modelos compatíveis com MrBayes.\nMrBayes usa o modelo escolhido acima; avalie ESS, PSRF e convergência nas saídas. Burn-in: 25%.\nCAP3: leituras Sanger em FASTA. SPAdes: leituras curtas FASTQ; exige WSL e script instalado no Linux.').pack(anchor='w',pady=8)
        buttons=ttk.Frame(self);buttons.pack(fill='x')
        self.go=ttk.Button(buttons,text='Executar análise',command=self.start);self.go.pack(side='left')
        ttk.Button(buttons,text='Exportar selecionadas para FASTA…',command=self.export_selected).pack(side='left',padx=6)
        ttk.Button(buttons,text='Cancelar',command=self.cancel).pack(side='left')
        ttk.Button(buttons,text='Abrir resultados',command=self.open_results).pack(side='left',padx=6)
        self.log=tk.Text(self,height=9,wrap='word',font=('Consolas',9));self.log.pack(fill='both',expand=True,pady=8)
        self.after(150,self.poll)
    def choose(self,key):
        p=filedialog.askdirectory() if key=='output' else filedialog.askopenfilename()
        if p:self.values[key].set(p)
    def export_selected(self):
        docs=[self.app.docs[int(i)] for i in self.app.table.selection()]
        if not docs:return
        p=filedialog.asksaveasfilename(defaultextension='.fasta')
        if p:SeqIO.write([d.record for d in docs],p,'fasta');self.values['input'].set(p)
    def open_results(self):
        if getattr(self,'run_dir',None):os.startfile(self.run_dir)
    def cancel(self):
        if self.process and self.process.poll() is None:
            subprocess.run(['taskkill','/PID',str(self.process.pid),'/T','/F'],capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    def start(self):
        if self.running or self.app.busy:return
        try:
            config={k:v.get().strip() for k,v in self.values.items()}
            config.update(mode=self.mode.get(),criterion=self.criterion.get(),cores=self.cores.get(),boot=self.boot.get(),model=self.model.get(),rate=self.rate.get(),generations=self.generations.get(),distro=self.distro.get())
            if not Path(config['input']).is_file():raise ValueError('Selecione um arquivo de entrada válido.')
            if not config['output'] or not config['engine']:raise ValueError('Informe ferramenta e pasta de resultados.')
            if config['cores']<1 or config['generations']<1000 or (config['boot']!=0 and config['boot']<1000):raise ValueError('Revise CPUs, gerações (≥1000) e bootstrap (0 ou ≥1000).')
            if 'NGS' not in config['mode']:
                if not Path(config['engine']).is_file():raise ValueError('Selecione o executável instalado.')
                config['engine']=str(Path(config['engine']).resolve())
            if config['mate'] and not Path(config['mate']).is_file():raise ValueError('FASTQ R2 não encontrado.')
            self.run_dir=Path(config['output']).resolve()/('seqstudio_'+uuid.uuid4().hex[:12]);self.run_dir.mkdir(parents=True)
            self.running=True;self.app.busy=True;self.go.configure(state='disabled');self.log.delete('1.0','end')
            threading.Thread(target=self.worker,args=(config,self.run_dir),daemon=True).start()
        except Exception as e:self.app.error(e)
    def execute(self,args,folder,stdout=None):
        self.jobs.put(('log',subprocess.list2cmdline(args)+'\n'))
        with (folder/'console.log').open('a',encoding='utf-8') as log:
            self.process=subprocess.Popen(args,cwd=folder,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            for line in self.process.stdout:
                log.write(line);self.jobs.put(('log',line))
            code=self.process.wait()
            if code:raise RuntimeError(f'Ferramenta encerrou com código {code}. Consulte console.log.')
    def worker(self,c,folder):
        try:
            (folder/'parameters.json').write_text(json.dumps(c,ensure_ascii=False,indent=2),encoding='utf-8')
            mode=c['mode'];engine=c['engine'];source=Path(c['input']).resolve()
            if 'NGS' in mode:
                def linux(path):
                    result=subprocess.run(['wsl.exe','-d',c['distro'],'--','wslpath','-a',str(path)],capture_output=True,text=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                    if result.returncode:raise ValueError('WSL/SPAdes indisponível: '+result.stderr+result.stdout)
                    return result.stdout.strip()
                args=['wsl.exe','-d',c['distro'],'--',engine,'-t',str(c['cores']),'-m','4','-o',linux(folder)+'/spades']
                args+=['-1',linux(source),'-2',linux(Path(c['mate']).resolve())] if c['mate'] else ['-s',linux(source)]
            else:
                records=list(SeqIO.parse(source,'fasta'))
                if len(records)<2:raise ValueError('São necessárias pelo menos duas sequências FASTA.')
                if any(set(str(r.seq).upper())-set('ACGTRYSWKMBDHVN-') for r in records):raise ValueError('Este fluxo aceita DNA/IUPAC; remova caracteres inválidos.')
                mapping={f'T{i+1:04d}':r.id for i,r in enumerate(records)}
                for name,r in zip(mapping,records):r.id=name;r.description=''
                SeqIO.write(records,folder/'input.fasta','fasta');(folder/'names.json').write_text(json.dumps(mapping,indent=2),encoding='utf-8')
                if 'MAFFT' in mode:
                    if engine.lower().endswith('.bat'):
                        # cmd expansion is forbidden in external paths.
                        if any(ch in engine or ch in str(folder) for ch in '&|<>^%!\r\n'):raise ValueError('MAFFT .bat: use pastas sem metacaracteres do shell.')
                        args=['cmd.exe','/d','/c',engine,'--auto','--thread',str(c['cores']),'--out','alignment.fasta','input.fasta']
                    else:raise ValueError('No Windows, selecione mafft.bat do pacote oficial.')
                elif 'CAP3' in mode:args=[engine,'input.fasta']
                else:
                    if len(records)<4 or len({len(r) for r in records})!=1:raise ValueError('Filogenia exige ≥4 sequências já alinhadas com comprimentos iguais.')
                    if 'MrBayes' in mode:
                        model=c['model'];nst={'JC':1,'F81':1,'K80':2,'HKY':2,'SYM':6,'GTR':6}[model]
                        freq='fixed(equal)' if model in ['JC','K80','SYM'] else 'dirichlet(1,1,1,1)'
                        matrix='\n'.join(r.id+' '+str(r.seq) for r in records)
                        nexus=f'#NEXUS\nbegin data; dimensions ntax={len(records)} nchar={len(records[0])}; format datatype=dna missing=? gap=-; matrix\n{matrix}\n; end;\nbegin mrbayes; set autoclose=yes nowarn=yes; lset nst={nst} rates={c["rate"]}; prset statefreqpr={freq}; mcmcp ngen={c["generations"]} nruns=2 nchains=4 samplefreq=100 printfreq=1000 diagnfreq=1000; mcmc; sump relburnin=yes burninfrac=0.25; sumt relburnin=yes burninfrac=0.25; end;\n'
                        (folder/'analysis.nex').write_text(nexus,encoding='ascii');args=[engine,'analysis.nex']
                    else:
                        args=[engine,'-s','input.fasta','-st','DNA','-m','MFP' if 'ML' in mode else 'MF','-mset','JC,F81,K80,HKY,SYM,GTR','-mrate','E,I,G,I+G','-merit',c['criterion'],'-nt',str(c['cores']),'-seed','1729','-pre','analysis']
                        if 'ML' in mode and c['boot']:args+=['-B',str(c['boot'])]
            (folder/'command.json').write_text(json.dumps(args,indent=2),encoding='utf-8');self.execute(args,folder)
            self.jobs.put(('done','Processamento concluído. Resultados: '+str(folder)+'\nMrBayes: conclusão da execução não comprova convergência.'))
        except Exception as e:self.jobs.put(('done','Falha: '+str(e)))
    def poll(self):
        try:
            while True:
                kind,msg=self.jobs.get_nowait();self.log.insert('end',msg+'\n' if kind=='done' else msg);self.log.see('end')
                if kind=='done':self.running=False;self.app.busy=False;self.go.configure(state='normal')
        except queue.Empty:pass
        self.after(150,self.poll)
