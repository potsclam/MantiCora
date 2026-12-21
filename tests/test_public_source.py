# SPDX-License-Identifier: GPL-3.0-only
import ast,json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
class PublicSourceTests(unittest.TestCase):
 def test_version_and_no_bundled_engines(self):
  tree=ast.parse((ROOT/'app.py').read_text(encoding='utf-8'))
  value=next(n.value.value for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='VERSION' for t in n.targets))
  self.assertEqual(value,'0.7.26');self.assertFalse((ROOT/'engines').exists())
 def test_cap3_external_configuration(self):
  import engines_api
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);external=root/'configured-tool.txt';external.write_text('test stub, not executable')
   config=root/'engines.json';config.write_text(json.dumps({'cap3':str(external)}))
   with patch.object(engines_api,'engine_settings',return_value=config):self.assertEqual(engines_api.locate('cap3'),external.resolve())
 def test_library_selection_reaches_analysis_source(self):
  from interface_actions import InterfaceActions
  app=SimpleNamespace(docs=['a','b','c'],foldertree=SimpleNamespace(selection=lambda:('doc:0','doc:2')),table=SimpleNamespace(selection=lambda:('1',)),_document_selection_panel='library')
  self.assertEqual(InterfaceActions.selected_documents(app),['a','c'])
  app._document_selection_panel='table';self.assertEqual(InterfaceActions.selected_documents(app),['b'])
 def test_public_binary_bundle_remains_blocked(self):
  from distribution.package_release import build,check_policy
  with self.assertRaises(ValueError):build(with_engines=True)
  with self.assertRaises(ValueError):check_policy(True)
if __name__=='__main__':unittest.main()
