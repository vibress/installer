import gzip
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import prepare_bootstrap as b


class BootstrapTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.stage = root / 'stage'
        self.parent = root / 'output'
        self.stage.mkdir(mode=0o700)
        self.parent.mkdir(mode=0o700)
        self.version = '1.2.0'
        self.revision = 'a' * 40
        self.archive = f'vibress-dist-v{self.version}.tar.gz'
        self.files = {name: b'fixture\n' for name in b.FILES}
        self.files['scripts/install.sh'] = b'#!/usr/bin/env bash\nexit 99\n'
        self.bundle = self.make_bundle()
        self.desc = dict(schemaVersion=1, repository='vibress/vibress', version=self.version,
                         tag='v' + self.version, revision=self.revision, composeFile='compose.dist.yml',
                         composeSha256='sha256:' + b.digest(self.files['compose.dist.yml']),
                         distBundleSha256='sha256:' + b.digest(self.bundle))
        self.write_assets()

    def make_bundle(self, extra=None):
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode='w:gz', format=tarfile.GNU_FORMAT) as archive:
            for name in sorted(b.DIRS):
                info = tarfile.TarInfo(name)
                info.type = tarfile.DIRTYPE
                archive.addfile(info)
            for name, data in self.files.items():
                info = tarfile.TarInfo('./' + name)
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))
            if extra is not None:
                archive.addfile(extra, io.BytesIO(b'x' * extra.size))
        return buf.getvalue()

    def write(self, name, data):
        p = self.stage / name
        p.write_bytes(data)
        p.chmod(0o600)

    def write_assets(self):
        self.desc['distBundleSha256'] = 'sha256:' + b.digest(self.bundle)
        raw = json.dumps(self.desc).encode()
        self.pin = b.digest(raw)
        self.write(b.DESCRIPTOR, raw)
        self.write(b.DESCRIPTOR + '.sig', b'signature fixture')
        self.write(b.DESCRIPTOR + '.pem', b'certificate fixture')
        self.write(self.archive, self.bundle)

    def prepare(self):
        return b.prepare(self.stage, self.parent, self.version, self.revision, self.pin)

    def reject(self, message):
        with patch.object(b.subprocess, 'run', side_effect=self.fake_cosign()):
            with self.assertRaisesRegex(ValueError, message):
                self.prepare()
        self.assertEqual(list(self.parent.iterdir()), [])

    def fake_cosign(self, version='v2.6.1', verify_side_effect=None):
        def runner(args, **kwargs):
            if args[:2] == ['cosign', 'version']:
                return subprocess.CompletedProcess(args, 0, stdout=f'GitVersion:    {version}\n', stderr='')
            if verify_side_effect is not None:
                raise verify_side_effect
            return subprocess.CompletedProcess(args, 0, stdout='', stderr='')
        return runner

    def test_success_no_execution(self):
        with patch.object(b.subprocess, 'run', side_effect=self.fake_cosign('v2.6.1')) as verify:
            output = self.prepare()
        args = verify.call_args.args[0]
        self.assertEqual(args[:2], ['cosign', 'verify-blob'])
        self.assertNotIn('--new-bundle-format=false', args)
        self.assertIn(b.SIGNER, args)
        self.assertIn(b.ISSUER, args)
        self.assertEqual(verify.call_count, 2)
        self.assertEqual((output / 'bootstrap-install.sh').read_bytes(), self.files['scripts/install.sh'])
        self.assertEqual((output / self.archive).read_bytes(), self.bundle)
        self.assertEqual(len(list(output.iterdir())), 6)
        self.assertEqual(output.stat().st_mode & 0o777, 0o700)
        self.assertTrue(all(p.stat().st_mode & 0o777 == 0o600 for p in output.iterdir()))
        self.assertEqual((output / 'SHA256SUMS').read_text(), f'{b.digest(self.bundle)}  {self.archive}\n{self.pin}  {b.DESCRIPTOR}\n')

    def test_cosign_v3_passes_legacy_bundle_flag(self):
        with patch.object(b.subprocess, 'run', side_effect=self.fake_cosign('v3.1.5')) as verify:
            self.prepare()
        args = verify.call_args.args[0]
        self.assertEqual(args[:3], ['cosign', 'verify-blob', '--new-bundle-format=false'])

    def test_unsupported_cosign_version_rejected(self):
        with patch.object(b.subprocess, 'run', side_effect=self.fake_cosign('v4.0.0')):
            with self.assertRaisesRegex(ValueError, 'Unsupported cosign version'):
                self.prepare()
        self.assertEqual(list(self.parent.iterdir()), [])

    def test_wrong_pin(self):
        self.pin = '0' * 64
        self.reject('Descriptor digest mismatch')

    def test_wrong_revision(self):
        self.revision = 'b' * 40
        self.reject('Descriptor identity mismatch')

    def test_modified_archive(self):
        self.write(self.archive, b'wrong bytes')
        self.reject('Bundle digest mismatch')

    def test_wrong_compose(self):
        self.desc['composeSha256'] = 'sha256:' + '0' * 64
        self.write_assets()
        self.reject('Compose digest mismatch')

    def test_missing_member(self):
        del self.files['scripts/restore.sh']
        self.bundle = self.make_bundle()
        self.write_assets()
        self.reject('Missing required bundle files')

    def test_duplicate_member(self):
        info = tarfile.TarInfo('./scripts/install.sh')
        self.bundle = self.make_bundle(info)
        self.write_assets()
        self.reject('Duplicate or excess')

    def test_traversal_member(self):
        del self.files['scripts/restore.sh']
        info = tarfile.TarInfo('./../escape')
        self.bundle = self.make_bundle(info)
        self.write_assets()
        self.reject('Unexpected archive member')

    def test_link_member(self):
        del self.files['scripts/restore.sh']
        info = tarfile.TarInfo('./scripts/restore.sh')
        info.type = tarfile.SYMTYPE
        info.linkname = '/etc/passwd'
        self.bundle = self.make_bundle(info)
        self.write_assets()
        self.reject('Unexpected archive member')

    def test_expansion_limit(self):
        self.bundle = gzip.compress(b'\0' * (16 * b.MIB + 1))
        self.write_assets()
        self.reject('Expanded bundle limit')

    def test_signature_failure_cleans_copy(self):
        with patch.object(b.subprocess, 'run', side_effect=self.fake_cosign(verify_side_effect=subprocess.CalledProcessError(1, ['cosign']))):
            with self.assertRaises(subprocess.CalledProcessError):
                self.prepare()
        self.assertEqual(list(self.parent.iterdir()), [])
        self.assertTrue((self.stage / self.archive).exists())

    def test_symlink_asset(self):
        p = self.stage / self.archive
        p.unlink()
        p.symlink_to(self.stage / b.DESCRIPTOR)
        with self.assertRaises(OSError):
            self.prepare()
        self.assertEqual(list(self.parent.iterdir()), [])

    def test_non_private_parent(self):
        self.parent.chmod(0o755)
        self.reject('Expected caller-owned private directory')

    def test_duplicate_descriptor_key(self):
        raw = b'{"schemaVersion":1,"schemaVersion":1}'
        self.write(b.DESCRIPTOR, raw)
        self.pin = b.digest(raw)
        self.reject('Duplicate descriptor key')

    def test_signature_timeout_cleans_copy(self):
        with patch.object(b.subprocess, 'run', side_effect=self.fake_cosign(verify_side_effect=subprocess.TimeoutExpired(['cosign'], 120))):
            with self.assertRaises(subprocess.TimeoutExpired):
                self.prepare()
        self.assertEqual(list(self.parent.iterdir()), [])

    def test_actual_gnu_tar_layout(self):
        source = Path(self.tmp.name) / 'bundle'
        source.mkdir()
        for name, data in self.files.items():
            path = source / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(data)
        archive = Path(self.tmp.name) / 'gnu.tar.gz'
        subprocess.run(['tar', '-C', str(source), '-czf', str(archive), '.'], check=True)
        self.bundle = archive.read_bytes()
        self.write_assets()
        with patch.object(b.subprocess, 'run', side_effect=self.fake_cosign()):
            self.assertEqual((self.prepare() / 'bootstrap-install.sh').read_bytes(), self.files['scripts/install.sh'])


if __name__ == '__main__':
    unittest.main()
