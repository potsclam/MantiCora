# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Scientific citations and technical credits, available offline."""
import json,sys
from pathlib import Path

# Citations checked against original publications/project citation pages, 2026-11-16.
PAPERS=[
 ('MAFFT','mafft','Alinhamento múltiplo','Katoh, K.; Standley, D. M. (2013). MAFFT multiple sequence alignment software version 7: improvements in performance and usability. Molecular Biology and Evolution, 30, 772–780.','10.1093/molbev/mst010','https://mafft.cbrc.jp/alignment/software/'),
 ('IQ-TREE 2','iqtree','Filogenia por máxima verossimilhança','Minh, B. Q. et al. (2020). IQ-TREE 2: New Models and Efficient Methods for Phylogenetic Inference in the Genomic Era. Molecular Biology and Evolution, 37, 1530–1534.','10.1093/molbev/msaa015','https://iqtree.github.io/iqtree2/'),
 ('ModelFinder','iqtree','Seleção de modelos; componente do IQ-TREE','Kalyaanamoorthy, S. et al. (2017). ModelFinder: fast model selection for accurate phylogenetic estimates. Nature Methods, 14, 587–589.','10.1038/nmeth.4285','https://www.iqtree.org/ModelFinder/'),
 ('UFBoot2','iqtree','Suporte ultrarrápido, quando selecionado no IQ-TREE','Hoang, D. T. et al. (2018). UFBoot2: Improving the Ultrafast Bootstrap Approximation. Molecular Biology and Evolution, 35, 518–522.','10.1093/molbev/msx281','https://iqtree.github.io/doc/Tutorial'),
 ('MrBayes','mrbayes','Filogenia bayesiana','Ronquist, F. et al. (2012). MrBayes 3.2: Efficient Bayesian Phylogenetic Inference and Model Choice Across a Large Model Space. Systematic Biology, 61, 539–542.','10.1093/sysbio/sys029','https://nbisweden.github.io/MrBayes/manual.html'),
 ('CAP3','cap3','Montagem de novo; integração mantida','Huang, X.; Madan, A. (1999). CAP3: A DNA Sequence Assembly Program. Genome Research, 9, 868–877.','10.1101/gr.9.9.868','https://faculty.sites.iastate.edu/xqhuang/cap3-and-pcap-sequence-and-genome-assembly-programs'),
 ('BLAST+','blast','Busca local de similaridade','Camacho, C. et al. (2009). BLAST+: architecture and applications. BMC Bioinformatics, 10, 421.','10.1186/1471-2105-10-421','https://blast.ncbi.nlm.nih.gov/'),
 ('Primer3','primer3-py','Desenho de iniciadores via primer3-py; versão do wrapper','Untergasser, A. et al. (2012). Primer3—new capabilities and interfaces. Nucleic Acids Research, 40, e115.','10.1093/nar/gks596','https://primer3.org/'),
 ('Biopython','biopython','Leitura e escrita de sequências e operações biológicas','Cock, P. J. A. et al. (2009). Biopython: freely available Python tools for computational molecular biology and bioinformatics. Bioinformatics, 25, 1422–1423.','10.1093/bioinformatics/btp163','https://biopython.org/'),
 ('NumPy','numpy','Operações numéricas','Harris, C. R. et al. (2020). Array programming with NumPy. Nature, 585, 357–362.','10.1038/s41586-020-2649-2','https://numpy.org/citing-numpy/'),
 ('Matplotlib','matplotlib','Gráficos e exportação de figuras','Hunter, J. D. (2007). Matplotlib: A 2D Graphics Environment. Computing in Science & Engineering, 9, 90–95.','10.1109/MCSE.2007.55','https://matplotlib.org/stable/project/citing.html'),
 ('SPAdes','spades-native','Montagem NGS; adaptação independente nativa Windows incluída','Bankevich, A. et al. (2012). SPAdes: A New Genome Assembly Algorithm and Its Applications to Single-Cell Sequencing. Journal of Computational Biology, 19, 455–477.','10.1089/cmb.2012.0021','https://github.com/ablab/spades'),
]

def catalog():
    from engines_api import ROOT
    path=ROOT/'DEPENDENCIAS.json'
    inventory=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    versions={i['name']:i.get('version','Não registrada') for i in inventory.get('packages',[])+inventory.get('engines',[])}
    rows=[]
    for name,key,role,citation,doi,url in PAPERS:
        rows.append(dict(name=name,version=versions.get(key,'Externa / não registrada'),group='Científico',role=role,reference=citation+' DOI: '+doi,article='https://doi.org/'+doi,url=url))
    # Keep every inventoried Python/build dependency, including wrappers with no paper.
    covered={'biopython','numpy','matplotlib'}
    for item in inventory.get('packages',[]):
        if item['name'] in covered:continue
        links=[v.split(',',1)[1].strip() for v in item.get('project_urls',[]) if ',' in v]
        url=item.get('homepage') or next((v for v in links if v.startswith(('https://','http://'))),'')
        rows.append(dict(name=item['name'],version=item.get('version','Não registrada'),group='Suporte / compilação',role=item.get('scope','Dependência técnica'),reference='Projeto e documentação oficial. '+url+'\nLicença: '+item.get('license','Consultar inventário'),article='',url=url))
    for name,version,role,url in [
        ('Python',inventory.get('python','Não registrada'),'Linguagem e interpretador','https://www.python.org/'),
        ('Tkinter / Tcl / Tk','Consultar runtime','Interface gráfica','https://docs.python.org/3/library/tkinter.html'),
        ('SQLite','Consultar runtime','Banco de dados local','https://www.sqlite.org/'),
        ('zlib','Consultar runtime','Compactação dos projetos e arquivos','https://zlib.net/'),
        ('Cygwin','Conforme pacote de cada motor','Runtime do CAP3 e ferramentas Windows','https://www.cygwin.com/'),
        ('GNU Bash / Coreutils','Conforme pacote MAFFT','Utilitários distribuídos com MAFFT Windows','https://www.gnu.org/software/'),
        ('OpenBLAS / LAPACK','Conforme pacote NumPy','Bibliotecas numéricas; conferir inventário do binário','https://www.openblas.net/'),
        ('DejaVu / STIX','Conforme pacote Matplotlib','Fontes para gráficos','https://matplotlib.org/stable/users/explain/text/fonts.html'),
        ('SPAdes for Windows','4.3.0-dev · dd8a4c6c168a','Port independente; MinGW-w64, bibliotecas estáticas e Python 3.11.9 embarcado','https://github.com/MrMufasii/SPAdes-for-Windows'),
        ('Windows / WSL','Sistema do usuário','WSL somente para SPAdes opcional','https://learn.microsoft.com/windows/wsl/'),
    ]:rows.append(dict(name=name,version=version,group='Infraestrutura',role=role,reference='Documentação do projeto: '+url,article='',url=url))
    return rows

def render(rows):
    return '\n\n'.join(f"{r['name']} — {r['version']}\n{r['role']}\n{r['reference']}\n{r['url']}" for r in rows)

def show(app):
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    import webbrowser
    rows=catalog();win=tk.Toplevel(app);win.title('Programas e referências · MantiCora');win.geometry('940x680');win.minsize(700,500)
    ttk.Label(win,text='Ferramentas científicas e créditos técnicos. Cite os métodos efetivamente usados na sua análise.\nVersões do inventário local; a ficha de cada execução registra o motor utilizado.',padding=8).pack(fill='x')
    search=tk.StringVar();bar=ttk.Frame(win,padding=(8,0));bar.pack(fill='x');ttk.Label(bar,text='Buscar:').pack(side='left');ttk.Entry(bar,textvariable=search).pack(side='left',fill='x',expand=True)
    pane=ttk.Frame(win,padding=8);pane.pack(fill='both',expand=True)
    tree=ttk.Treeview(pane,columns=('version','group'),show='tree headings',selectmode='browse');tree.heading('#0',text='Programa / biblioteca');tree.heading('version',text='Versão');tree.heading('group',text='Categoria');tree.column('#0',width=350);tree.column('version',width=220);tree.column('group',width=160)
    scroll=ttk.Scrollbar(pane,command=tree.yview);scroll.pack(side='right',fill='y');tree.configure(yscrollcommand=scroll.set);tree.pack(fill='both',expand=True)
    detail=tk.Text(win,height=8,wrap='word',font=('Segoe UI',9),padx=8,pady=6);detail.pack(fill='x',padx=8)
    buttons=ttk.Frame(win,padding=8);buttons.pack(fill='x')
    def selected():return rows[int(tree.selection()[0])] if tree.selection() else None
    def display(event=None):
        r=selected();detail.configure(state='normal');detail.delete('1.0','end')
        if r:detail.insert('end',render([r]))
        detail.configure(state='disabled');article.configure(state='normal' if r and r['article'] else 'disabled');website.configure(state='normal' if r and r['url'] else 'disabled')
    def open_link(key):
        r=selected()
        if r and r[key].startswith(('https://','http://')):webbrowser.open(r[key])
    def copy():
        r=selected()
        if r:win.clipboard_clear();win.clipboard_append(render([r]))
    def export():
        p=filedialog.asksaveasfilename(parent=win,initialfile='MantiCora_programas_referencias.txt',defaultextension='.txt')
        if p:
            try:Path(p).write_text(render(rows)+'\n',encoding='utf-8')
            except OSError as e:messagebox.showerror('Exportar referências',str(e),parent=win)
    article=ttk.Button(buttons,text='Abrir artigo / DOI',command=lambda:open_link('article'));article.pack(side='left')
    website=ttk.Button(buttons,text='Site oficial',command=lambda:open_link('url'));website.pack(side='left',padx=5)
    ttk.Button(buttons,text='Copiar referência',command=copy).pack(side='left');ttk.Button(buttons,text='Exportar lista…',command=export).pack(side='left',padx=5)
    ttk.Button(buttons,text='Licenças…',command=lambda:__import__('dependency_info').show(app)).pack(side='right')
    def refresh(*args):
        tree.delete(*tree.get_children());needle=search.get().casefold()
        for i,r in enumerate(rows):
            if needle in (r['name']+' '+r['role']+' '+r['group']).casefold():tree.insert('','end',iid=str(i),text=r['name'],values=(r['version'],r['group']))
        if tree.get_children():tree.selection_set(tree.get_children()[0])
        display()
    tree.bind('<<TreeviewSelect>>',display);search.trace_add('write',refresh);refresh()
    return win
