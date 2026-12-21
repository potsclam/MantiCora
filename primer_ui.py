# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Primer3 dialog with explicit, reproducible input settings."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import threading,queue,json,hashlib
from pathlib import Path
from Bio.Seq import Seq
from Bio.SeqRecord import SeqRecord
from Bio.SeqFeature import SeqFeature,SimpleLocation
from Bio import SeqIO
from primer_design import DEFAULTS,design,template_info
from tooltips import Tooltip

class PrimerWindow(tk.Toplevel):
    def __init__(self,app,document):
        super().__init__(app);self.app=app;self.owner=getattr(app,'owner',app);self.document=document;self.running=False;self.events=queue.Queue();self.data=None;self.input_seq=None
        self.title('MantiCora · desenho de primers / Primer3');self.geometry('900x760');self.minsize(780,650);self.transient(app)
        self.vars={k:(tk.BooleanVar(value=v) if isinstance(v,bool) else tk.StringVar(value=str(v))) for k,v in DEFAULTS.items()}
        self.vars['product_max'].set(str(min(500,len(document.record))));self.vars['product_min'].set(str(min(100,len(document.record))))
        ttk.Label(self,text='Primer3 · '+document.record.id,font=('Segoe UI',13,'bold'),padding=10).pack(anchor='w')
        self.template_label=tk.StringVar();ttk.Label(self,textvariable=self.template_label,wraplength=850,padding=(10,2)).pack(fill='x');self.describe_template()
        tabs=ttk.Notebook(self);tabs.pack(fill='x',padx=10);self.pages={}
        for title in ['Regiões / produto','Características','Tm / solução','Avançado / sonda']:
            frame=ttk.Frame(tabs,padding=10);tabs.add(frame,text=title);self.pages[title]=frame
        def field(page,key,label,tip):
            r=len(page.grid_slaves(column=0));ttk.Label(page,text=label).grid(row=r,column=0,sticky='w',padx=4,pady=4)
            entry=ttk.Entry(page,textvariable=self.vars[key],width=39);entry.grid(row=r,column=1,sticky='ew',padx=8,pady=4);page.columnconfigure(1,weight=1);Tooltip(entry,tip)
        p=self.pages['Regiões / produto']
        for key,label,tip in [('included','Região permitida (início-fim)','Em branco: todo o molde. Coordenadas inclusivas começando em 1; os primers devem caber nessa região.'),('target','Região alvo (início-fim)','Opcional: intervalo que o par deve flanquear. Deve ficar dentro da região permitida.'),('excluded','Regiões excluídas','Intervalos início-fim separados por ponto e vírgula. Os primers não podem ocupar esses trechos.'),('product_min','Produto mínimo (bp)','Comprimento da região amplificada no molde, incluindo os sítios de ligação.'),('product_max','Produto máximo (bp)','Não inclui extensões 5′; o resultado informa tamanho de ligação e tamanho total separadamente.'),('product_opt','Produto ótimo (0 desativa)','Se ativado, favorece comprimentos próximos a este valor.'),('count','Número de pares','De 1 a 100. Mais candidatos podem aumentar o tempo de busca.')]:field(p,key,label,tip)
        ttk.Button(p,text='Usar seleção como região permitida',command=self.use_selection).grid(row=8,column=1,sticky='e',pady=5)
        p=self.pages['Características']
        for key,label,tip in [('size_min','Comprimento mínimo (nt)','Região que se liga ao molde, sem a extensão 5′.'),('size_opt','Comprimento ótimo (nt)','Tamanho preferido dentro da faixa permitida.'),('size_max','Comprimento máximo (nt)','Máximo de 36 nt nesta interface.'),('tm_min','Tm mínima (°C)','Temperatura estimada da região de ligação.'),('tm_opt','Tm ótima (°C)','Temperatura preferida para o primer.'),('tm_max','Tm máxima (°C)','Limite superior para Tm da região de ligação.'),('tm_difference','Diferença máxima de Tm do par (°C)','Limita a diferença entre forward e reverse.'),('gc_min','GC mínimo (%)','Porcentagem mínima de G/C na região de ligação.'),('gc_max','GC máximo (%)','Porcentagem máxima de G/C na região de ligação.'),('gc_clamp','G/C exigidos na ponta 3′','Número de bases G/C consecutivas exigidas na extremidade 3′; 0 desativa.'),('max_poly','Homopolímero máximo (nt)','Maior repetição de uma única base permitida.'),('spacing','Distância mínima entre candidatos 3′','−1 permite reutilizar primers entre pares; 0 evita reutilizar o mesmo primer; positivo exige separação em bases.')]:field(p,key,label,tip)
        p=self.pages['Tm / solução']
        for key,label,tip in [('mono','Sais monovalentes (mM)','Concentração usada no cálculo de Tm.'),('divalent','Mg²⁺ / divalentes (mM)','Concentração de sais divalentes usada pelo Primer3.'),('dntp','dNTPs (mM)','Concentração total de dNTPs para o modelo de correção salina.'),('dna','Oligonucleotídeo (nM)','Concentração efetiva de oligo usada na estimativa de Tm.')]:field(p,key,label,tip)
        for r,key,label,choices in [(5,'tm_formula','Modelo de Tm',['1 · SantaLucia 1998','0 · Breslauer/Rychlik']),(6,'salt_formula','Correção salina',['1 · SantaLucia 1998','0 · Schildkraut/Lifson','2 · Owczarzy 2004'])]:
            ttk.Label(p,text=label).grid(row=r,column=0,sticky='w',pady=8);self.vars[key].set(choices[0]);box=ttk.Combobox(p,textvariable=self.vars[key],values=choices,state='readonly',width=35);box.grid(row=r,column=1,sticky='ew',padx=8);Tooltip(box,'A fórmula selecionada é enviada ao Primer3 e registrada nos resultados.')
        ttk.Label(p,text='As condições devem refletir a reação pretendida. As estimativas não comprovam eficiência ou especificidade.',wraplength=700).grid(row=7,column=0,columnspan=2,pady=15,sticky='w')
        p=self.pages['Avançado / sonda']
        for key,label,tip in [('hairpin','Hairpin máximo (Tm °C)','Limite termodinâmico para estrutura intramolecular.'),('self_any','Autodímero máximo (Tm °C)','Limite de complementaridade termodinâmica local.'),('self_end','Autodímero 3′ máximo (Tm °C)','Limite termodinâmico para complementaridade ancorada em 3′.'),('pair_any','Heterodímero máximo (Tm °C)','Limite de complementaridade termodinâmica entre os primers do par.'),('pair_end','Heterodímero 3′ máximo (Tm °C)','Limite termodinâmico entre pontas 3′ do par.'),('existing_forward','Forward existente (5′→3′)','Opcional: fixa este primer de ligação e procura um parceiro. Informe sem extensão.'),('existing_reverse','Reverse existente (5′→3′)','Opcional: sequência do oligo reverse, sem extensão. Deve corresponder ao reverso complementar do molde.'),('tail_forward','Extensão 5′ forward','Bases adicionadas antes do primer. O Primer3 considera a extensão nas estruturas secundárias; Tm/GC referem-se à ligação.'),('tail_reverse','Extensão 5′ reverse','Escreva a extensão já na orientação 5′→3′ do oligo reverse.')]:field(p,key,label,tip)
        ttk.Checkbutton(p,text='Desenhar também sonda interna',variable=self.vars['probe']).grid(row=10,column=0,columnspan=2,sticky='w',pady=5)
        for row,prefix,label in [(11,'probe_size','Sonda: tamanho mín. / ótimo / máx.'),(12,'probe_tm','Sonda: Tm mín. / ótima / máx. (°C)')]:
            ttk.Label(p,text=label).grid(row=row,column=0,sticky='w');line=ttk.Frame(p);line.grid(row=row,column=1,sticky='w')
            for suffix in ['min','opt','max']:ttk.Entry(line,textvariable=self.vars[prefix+'_'+suffix],width=8).pack(side='left',padx=3)
        controls=ttk.Frame(self,padding=8);controls.pack(fill='x');self.runbtn=ttk.Button(controls,text='Desenhar com Primer3',command=self.start);self.runbtn.pack(side='right');ttk.Button(controls,text='Restaurar padrões',command=self.defaults).pack(side='left')
        self.status=tk.StringVar(value='Sem teste automático em bancos externos. Confira os candidatos antes do uso.');ttk.Label(self,textvariable=self.status,wraplength=840,padding=6).pack(fill='x')
        self.result=tk.Text(self,height=5,wrap='word',font=('Consolas',9));self.result.pack(fill='both',expand=True,padx=10,pady=5)
        from conveniences import favorites
        favorites(self,app,'primers',self.vars)
        self.protocol('WM_DELETE_WINDOW',self.close);self.after(100,self.poll)
    def describe_template(self):
        try:
            info=template_info(str(self.document.record.seq))
            kind=' · consenso do documento vinculado' if self.document.analysis else ''
            self.template_label.set(f'Molde: {self.document.record.id}{kind} · {info["length"]} nt · {info["summary"]}')
        except Exception as e:self.template_label.set('Molde: '+self.document.record.id+' · '+str(e))
    def use_selection(self):
        lo,hi=self.app.sequence_editor.selection()
        if lo<hi:self.vars['included'].set(f'{lo+1}-{hi}');self.vars['target'].set('')
    def defaults(self):
        for key,value in DEFAULTS.items():self.vars[key].set(value)
        self.vars['product_max'].set(min(500,len(self.document.record)));self.vars['product_min'].set(min(100,len(self.document.record)));self.vars['tm_formula'].set('1 · SantaLucia 1998');self.vars['salt_formula'].set('1 · SantaLucia 1998')
    def start(self):
        if self.running or self.owner.busy:self.status.set('Aguarde a análise em andamento.');return
        options={k:v.get() for k,v in self.vars.items()}
        for key in ['tm_formula','salt_formula']:options[key]=int(str(options[key]).split()[0])
        self.describe_template();self.input_seq=str(self.document.record.seq);self.running=True;self.owner.busy=True;self.runbtn.configure(state='disabled');self.status.set('Primer3 está calculando os candidatos…')
        def run():
            try:self.events.put(('done',design(self.input_seq,options)))
            except Exception as e:self.events.put(('error',str(e)))
        threading.Thread(target=run,daemon=True).start()
    def poll(self):
        try:
            while True:
                kind,data=self.events.get_nowait();self.running=False;self.owner.busy=False;self.runbtn.configure(state='normal')
                if kind=='error':self.status.set(data)
                else:
                    self.data=data;self.data['template_sha256']=hashlib.sha256(self.input_seq.encode()).hexdigest();self.result.delete('1.0','end');self.result.insert('end',json.dumps(data['explain'],ensure_ascii=False,indent=2));self.status.set(f'{len(data["pairs"])} par(es) encontrado(s). Tm/GC usam somente a região de ligação.'+(' Posições ambíguas foram mascaradas como N apenas no cálculo; candidatos não contêm N.' if data.get('template_info',{}).get('counts') else ''))
                    if data['pairs']:self.show_results(data,self.input_seq)
        except queue.Empty:pass
        if self.winfo_exists():self.after(100,self.poll)
    def close(self):
        if self.running:self.status.set('Aguarde o cálculo terminar para fechar.');return
        self.destroy()
    def show_results(self,data,template):
        win=tk.Toplevel(self);win.title('Primer3 · candidatos e detalhes');win.geometry('1100x700');cols=('pair','left','right','product','tmf','tmr','penalty');tree=ttk.Treeview(win,columns=cols,show='headings',height=7,selectmode='extended')
        for col,title in zip(cols,['Par','Forward (nt)','Reverse (nt)','Produto total (bp)','Tm F (°C)','Tm R (°C)','Penalidade']):tree.heading(col,text=title);tree.column(col,width=135)
        tree.pack(fill='x',padx=8,pady=8)
        for i,r in enumerate(data['pairs']):tree.insert('','end',iid=str(i),values=(r['index'],f'{r["left_start"]+1}–{r["left_end"]}',f'{r["right_start"]+1}–{r["right_end"]}',r['product'],f'{r["tm_forward"]:.2f}',f'{r["tm_reverse"]:.2f}',f'{r["penalty"]:.3f}'))
        text=tk.Text(win,wrap='word',font=('Consolas',10));text.pack(fill='both',expand=True,padx=8)
        def details(event=None):
            if tree.selection():text.delete('1.0','end');text.insert('end',json.dumps(data['pairs'][int(tree.selection()[0])],ensure_ascii=False,indent=2))
        tree.bind('<<TreeviewSelect>>',details);tree.selection_set('0');details()
        bar=ttk.Frame(win,padding=8);bar.pack(fill='x')
        def annotate():
            if str(self.document.record.seq)!=template:messagebox.showerror('Molde alterado','A sequência mudou. Execute o desenho novamente.',parent=win);return
            ids=tree.selection()
            if not ids:return
            d=self.document;d.checkpoint('Primers e/ou sonda desenhados com Primer3 adicionados.')
            for item in ids:
                r=data['pairs'][int(item)]
                for side,strand,seqkey in [('left',1,'forward'),('right',-1,'reverse')]:d.record.features.append(SeqFeature(SimpleLocation(r[side+'_start'],r[side+'_end'],strand=strand),type='primer_bind',qualifiers={'label':[f'Primer3_{r["index"]}_{side}'],'sequence':[r[seqkey]],'note':['Oligo 5′→3′: '+r[seqkey]+'; região anotada corresponde apenas à ligação; validar especificidade.']}))
                if r.get('probe'):d.record.features.append(SeqFeature(SimpleLocation(r['probe_start'],r['probe_end'],strand=1),type='misc_binding',qualifiers={'label':[f'Probe_{r["index"]}'],'sequence':[r['probe']]}))
            self.app.refresh()
        def export_json():
            path=filedialog.asksaveasfilename(parent=win,defaultextension='.json')
            if path:Path(path).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
        def export_fasta():
            path=filedialog.asksaveasfilename(parent=win,defaultextension='.fasta')
            if path:
                records=[]
                for r in data['pairs']:
                    for key in ['forward','reverse','probe']:
                        if r.get(key):records.append(SeqRecord(Seq(r[key]),id=f'par{r["index"]}_{key}',description='Oligo completo 5-prime to 3-prime'))
                SeqIO.write(records,path,'fasta')
        def save_oligos():
            from oligo_ui import store_of
            rows=[]
            for item in tree.selection():
                r=data['pairs'][int(item)]
                for key in ['forward','reverse','probe']:
                    if r.get(key):rows.append(dict(name=f'{self.document.record.id[:60]}_par{r["index"]}_{key}',sequence=r[key],note='Primer3 · oligo completo 5′→3′; validar especificidade.'))
            try:
                added=store_of(self.app).import_items(rows);__import__('oligo_library').refresh_library(self.app);messagebox.showinfo('Oligos',f'{len(added)} oligos adicionados ao banco.',parent=win)
            except Exception as e:messagebox.showerror('Oligos',str(e),parent=win)
        for i,(name,fn) in enumerate([('Anotar selecionados',annotate),('Salvar no banco de oligos',save_oligos),('Exportar parâmetros e resultados',export_json),('Exportar oligos FASTA',export_fasta)]):ttk.Button(bar,text=name,command=fn).grid(row=i//2,column=i%2,padx=5,pady=3,sticky='w')

def primer_dialog(app):
    document=app.require()
    if document:return PrimerWindow(app,document)
