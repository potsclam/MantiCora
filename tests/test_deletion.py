# SPDX-License-Identifier: GPL-3.0-only
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from threading import Event
from tempfile import TemporaryDirectory
from pathlib import Path
import gc
from Bio.Seq import Seq
from Bio.SeqRecord import SeqRecord
from app import App
from core import Document
from library_store import LibraryStore, fingerprint, unpack


class DeletionTests(unittest.TestCase):
    def test_consecutive_deletions_while_saving(self):
        with TemporaryDirectory() as folder:
            store = LibraryStore(Path(folder)/'test.sqlite3')
            docs = [Document(SeqRecord(Seq('ACGT'), id=name), folder='Test')
                    for name in ('one', 'two', 'three')]
            store.save(docs, {'Test'})
            idle = []
            app = SimpleNamespace(docs=docs, folders={'Test'}, library_store=store,
                table=SimpleNamespace(selection=lambda: ('0',)),
                after_idle=idle.append, build_folders=lambda: None,
                refresh=lambda **kwargs: None, save_status=SimpleNamespace(set=lambda s: None))
            app._flush_changes = lambda: App._flush_changes(app)
            app._after_deletion = lambda: App._after_deletion(app)
            app._saved_fingerprint = fingerprint(app)
            started, release = Event(), Event()
            save = store.save_prepared
            def delayed(snapshot):
                started.set()
                if not release.wait(5):
                    raise TimeoutError()
                save(snapshot)
            oligos = SimpleNamespace(all=lambda: [], folders=lambda: [])
            with patch('oligo_library.store_for',return_value=oligos), patch('unified_recovery.protein_snapshot',return_value={}), patch.object(store,'save_prepared',delayed):
                try:
                    App.remove_docs(app)
                    idle.pop()()
                    self.assertTrue(started.wait(3))
                    first = app._save_thread
                    App.remove_docs(app)
                    idle.pop()()
                    self.assertIs(app._save_thread,first)
                    self.assertEqual(len(store.trash()),2)
                finally:
                    release.set()
                first.join(5)
                app._flush_changes()
                app._save_thread.join(5)
                app._flush_changes()
                self.assertEqual(app._saved_fingerprint,fingerprint(app))
                self.assertEqual([d.record.id for d in LibraryStore(store.path).load()[0]],['three'])
                self.assertEqual({unpack(store.restore_trash(k))[0][0].record.id for k,_,_ in store.trash()},{'one','two'})
                self.assertTrue(store.snapshots())
            gc.collect()
