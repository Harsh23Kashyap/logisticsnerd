import unittest
from unittest.mock import patch

from guide_services import configure_backend


class BackendTests(unittest.TestCase):
    def test_explicit_environment_overrides_config(self):
        env = {'LOGISTICS_GUIDE_BACKEND': 'ollama'}
        configure_backend(env, {'LOGISTICS_GUIDE_BACKEND': 'mlx'})
        self.assertEqual(env['LOGISTICS_GUIDE_BACKEND'], 'ollama')

    def test_unprovisioned_mac_falls_back(self):
        env = {}
        with patch('platform.system', return_value='Darwin'), patch('platform.machine', return_value='arm64'), \
                patch('pathlib.Path.is_file', return_value=False):
            configure_backend(env, {})
        self.assertEqual(env['LOGISTICS_GUIDE_BACKEND'], 'ollama')

    def test_invalid_backend_is_rejected(self):
        with self.assertRaises(SystemExit):
            configure_backend({}, {'LOGISTICS_GUIDE_BACKEND': 'remote'})
