# SPDX-License-Identifier: GPL-3.0-only
import copy
import tempfile
import unittest
from pathlib import Path
from Bio.Seq import Seq
from Bio.SeqRecord import SeqRecord
from Bio.SeqFeature import SeqFeature, SimpleLocation, CompoundLocation
from core import Document, read_documents
from linked_analysis import row_map, analysis_state, save_linked
from assembly_edit import remove_reads, undo, remaining_sources, project_features

def fixture():
    docs=[Document(SeqRecord(Seq(s),id='test_'+str(i))) for i,s in enumerate(('AAAA','TTTT','TTTT'))]
    doc=Document(SeqRecord(Seq('AAAA'),id='test_assembly'))
    doc.analysis=dict(kind='assembly',sources=[d.uid for d in docs],history=[],groups=[dict(name='Test',length=4,baseline='AAAA',rows=[row_map(d,d.base_ids[:]) for d in docs])])
    return doc,docs

class AssemblyEditTests(unittest.TestCase):
    def test_remove_consensus_coverage_undo_and_sources(self):
        doc,docs=fixture();original=[str(d.record.seq) for d in docs]
        self.assertEqual(analysis_state(doc,docs)[0]['consensus'],'TTTT')
        remove_reads(doc,0,[1,2])
        state=analysis_state(doc,docs)[0]
        self.assertEqual(state['consensus'],'AAAA');self.assertEqual(state['coverage'],[1]*4)
        self.assertEqual(remaining_sources(doc,docs,0),[docs[0]])
        self.assertEqual([str(d.record.seq) for d in docs],original)
        self.assertTrue(undo(doc));self.assertEqual(analysis_state(doc,docs)[0]['consensus'],'TTTT')
        self.assertTrue(undo(doc,True));self.assertEqual(len(remaining_sources(doc,docs,0)),1)

    def test_invalid_removal_is_atomic_and_reference_protected(self):
        doc,docs=fixture();group=doc.analysis['groups'][0]
        group['reference_uid']=docs[0].uid;group['rows'][0]['is_reference']=True
        before=copy.deepcopy(doc.analysis)
        for indices in ([0],[1,2],[],[99]):
            with self.assertRaises(ValueError):remove_reads(doc,0,indices)
            self.assertEqual(doc.analysis,before)

    def test_saved_removal_can_be_undone_after_reload(self):
        doc,docs=fixture();remove_reads(doc,0,[2])
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'test.seqstudio.json';save_linked(doc,docs,path)
            loaded=read_documents(path);restored=next(d for d in loaded if d.analysis)
            self.assertEqual(len(analysis_state(restored,loaded)[0]['rows']),2)
            self.assertTrue(undo(restored));self.assertEqual(len(analysis_state(restored,loaded)[0]['rows']),3)

    def test_projection_reverse_gaps_compound_and_overlap(self):
        doc,docs=fixture();source=docs[0]
        source.record.features=[SeqFeature(SimpleLocation(0,2,strand=1),type='CDS',qualifiers={'label':['A']}),SeqFeature(SimpleLocation(1,3,strand=-1),type='CDS',qualifiers={'label':['B']}),SeqFeature(CompoundLocation([SimpleLocation(0,1,strand=1),SimpleLocation(3,4,strand=1)]),type='misc_feature')]
        row={'doc':source,'indices':[3,2,None,1,0],'strand':-1}
        features=project_features(row)
        self.assertEqual(features[0]['segments'],[(3,5)]);self.assertEqual(features[0]['strand'],-1)
        self.assertEqual(features[1]['segments'],[(1,4)]);self.assertEqual(features[1]['strand'],1)
        self.assertEqual(features[2]['segments'],[(0,1),(4,5)])
        self.assertNotEqual(features[0]['lane'],features[1]['lane'])

    def test_feature_changes_invalidate_cache(self):
        doc,docs=fixture();self.assertEqual(analysis_state(doc,docs)[0]['rows'][0]['features'],[])
        docs[0].record.features=[SeqFeature(SimpleLocation(1,3,strand=1),type='CDS')]
        self.assertEqual(analysis_state(doc,docs)[0]['rows'][0]['features'][0]['segments'],[(1,3)])

    def test_missing_source_prevents_reassembly(self):
        doc,docs=fixture()
        with self.assertRaises(ValueError):remaining_sources(doc,docs[:2],0)

    def test_window_selection_render_and_reassembly_form(self):
        import tkinter as tk
        from types import SimpleNamespace
        from unittest.mock import patch
        from linked_view import LinkedView
        from analysis_windows import AnalysisWindow
        app=tk.Tk();app.withdraw()
        doc,docs=fixture();docs[0].record.features=[SeqFeature(SimpleLocation(0,4,strand=1),type='CDS',qualifiers={'label':['test']})]
        doc.analysis['provenance']={'id':'test-parent','parameters':{'assembler':'CAP3 externo','overlap':'50','identity':'90','threads':1}}
        app.docs=docs+[doc];app.linked_windows=[];app.sequence_windows=[];app.refresh=lambda *a:None
        try:
            with patch('conveniences.favorites'),patch('linked_view.messagebox.showerror',side_effect=AssertionError):
                view=LinkedView(app,doc);view.withdraw();app.linked_windows.append(view)
                app.update_idletasks();view.cell=20;view.draw()
                self.assertTrue(view.canvas.find_withtag('annotation'))
                event=lambda row,state=0:SimpleNamespace(x=10,y=int(row*view.rowheight+5-view.canvas.canvasy(0)),state=state)
                view.down(event(1));view.down(event(2,4));self.assertEqual(view.selected_reads,{1,2})
                view.down(event(1));view.down(event(2,1));self.assertEqual(view.selected_reads,{1,2})
                view.selected_reads={2};view.remove_reads();self.assertEqual(len(view.state()['rows']),2)
                view.reassemble()
                window=next(w for w in app.winfo_children() if isinstance(w,AnalysisWindow));window.withdraw()
                self.assertEqual(len(window.docs),2);self.assertEqual(window.assembler.get(),'CAP3 externo')
                self.assertEqual(window.values['overlap'].get(),'50');self.assertEqual(window.repeat_parent,'test-parent')
                self.assertFalse(window.running)
                view.undo_reads();self.assertEqual(len(view.state()['rows']),3)
        finally:app.destroy()

if __name__=='__main__':unittest.main()
