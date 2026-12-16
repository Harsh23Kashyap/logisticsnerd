import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

import install_ministral_gguf as installer


class InstallerTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.cache = Path(folder.name)
        data = {'Modelfile': b'template', 'LICENSE-2.0.txt': b'license', installer.FILE: b'1234'}
        for i in range(1, 5):
            data[f'{installer.FILE}.part{i}'] = str(i).encode()
        data['SHA256SUMS'] = ''.join(f'{hashlib.sha256(v).hexdigest()}  {k}\n' for k, v in data.items()).encode()
        self.data = data

        def get(request):
            name = request.url.path.split('/')[-1]
            return httpx.Response(200, content=data[name])

        client = httpx.Client(transport=httpx.MockTransport(get))
        self.enterContext(patch.object(installer, 'CACHE', self.cache))
        self.enterContext(patch.object(installer, 'MANIFEST', hashlib.sha256(data['SHA256SUMS']).hexdigest()))
        self.enterContext(patch('httpx.Client', return_value=client))
        self.enterContext(patch('shutil.which', return_value='ollama'))
        self.run_command = self.enterContext(patch('subprocess.run'))

    def test_import_uses_verified_parts_in_order(self):
        installer.main()
        self.assertEqual((self.cache / installer.FILE).read_bytes(), b'1234')
        self.run_command.assert_any_call(['ollama', 'create', installer.MODEL, '-f', 'Modelfile'],
                                         cwd=self.cache, check=True)

    def test_damage_blocks_import(self):
        self.data[installer.FILE + '.part3'] = b'bad'
        with self.assertRaisesRegex(SystemExit, 'Checksum mismatch'):
            installer.main()
        self.run_command.assert_called_once_with(['ollama', 'list'], check=True)
