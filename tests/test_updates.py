# SPDX-License-Identifier: GPL-3.0-only
import hashlib,io,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import updates

class Response(io.BytesIO):
    def geturl(self):return 'https://release-assets.githubusercontent.com/test'

class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.data=b'installer fixture'
        name='MantiCora-0.7.30-setup.exe'
        self.release=dict(tag_name='v0.7.30',assets=[dict(name=name,size=len(self.data),
            digest='sha256:'+hashlib.sha256(self.data).hexdigest(),
            browser_download_url='https://github.com/potsclam/MantiCora/releases/download/v0.7.30/'+name)])
    def test_versions(self):
        for v in ['0.7.30','0.8.0','1.0.0']:
            self.assertIsNone(updates.select_asset(self.release,v))
        self.assertIsNone(updates.select_asset(dict(self.release,prerelease=True),'0.7.26'))
    def test_wrong_origin_or_missing_digest(self):
        for key in ['browser_download_url','digest']:
            with self.assertRaises(ValueError):
                updates.select_asset(dict(self.release,assets=[dict(self.release['assets'][0],**{key:''})]),'0.7.26')
    def test_integrity_and_reuse(self):
        with tempfile.TemporaryDirectory() as folder,patch('updates.metadata',return_value=self.release):
            root=Path(folder)
            for bad in [b'wrong',b'x'*len(self.data),self.data+b'x']:
                with patch('updates.urlopen',return_value=Response(bad)),self.assertRaises(ValueError):
                    updates.check('0.7.26',root)
                self.assertEqual(list(root.iterdir()),[])
            with patch('updates.urlopen',return_value=Response(self.data)) as request:
                path=updates.check('0.7.26',root)[1]
                self.assertEqual(path.read_bytes(),self.data)
                self.assertEqual(updates.check('0.7.26',root)[1],path)
                self.assertEqual(request.call_count,1)
