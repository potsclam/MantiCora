# SPDX-License-Identifier: GPL-3.0-only
"""Opt-in installed-runtime acceptance tests using isolated synthetic data."""
import os,json,traceback,random
from pathlib import Path

def check_release(folder):
    folder=Path(folder).resolve();folder.mkdir(parents=True,exist_ok=True)
    os.environ['LOCALAPPDATA']=str(folder/'settings');os.environ['MANTICORA_DATA_DIR']=str(folder/'data');os.environ.pop('MANTICORA_LIBRARY_DB',None)
    report={};app=None
    try:
        from app import App,VERSION
        from core import Document,read_documents
        from Bio import SeqIO
        from Bio.Seq import Seq
        from Bio.SeqRecord import SeqRecord
        from protein_library import bank
        from oligo_library import store_for
        from library_store import LibraryStore
        from engines_api import Runner
        report['version']=VERSION
        app=App(library_path=folder/'library.sqlite3');app.withdraw()
        if (folder/'prepared.json').exists():
            assert app.docs and str(app.docs[0].record.seq).startswith('T')
            assert bank(app)[1] and store_for(app).all()
            SeqIO.write([d.record for d in app.docs if not d.analysis],folder/'export.fasta','fasta')
            assert len(list(SeqIO.parse(folder/'export.fasta','fasta')))==len([d for d in app.docs if not d.analysis])
            from linked_analysis import alignment_records
            aligned=next(d for d in app.docs if d.analysis and d.analysis['kind']=='alignment')
            rows=alignment_records(aligned,app.docs);SeqIO.write(rows,folder/'export-alignment.nex','nexus')
            assert len(list(SeqIO.parse(folder/'export-alignment.nex','nexus')))==6
            report.update(reopened=True,exported=True,links=True,ok=True)
            return
        rng=random.Random(52);base=''.join(rng.choice('ACGT') for _ in range(600));records=[]
        for j in range(6):
            seq=list(base)
            for i in rng.sample(range(600),40):seq[i]=rng.choice('ACGT')
            records.append(SeqRecord(Seq(''.join(seq)),id='Taxon'+str(j)))
        SeqIO.write(records,folder/'import.fasta','fasta');app.docs=read_documents(folder/'import.fasta');app.folders={'Teste'}
        for d in app.docs:d.folder='Teste'
        app.docs[0].replace(0,1,'T');report['import_edit']=True
        ps,pd,pf=bank(app);protein=Document(SeqRecord(Seq('MUAOX*'),id='Protein'),folder='Proteinas');protein.record.annotations['molecule_type']='protein';pd.append(protein);pf.add(protein.folder);ps.save(pd,pf)
        store_for(app).put(dict(name='Oligo teste',sequence='ACGTACGT',folder='Oligos'))
        vector=folder/'vector-backup.txt'
        if vector.exists():
            from vector_import import scan,prepare
            from vector_import_ui import install_converted
            data=scan(vector.read_text(encoding='utf-8').strip());keys={(i['kind'],g) for i in data['items'] if i['kind']=='protein' for g in i['collections']}
            converted,_,counts=prepare(data,keys);assert converted and all(d.record.annotations['molecule_type']=='protein' for d in converted)
            install_converted(app,[],converted,[],folder);report['vector_proteins']=counts['proteins']
        from linked_analysis import prepared_sources,create_linked
        sources=prepared_sources(app.docs);runner=Runner(folder/'mafft');alignment=runner.mafft([d.record for d in sources])
        linked=create_linked(dict(kind='alignment',path=str(runner.folder/'alignment.fasta'),folder=str(runner.folder)),sources);app.docs.append(linked);report['mafft']=len(alignment)
        from assembly import assemble
        reads=[SeqRecord(Seq(base[:450]),id='Read1'),SeqRecord(Seq(base[150:]),id='Read2')]
        result=assemble(Runner(folder/'cap3'),reads,[],dict(assembler='CAP3 externo',overlap=80,identity=95,trim=False))
        assert list(SeqIO.parse(result['path'],'fasta'));report['cap3']=True
        from primer_design import design
        primers=design(base,{});assert primers['pairs'];report['primer_pairs']=len(primers['pairs'])
        from analysis_windows import AnalysisWindow
        from phylo_engine import run
        app.deiconify()
        for method in ('ModelFinder','ML','MrBayes'):
            win=AnalysisWindow(app,'tree',records=alignment,method=method);win.update();assert win.runbutton.winfo_ismapped()
            options={k:v.get() for k,v in win.phylo_vars.items()};win.destroy()
            options.update(threads='1',model_set='JC,F81,K80,HKY,SYM,GTR',rate_set='E')
            if method=='ML':options.update(model='HKY',rates='Gamma',support='Nenhum',ninit='2',nstop='10')
            if method=='MrBayes':options.update(generations='1000',nruns='2',nchains='2',samplefreq='10',diagnfreq='100',alignment_name='Teste alinhamento')
            r=Runner(folder/method);res=run(r,alignment,method,options);assert Path(res.get('tree',res.get('report'))).is_file()
            if method=='MrBayes':assert (r.folder/'Teste alinhamento.bayes.con.tre').exists() and (r.folder/'Teste alinhamento.nex').exists()
            report[method]=True
        assert app.save_library();snapshot=app.library_store.base
        from unified_recovery import apply_to_app
        apply_to_app(app,snapshot);report['unified_restore']=True
        (folder/'prepared.json').write_text(json.dumps(report),encoding='utf-8');report['ok']=True
    except Exception:report.update(ok=False,error=traceback.format_exc())
    finally:
        if app is not None:
            for timer in app.tk.splitlist(app.tk.call('after','info')):app.tk.call('after','cancel',timer)
            app.destroy()
        name='reopen-result.json' if report.get('reopened') else 'release-result.json'
        (folder/name).write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
