"""Offline regressions for the isolated candidate verifier (no candidate execution)."""
import base64
import importlib.util
import io
import pathlib
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import warnings
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/rehearsal/verify_candidate.py'
RUNNER = ROOT / 'scripts/rehearsal/run-native-dry-run.sh'
spec = importlib.util.spec_from_file_location('rehearsal_verifier', SCRIPT)
verifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verifier)


def archive(entries):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as z:
        for name, data in entries:
            z.writestr(name, data)
    return buffer.getvalue()


class RehearsalTests(unittest.TestCase):
    def test_zip_exact_inventory(self):
        self.assertEqual(verifier.load_zip(archive([('a', b'ok')]), {'a'}), {'a': b'ok'})
        for entries in ([('a', b'ok'), ('../extra', b'bad')], [('b', b'bad')], []):
            with self.subTest(entries=entries), self.assertRaisesRegex(ValueError, 'inventory'):
                verifier.load_zip(archive(entries), {'a'})

    def test_duplicate_zip_entry(self):
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', UserWarning)
            data = archive([('a', b'first'), ('a', b'second')])
        with self.assertRaisesRegex(ValueError, 'inventory'):
            verifier.load_zip(data, {'a'})

    def test_symlink_zip_entry(self):
        info = zipfile.ZipInfo('a')
        info.create_system = 3
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        with self.assertRaisesRegex(ValueError, 'Unsafe ZIP'):
            verifier.load_zip(archive([(info, b'target')]), {'a'})

    def test_oversized_zip_entry(self):
        with self.assertRaisesRegex(ValueError, 'Unsafe ZIP'):
            verifier.load_zip(archive([('a', b'x' * (2 * 1024 * 1024 + 1))]), {'a'})

    def test_nonregular_and_oversized_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = root / 'artifact'
            path.write_bytes(b'1234')
            self.assertEqual(verifier.read_regular(path, 4), b'1234')
            with self.assertRaisesRegex(ValueError, 'size'):
                verifier.read_regular(path, 3)
            link = root / 'link'
            link.symlink_to(path)
            with self.assertRaises(OSError):
                verifier.read_regular(link, 4)

    def test_outer_digest_checked_before_zip_parsing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / 'artifact.zip'
            path.write_bytes(b'\0' * 34723)
            with patch.object(verifier, 'load_zip') as load:
                with self.assertRaisesRegex(ValueError, 'Outer artifact identity mismatch'):
                    verifier.audit(path)
                load.assert_not_called()

    def test_signature_and_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            key, pub, data, sig = (root / n for n in ('key', 'pub', 'data', 'sig'))
            def openssl(*args):
                return subprocess.check_output(['openssl', *map(str, args)], stderr=subprocess.PIPE, timeout=10)
            openssl('genpkey', '-algorithm', 'EC', '-pkeyopt', 'ec_paramgen_curve:P-256', '-out', key)
            openssl('pkey', '-in', key, '-pubout', '-out', pub)
            data.write_bytes(b'fixture only')
            openssl('dgst', '-sha256', '-sign', key, '-out', sig, data)
            signature = base64.b64encode(sig.read_bytes())
            fingerprint = verifier.sha(openssl('pkey', '-pubin', '-in', pub, '-outform', 'DER'))
            with patch.object(verifier, 'KEY', fingerprint):
                verifier.signature(pub.read_bytes(), data.read_bytes(), signature)
                with self.assertRaisesRegex(ValueError, 'Signature verification failed'):
                    verifier.signature(pub.read_bytes(), b'tampered', signature)
            with patch.object(verifier, 'KEY', '0' * 64):
                with self.assertRaisesRegex(ValueError, 'fingerprint mismatch'):
                    verifier.signature(pub.read_bytes(), data.read_bytes(), signature)

    def test_runner_syntax_and_rejects_wrong_approval(self):
        subprocess.run(['bash', '-n', str(RUNNER)], check=True, timeout=10)
        with tempfile.TemporaryDirectory() as tmp:
            artifact = pathlib.Path(tmp) / 'artifact'
            artifact.write_bytes(b'fixture only')
            result = subprocess.run(['bash', str(RUNNER), str(artifact), tmp, tmp, 'amd64', '0' * 64, 'fixture'],
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 2)
            self.assertIn('Independent owner approval', result.stderr)


if __name__ == '__main__':
    unittest.main()
