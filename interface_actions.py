# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Original MantiCora menus and local document operations."""
import csv
import copy
import webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
from Bio import SeqIO
from Bio.Seq import Seq
from Bio.SeqRecord import SeqRecord
from core import Document,clean_dna,read_documents

class InterfaceActions:
    def open_workflow(self,mode):
        from analysis_windows import AnalysisWindow
        kind='alignment' if 'MAFFT' in mode else 'assembly' if 'Montagem' in mode else 'tree'
        win=AnalysisWindow(self,kind,method='MrBayes' if 'MrBayes' in mode else 'ModelFinder' if 'Modelo' in mode else 'ML')
        if kind=='assembly':win.assembler.set('SPAdes / WSL' if 'NGS' in mode else 'Sanger — sobreposição conservadora')
    def reverse_complement(self):
        d=self.require()
        if not d:return
        d.reverse_complement()
        if hasattr(self,'sequence_editor'):self.sequence_editor.anchor=self.sequence_editor.cursor=0
        self.refresh();self.status.set('Reverso complementar aplicado à sequência inteira. Use Desfazer para restaurar.')
    def create_sequence(self):
        win=self.dialog('Nova sequência DNA');win.geometry('600x350')
        name=tk.StringVar(value='Nova_sequencia');ttk.Label(win,text='Nome').pack(anchor='w',padx=12);ttk.Entry(win,textvariable=name).pack(fill='x',padx=12)
        text=tk.Text(win,height=8,font=('Consolas',11));text.pack(fill='both',expand=True,padx=12,pady=10)
        def apply():
            try:
                seq=clean_dna(text.get('1.0','end'));label=name.get().strip()
                if not seq or not label:raise ValueError('Informe nome e sequência.')
                d=Document(SeqRecord(Seq(seq),id=label,description='Criada manualmente'),folder=self.active_folder or 'Sem pasta');d.dirty=True
                self.docs.append(d);self.library_dirty=True;win.destroy();self.refresh(len(self.docs)-1)
            except Exception as e:self.error(e)
        ttk.Button(win,text='Criar sequência',command=apply).pack(pady=10)
    def import_directory(self):
        folder=filedialog.askdirectory(title='Importar pasta de sequências')
        if not folder:return
        paths=sorted(str(p) for p in Path(folder).rglob('*') if p.is_file() and p.suffix.lower() in {'.fa','.fna','.fasta','.fas','.gb','.gbk','.genbank','.ab1','.fq','.fastq'})
        if paths:self.import_paths(paths)
    def export_selected(self,fmt):
        docs=[self.docs[int(i)] for i in self.table.selection()]
        if not docs:self.error('Selecione um ou mais documentos na tabela.');return
        archives=[d for d in docs if d.analysis and d.analysis.get('kind')=='phylogeny']
        if archives:
            from phylo_results import open_files
            for d in archives:open_files(self,d)
            return
        ext={'fasta':'.fasta','genbank':'.gb','fastq':'.fastq','csv':'.csv'}[fmt]
        path=filedialog.asksaveasfilename(title='Exportar documentos selecionados',defaultextension=ext,filetypes=[(fmt.upper(),'*'+ext)])
        if not path:return
        try:
            if any(d.source and Path(path).resolve()==Path(d.source).resolve() for d in self.docs):raise ValueError('Escolha outro nome para preservar os arquivos de origem.')
            if fmt=='fastq' and any('phred_quality' not in d.record.letter_annotations for d in docs):raise ValueError('Todos os documentos precisam de Phred para exportar FASTQ.')
            if fmt=='csv':
                with open(path,'w',encoding='utf-8-sig',newline='') as f:
                    writer=csv.writer(f);writer.writerow(['Nome','Bases','GC_percent','Anotacoes','Pasta'])
                    for d in docs:
                        s=str(d.record.seq);canon=sum(s.count(b) for b in 'ACGT');gc=100*(s.count('G')+s.count('C'))/canon if canon else ''
                        writer.writerow([d.record.id,len(s),gc,len(d.record.features),d.folder])
            else:
                records=[]
                from linked_analysis import alignment_records
                for d in docs:
                    if fmt=='fasta' and d.analysis and d.analysis.get('kind')=='alignment':records.extend(alignment_records(d,self.docs))
                    else:records.append(d.record)
                SeqIO.write(records,path,fmt)
            self.status.set(f'{len(docs)} documento(s) exportado(s): {path}')
        except Exception as e:self.error(e)
    def extract_selection(self):
        d=self.require()
        if not d:return
        if len(getattr(self.sequence_editor,'selected_parts',[]))>1:self.error('Selecione um trecho contínuo para extrair. Copiar preserva os trechos descontínuos.');return
        lo,hi=self.sequence_editor.selection()
        if hi<=lo:self.error('Selecione um trecho no editor integrado.');return
        extracted=Document(copy.deepcopy(d.record),d.source,copy.deepcopy(d.trace),d.origins[:],d.history[:],folder=d.folder)
        extracted.trim(lo,hi);extracted.record.id=d.record.id+f'_{lo+1}_{hi}';self.docs.append(extracted);self.library_dirty=True;self.refresh(len(self.docs)-1)
    def setup_toolbar(self,bar):
        from ribbon import Ribbon
        ribbon=Ribbon(bar);ribbon.pack(fill='x');self.ribbon=ribbon
        icons={'Adicionar':'open','Exportar':'save','Sequência':'seq','Anotar / qualidade':'orf','Alinhar / montar':'align','Árvores':'tree','Identidade':'plot','Primers / PCR':'oligo','Análises':'plot','BLAST':'search'}
        labels={'Adicionar':'Abrir','Anotar / qualidade':'Anotar','Alinhar / montar':'Alinhar','Primers / PCR':'Primers / PCR'}
        def menu(label,entries):
            popup=ribbon.add(labels.get(label,label),icons.get(label,'seq'),menu=True)
            for title,fn in entries:
                if title is None:popup.add_separator()
                else:popup.add_command(label=title,command=fn,state='normal' if fn else 'disabled')
            return popup
        menu('Adicionar',[('Importar arquivos…',self.import_files),('Importar pasta…',self.import_directory),('Importar biblioteca do Vector NTI…',lambda:__import__('vector_import_ui').open_import(self)),('Nova sequência…',self.create_sequence),('Nova pasta…',self.new_folder),(None,None),('Abrir demonstração',self.demo)])
        menu('Exportar',[('Selecionadas → FASTA…',lambda:self.export_selected('fasta')),('Selecionadas → GenBank…',lambda:self.export_selected('genbank')),('Selecionadas → FASTQ…',lambda:self.export_selected('fastq')),('Tabela → CSV…',lambda:self.export_selected('csv')),(None,None),('Salvar projeto com sinais e histórico…',self.save)])
        menu('Sequência',[('Abrir sequência em nova janela',self.open_sequence_window),('Editar bases por coordenadas…',self.edit_sequence),('Reverso complementar — sequência inteira',self.reverse_complement),('Extrair seleção como novo documento',self.extract_selection),('Desfazer',self.undo),('Refazer',self.redo)])
        menu('Anotar / qualidade',[('Identificar ORFs…',lambda:__import__('extras_ui').orf_dialog(self)),('Transferir anotações entre selecionadas…',lambda:__import__('search_tools').transfer_dialog(self)),('Adicionar anotação à seleção…',self.add_feature),('Editar anotação selecionada…',lambda:self.add_feature(True)),('Cortar pontas por Phred…',self.trim_dialog),('Ver qualidade',self.show_quality_window)])
        menu('Alinhar / montar',[('Alinhamento múltiplo — MAFFT…',lambda:self.open_workflow('Alinhamento MAFFT')),('Montagem de novo — Sanger…',lambda:self.open_workflow('Montagem Sanger — CAP3')),('Montagem de novo — NGS…',lambda:self.open_workflow('Montagem NGS — SPAdes/WSL'))])
        menu('Árvores',[('Selecionar modelo — ModelFinder…',lambda:self.open_workflow('Modelo — IQ-TREE')),('Máxima verossimilhança — IQ-TREE…',lambda:self.open_workflow('Árvore ML — IQ-TREE')),('Inferência Bayesiana — MrBayes…',lambda:self.open_workflow('Árvore Bayesiana — MrBayes'))])
        menu('Identidade',[('DNA / aminoácidos — gráfico de identidade…',self.compare_dialog)])
        menu('Primers / PCR', [('Oligos / localizar iniciadores…',lambda:__import__('oligo_ui').OligoWindow(self)),('Oligo da seleção…',lambda:__import__('oligo_ui').oligo_from_selection(self)),('Localizar motivos…',lambda:__import__('oligo_ui').motif_dialog(self)),('Desenhar primers — Primer3…',lambda:__import__('extras_ui').primer_dialog(self)),('PCR in silico…',lambda:__import__('extras_ui').pcr_dialog(self))])
        menu('Análises', [('Restrição / gel virtual…',lambda:__import__('extras_ui').restriction_dialog(self)),('Diferenças entre duas sequências…',lambda:__import__('extras_ui').variants_dialog(self)),('Resultados anteriores…',lambda:__import__('analysis_windows').result_library(self))])
        menu('BLAST',[('BLASTn local entre sequências…',lambda:__import__('search_tools').blast_dialog(self)),('Abrir site NCBI BLAST (sem enviar sequência)',lambda:webbrowser.open('https://blast.ncbi.nlm.nih.gov/Blast.cgi')),('Configurar executáveis…',lambda:__import__('analysis_windows').configure_engines(self))])
    def setup_context_menus(self):
        popup=tk.Menu(self,tearoff=False)
        for title,fn in [('Copiar seleção',self.sequence_editor.copy),('Colar',self.sequence_editor.paste),('Recortar',self.sequence_editor.cut),('Anotar seleção…',self.add_feature),('Extrair seleção',self.extract_selection),('Reverso complementar — sequência inteira',self.reverse_complement)]:popup.add_command(label=title,command=fn)
        self.sequence_editor.canvas.bind('<Button-3>',lambda e:popup.tk_popup(e.x_root,e.y_root))
        self.document_clipboard=[]
        self.table.bind('<Button-3>',self.document_menu)
        self.table.bind('<F2>',lambda e:self.rename_document())
        self.foldertree.bind('<Button-3>',self.folder_menu)
        # User input chooses the authoritative panel. Programmatic refreshes of
        # the central table must not replace a multi-selection in the library.
        self._document_selection_panel='table'
        for widget,panel in ((self.foldertree,'library'),(self.table,'table'),(self.table.details,'table')):
            tag='DocumentSelectionSource'+str(widget)
            widget.bindtags((tag,)+widget.bindtags())
            for event in ('<ButtonPress-1>','<ButtonPress-3>','<KeyPress>'):
                widget.bind_class(tag,event,lambda e,p=panel:setattr(self,'_document_selection_panel',p))
    def selected_documents(self):
        if getattr(self,'_document_selection_panel','table')=='library':
            return [self.docs[int(i[4:])] for i in self.foldertree.selection() if i.startswith('doc:') and i[4:].isdigit() and int(i[4:])<len(self.docs)]
        return [self.docs[int(i)] for i in self.table.selection()]
    def rename_document(self):
        docs=self.selected_documents()
        if len(docs)!=1:return
        d=docs[0];name=simpledialog.askstring('Renomear documento','Novo nome:',initialvalue=d.record.id,parent=self)
        if name is None or not name.strip():return
        name=name.strip()
        if any(c in name for c in '\r\n\t'):self.error('Use um nome em uma única linha.');return
        if name==d.record.id:return
        d.checkpoint('Documento renomeado: '+d.record.id+' → '+name);d.record.id=name;d.record.name=name;self.refresh()
    def copy_document_names(self):
        names='\n'.join(d.record.id for d in self.selected_documents())
        if names:self.clipboard_clear();self.clipboard_append(names)
    def copy_documents(self):
        self.document_clipboard=[]
        for d in self.selected_documents():
            item=Document(copy.deepcopy(d.record),d.source,copy.deepcopy(d.trace),d.origins[:],d.history[:],folder=d.folder)
            item.analysis=copy.deepcopy(d.analysis);self.document_clipboard.append(item)
        self.status.set(f'{len(self.document_clipboard)} documento(s) copiado(s) para a área de transferência interna.')
    def paste_documents(self,reverse=False,annotations=True):
        added=[]
        for source in self.document_clipboard:
            d=Document(copy.deepcopy(source.record),source.source,copy.deepcopy(source.trace),source.origins[:],source.history[:],folder=self.active_folder or 'Sem pasta')
            d.analysis=copy.deepcopy(source.analysis)
            if d.analysis and reverse:self.error('Abra uma leitura vinculada para fazer o reverso complementar.');continue
            base=d.record.id+('_RC' if reverse else '_copia');name=base;number=2
            while any(x.record.id==name for x in self.docs):name=base+f'_{number}';number+=1
            d.record.id=name;d.record.name=name
            if not annotations:d.record.features=[]
            if reverse:d.reverse_complement()
            d.history.append('Cópia de documento criada na biblioteca.');d.dirty=True;self.docs.append(d);added.append(d)
        if added:self.library_dirty=True;self.refresh(len(self.docs)-1)
    def duplicate_documents(self):self.copy_documents();self.paste_documents()
    def reverse_selected(self):
        docs=self.selected_documents()
        if any(d.analysis for d in docs):self.error('Abra uma leitura da montagem para fazer o reverso complementar.');return
        for d in docs:d.reverse_complement()
        self.refresh();self.status.set(f'Reverso complementar aplicado a {len(docs)} documento(s). Desfazer atua no documento atual.')
    def set_topology(self,topology):
        if any(d.analysis for d in self.selected_documents()):self.error('A topologia deve ser definida em uma sequência, não no documento de montagem.');return
        for d in self.selected_documents():
            if d.record.annotations.get('topology','linear')!=topology:
                d.checkpoint('Topologia definida como '+topology+'; sem alteração ou junção de bases.');d.record.annotations['topology']=topology
        self.refresh();self.status.set('Topologia atualizada. Esta ação não une pontas nem altera bases.')
    def select_all_documents(self):
        self.table.selection_set(self.table.get_children())
    def sort_documents(self,by):
        ids=list(self.table.get_children())
        ids.sort(key=lambda i:self.docs[int(i)].record.id.casefold() if by=='name' else len(self.docs[int(i)].record))
        for pos,i in enumerate(ids):self.table.move(i,'',pos)
    def document_menu(self,event):
        row=self.table.identify_row(event.y)
        if row:
            if row not in self.table.selection():self.table.selection_set(row)
            self.table.focus(row);self.current=int(row);self.render()
        else:self.table.selection_remove(self.table.selection())
        docs=self.selected_documents();count=len(docs);menu=tk.Menu(self,tearoff=False)
        def action(label,fn,enabled=True):menu.add_command(label=label,command=fn,state='normal' if enabled else 'disabled')
        action('Renomear…  F2',self.rename_document,count==1)
        action('Copiar nome(s)',self.copy_document_names,count>0)
        menu.add_separator()
        action('Copiar documento(s)',self.copy_documents,count>0)
        action('Duplicar documento(s)',self.duplicate_documents,count>0)
        action('Colar documentos',self.paste_documents,bool(self.document_clipboard))
        action('Colar sem anotações',lambda:self.paste_documents(annotations=False),bool(self.document_clipboard))
        action('Colar reverso complementar',lambda:self.paste_documents(reverse=True),bool(self.document_clipboard))
        action('Mover para pasta…',self.move_documents,count>0)
        menu.add_separator()
        action('Reverso complementar — documento(s) inteiro(s)',self.reverse_selected,count>0)
        action('Cortar pontas por qualidade…',self.trim_dialog,count>0)
        topology=tk.Menu(menu,tearoff=False);topology.add_command(label='Circular (somente topologia)',command=lambda:self.set_topology('circular'));topology.add_command(label='Linear',command=lambda:self.set_topology('linear'));menu.add_cascade(label='Definir topologia',menu=topology,state='normal' if count else 'disabled')
        export=tk.Menu(menu,tearoff=False)
        for label,fmt in [('FASTA','fasta'),('GenBank','genbank'),('FASTQ','fastq'),('Tabela CSV','csv')]:export.add_command(label=label+'…',command=lambda f=fmt:self.export_selected(f),state='disabled' if fmt=='fastq' and any('phred_quality' not in d.record.letter_annotations for d in docs) else 'normal')
        menu.add_cascade(label='Exportar selecionados',menu=export,state='normal' if count else 'disabled')
        menu.add_separator()
        analyses=tk.Menu(menu,tearoff=False)
        for label,mode in [('Alinhamento múltiplo — MAFFT','Alinhamento MAFFT'),('Montagem Sanger — CAP3','Montagem Sanger — CAP3'),('Montagem NGS — SPAdes/WSL','Montagem NGS — SPAdes/WSL')]:analyses.add_command(label=label+'…',command=lambda m=mode:self.open_workflow(m))
        menu.add_cascade(label='Alinhar / montar (configurar entradas)',menu=analyses)
        trees=tk.Menu(menu,tearoff=False)
        for label,mode in [('Modelo — ModelFinder','Modelo — IQ-TREE'),('Máxima verossimilhança','Árvore ML — IQ-TREE'),('MrBayes','Árvore Bayesiana — MrBayes')]:trees.add_command(label=label+'…',command=lambda m=mode:self.open_workflow(m))
        menu.add_cascade(label='Árvores (requer alinhamento)',menu=trees)
        action('Identidade / SimPlot…',self.compare_dialog,count>=2 and not self.busy)
        action('BLASTn local…',lambda:__import__('search_tools').blast_dialog(self),count>0)
        action('BLAST — abrir site NCBI (sem enviar sequência)',lambda:webbrowser.open('https://blast.ncbi.nlm.nih.gov/Blast.cgi'))
        menu.add_separator()
        sort=tk.Menu(menu,tearoff=False);sort.add_command(label='Nome A–Z',command=lambda:self.sort_documents('name'));sort.add_command(label='Comprimento crescente',command=lambda:self.sort_documents('length'));menu.add_cascade(label='Ordenar tabela',menu=sort)
        action('Abrir sequência em nova janela',self.open_sequence_window,count>0)
        action('Selecionar todos',self.select_all_documents,bool(self.table.get_children()))
        action('Remover documento(s) do projeto…',self.remove_docs,count>0)
        self.document_popup=menu
        try:menu.tk_popup(event.x_root,event.y_root)
        finally:menu.grab_release()

    def folder_menu(self,event):
        if self.foldertree.identify_row(event.y)=='proteinroot' or self.foldertree.identify_row(event.y).startswith(('protein:','proteinfolder:')):return
        if self.foldertree.identify_row(event.y)=='oligoroot' or self.foldertree.identify_row(event.y).startswith(('oligo:','folder:')):return self.oligo_library.context(event)
        row=self.foldertree.identify_row(event.y)
        if not row:return
        if row.startswith('doc:'):
            self.current=int(row[4:]);self.refresh(self.current);return
        self.foldertree.selection_set(row);self.active_folder=None if row=='__all__' else row
        popup=tk.Menu(self,tearoff=False)
        popup.add_command(label='Adicionar pasta…',command=self.new_folder)
        popup.add_command(label='Renomear pasta…',command=self.rename_folder,state='normal' if self.active_folder and True else 'disabled')
        popup.add_command(label='Mover pasta…',command=self.move_folder,state='normal' if self.active_folder and True else 'disabled')
        popup.add_command(label='Excluir pasta…',command=self.delete_folder,state='normal' if self.active_folder and True else 'disabled')
        popup.add_separator();popup.add_command(label='Importar arquivos aqui…',command=self.import_files)
        try:popup.tk_popup(event.x_root,event.y_root)
        finally:popup.grab_release()
    def move_folder(self):
        old=self.active_folder
        if not old or False:return
        win=self.dialog('Mover pasta');ttk.Label(win,text='Pasta de destino',padding=10).pack()
        choices=['Local']+sorted(f for f in self.folders if f!=old and not f.startswith(old+'/'))
        value=tk.StringVar(value='Local');ttk.Combobox(win,textvariable=value,values=choices,state='readonly',width=45).pack(padx=12)
        def apply():
            if self.relocate_folder(old,value.get()):win.destroy()
        ttk.Button(win,text='Mover',command=apply).pack(pady=12)
    def show_quality_window(self):
        from matplotlib.figure import Figure
        from plot_theme import FigureCanvasTkAgg
        d=self.require()
        if not d:return
        q=d.record.letter_annotations.get('phred_quality')
        if q is None:self.error('Documento sem qualidade Phred.');return
        win=tk.Toplevel(self);win.title('Qualidade Phred');fig=Figure(figsize=(9,4));ax=fig.add_subplot();ax.plot(range(1,len(q)+1),q);ax.axhline(20,color='orange',ls='--');ax.set_xlabel('Base');ax.set_ylabel('Phred');canvas=FigureCanvasTkAgg(fig,win);canvas.get_tk_widget().pack(fill='both',expand=True)

    def relocate_folder(self,old,destination):
        dest='' if destination in ('Local','__all__','') else destination
        if old not in self.folders:return False
        if dest and dest not in self.folders:return False
        if dest==old or dest.startswith(old+'/'):
            self.status.set('Não é possível mover uma pasta para dentro dela mesma ou de uma subpasta.');return False
        new=(dest+'/' if dest else '')+old.rsplit('/',1)[-1]
        if new==old:return True
        if new in self.folders:
            self.status.set('Já existe uma pasta com esse nome no destino. Nenhuma pasta foi movida.');return False
        change=lambda f:new+f[len(old):] if f==old or f.startswith(old+'/') else f
        self.folders={change(f) for f in self.folders}
        for d in self.docs:d.folder=change(d.folder)
        self.active_folder=new;self.library_dirty=True;self.build_folders();self.refresh()
        self.status.set('Pasta movida para '+(dest or 'Local')+'. Salve o projeto para guardar a organização.')
        return True

    def setup_folder_drag(self):
        self._folder_drag=None;self._folder_target=None
        self.foldertree.tag_configure('drop_target',background='#c9e4ee')
        self.foldertree.bind('<ButtonPress-1>',self.folder_drag_start,add='+')
        self.foldertree.bind('<B1-Motion>',self.folder_drag_motion,add='+')
        self.foldertree.bind('<ButtonRelease-1>',self.folder_drag_release,add='+')
        self.foldertree.bind('<Escape>',lambda e:self.clear_folder_drag(),add='+')
        from tooltips import Tooltip
        Tooltip(self.foldertree,'Arraste uma pasta com o botão esquerdo para outra pasta. Solte sobre Local para voltar à raiz. O destaque azul indica o destino.')
    def folder_drag_start(self,event):
        self.clear_folder_drag()
        row=self.foldertree.identify_row(event.y)
        if row in self.folders and 'indicator' not in self.foldertree.identify_element(event.x,event.y):
            self._folder_drag=(row,event.x,event.y,False)
    def folder_drag_motion(self,event):
        if not self._folder_drag:return
        old,x,y,dragging=self._folder_drag
        if not dragging and abs(event.x-x)+abs(event.y-y)<7:return
        self._folder_drag=(old,x,y,True);self.foldertree.configure(cursor='hand2')
        target=self.foldertree.identify_row(event.y) if 0<=event.x<self.foldertree.winfo_width() else ''
        if target==old or target.startswith(old+'/') or target.startswith('doc:'):target=''
        from drag_feedback import cue
        cue(self.foldertree).show(target)
        if self._folder_target and self.foldertree.exists(self._folder_target):self.foldertree.item(self._folder_target,tags=())
        self._folder_target=target
        if target:
            self.foldertree.item(target,tags=('drop_target',),open=True)
            self.status.set('Solte para mover a pasta para '+('Local' if target=='__all__' else target))
        if event.y<20:self.foldertree.yview_scroll(-1,'units')
        elif event.y>self.foldertree.winfo_height()-20:self.foldertree.yview_scroll(1,'units')
        return 'break'
    def folder_drag_release(self,event):
        drag=self._folder_drag
        target=self.foldertree.identify_row(event.y) if 0<=event.x<self.foldertree.winfo_width() and 0<=event.y<self.foldertree.winfo_height() else ''
        self.clear_folder_drag()
        if drag and drag[3]:
            if target:self.relocate_folder(drag[0],target)
            return 'break'
    def clear_folder_drag(self):
        from drag_feedback import cue
        cue(self.foldertree).clear()
        target=getattr(self,'_folder_target',None)
        if target and self.foldertree.exists(target):self.foldertree.item(target,tags=())
        self._folder_target=None;self._folder_drag=None;self.foldertree.configure(cursor='')

