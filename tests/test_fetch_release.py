import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'bin/vibress-fetch-release'
DESC = 'vibress-release-descriptor.json'
BUNDLE = 'vibress-dist-v1.2.0.tar.gz'
REV = 'a' * 40


class FetchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.assets = self.root / 'assets'
        self.assets.mkdir()
        self.output = self.root / 'output'
        self.output.mkdir(mode=0o700)
        self.bin = self.root / 'bin'
        self.bin.mkdir()
        self.calls = self.root / 'calls'
        self.bundle = b'not an archive: proves no extraction or execution'
        (self.assets / BUNDLE).write_bytes(self.bundle)
        (self.assets / (DESC + '.sig')).write_text('fixture signature')
        (self.assets / (DESC + '.pem')).write_text('fixture certificate')
        self.doc = dict(schemaVersion=1, repository='vibress/vibress', version='1.2.0',
                        tag='v1.2.0', revision=REV,
                        distBundleSha256='sha256:' + hashlib.sha256(self.bundle).hexdigest())
        self.write_descriptor()
        for name in ('jq', 'sha256sum', 'mktemp', 'rm', 'wc', 'chmod', 'stat', 'awk'):
            actual = shutil.which(name)
            self.assertIsNotNone(actual, f'test prerequisite {name}')
            (self.bin / name).symlink_to(actual)
        self.stub('curl', '''import json, os, pathlib, sys
args = sys.argv[1:]
with open(os.environ['CALLS'], 'a') as f: f.write(json.dumps(['curl', *args])+'\\n')
assert args[0]=='--disable'
assert args[args.index('--proto')+1]=='=https'
assert args[args.index('--proto-redir')+1]=='=https'
assert '--fail' in args and '--max-filesize' in args
url=args[-1]
assert url.startswith('https://github.com/vibress/vibress/releases/download/v1.2.0/')
asset=pathlib.Path(os.environ['ASSETS']) / url.rsplit('/',1)[-1]
if not asset.is_file(): sys.exit(22)
pathlib.Path(args[args.index('--output')+1]).write_bytes(asset.read_bytes())
''')
        self.stub('cosign', '''import json, os, sys
args=sys.argv[1:]
if args and args[0]=='version':
    ver = os.environ.get('COSIGN_VERSION', 'v2.6.1')
    print(f'GitVersion:    {ver}')
    sys.exit(0)
with open(os.environ['CALLS'],'a') as f: f.write(json.dumps(['cosign',*args])+'\\n')
assert args[0]=='verify-blob'
assert args[args.index('--certificate-identity')+1]=='https://github.com/vibress/vibress/.github/workflows/ghcr-publish.yml@refs/heads/main'
assert args[args.index('--certificate-oidc-issuer')+1]=='https://token.actions.githubusercontent.com'
assert not any('insecure' in a for a in args)
sys.exit(int(os.environ.get('COSIGN_EXIT','0')))
''')
        self.env = dict(os.environ, PATH=str(self.bin), ASSETS=str(self.assets), CALLS=str(self.calls))

    def stub(self, name, body):
        path = self.bin / name
        path.write_text(f'#!{sys.executable}\n' + body)
        path.chmod(0o700)

    def write_descriptor(self):
        (self.assets / DESC).write_text(json.dumps(self.doc))

    def pin(self):
        return hashlib.sha256((self.assets / DESC).read_bytes()).hexdigest()

    def run_check(self, *args, pin=None, env=None, default=True):
        cmd = ['/bin/bash', str(SCRIPT)]
        if default:
            cmd += ['--version', '1.2.0', '--revision', REV, '--descriptor-sha256',
                    self.pin() if pin is None else pin, '--output-parent', str(self.output)]
        return subprocess.run(cmd + list(args), env=self.env if env is None else env,
                              capture_output=True, text=True, timeout=10)

    def events(self):
        return [json.loads(x) for x in self.calls.read_text().splitlines()] if self.calls.exists() else []

    def assert_failure(self, result, reason, code=1):
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertIn(reason, result.stderr)
        self.assertEqual(list(self.output.iterdir()), [])

    def test_verified_staging_and_order(self):
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stderr)
        stage = Path(result.stdout.strip())
        self.assertEqual(stage.parent, self.output)
        self.assertEqual(stage.stat().st_mode & 0o777, 0o700)
        self.assertEqual({p.name for p in stage.iterdir()}, {DESC, DESC+'.sig', DESC+'.pem', BUNDLE, 'SHA256SUMS'})
        for p in stage.iterdir():
            self.assertEqual(p.stat().st_mode & 0o777, 0o600)
        self.assertEqual((stage/BUNDLE).read_bytes(), self.bundle)
        subprocess.run(['sha256sum', '-c', 'SHA256SUMS'], cwd=stage, check=True, capture_output=True)
        self.assertEqual([x[0] for x in self.events()], ['curl','curl','curl','cosign','curl'])
        self.assertIn('no extraction or installation', result.stderr)

    def test_descriptor_pin_mismatch(self):
        self.assert_failure(self.run_check(pin='0'*64), 'approved digest')
        self.assertEqual(len(self.events()), 1)

    def test_rejected_signature(self):
        self.assert_failure(self.run_check(env=dict(self.env,COSIGN_EXIT='1')), 'signature verification failed')
        self.assertEqual([x[0] for x in self.events()], ['curl','curl','curl','cosign'])

    def test_wrong_revision(self):
        self.doc['revision'] = 'b'*40
        self.write_descriptor()
        self.assert_failure(self.run_check(), 'invalid release descriptor')

    def test_wrong_version(self):
        self.doc.update(version='1.3.0',tag='v1.3.0')
        self.write_descriptor()
        self.assert_failure(self.run_check(), 'invalid release descriptor')

    def test_wrong_repository(self):
        self.doc['repository'] = 'other/repo'
        self.write_descriptor()
        self.assert_failure(self.run_check(), 'invalid release descriptor')

    def test_missing_bundle_digest(self):
        del self.doc['distBundleSha256']
        self.write_descriptor()
        self.assert_failure(self.run_check(), 'invalid release descriptor')

    def test_multiple_descriptors(self):
        (self.assets/DESC).write_text(json.dumps(self.doc)+'\n'+json.dumps(self.doc))
        self.assert_failure(self.run_check(), 'invalid release descriptor')

    def test_tampered_archive(self):
        (self.assets/BUNDLE).write_bytes(b'tampered')
        self.assert_failure(self.run_check(), 'archive digest mismatch')

    def test_missing_archive(self):
        (self.assets/BUNDLE).unlink()
        self.assert_failure(self.run_check(), 'download failed')

    def test_missing_signature(self):
        (self.assets/(DESC+'.sig')).unlink()
        self.assert_failure(self.run_check(), 'download failed')

    def test_oversize_descriptor(self):
        (self.assets/DESC).write_bytes(b'x'*1048577)
        self.assert_failure(self.run_check(), 'invalid asset size')

    def test_missing_tool(self):
        (self.bin/'cosign').unlink()
        self.assert_failure(self.run_check(), 'Missing prerequisite: cosign', 4)
        self.assertEqual(self.events(), [])

    def test_invalid_inputs_no_download(self):
        for args in (('--version','latest'),('--version','1.2.0-beta.1'),('--revision','bad'),
                     ('--descriptor-sha256','bad'),('--output-parent','relative'),('--helpful',)):
            with self.subTest(args=args):
                self.assert_failure(self.run_check(*args, default=False), 'Invalid arguments',2)
        self.assertEqual(self.events(), [])

    def test_no_signature_bypass(self):
        self.assert_failure(self.run_check('--insecure-skip-signature-verification'), 'Invalid arguments',2)
        self.assertEqual(self.events(), [])

    def test_reject_nonprivate_parent(self):
        self.output.chmod(0o755)
        self.assert_failure(self.run_check(), 'must not grant group or other access',4)
        self.assertEqual(self.events(), [])

    def test_never_overwrite_existing_staging(self):
        old = self.output/'.vibress-release-v1.2.0.old'
        old.mkdir()
        (old/'keep').write_text('existing')
        a = self.run_check()
        b = self.run_check('--lang','ar')
        self.assertEqual(a.returncode,0,a.stderr)
        self.assertEqual(b.returncode,0,b.stderr)
        self.assertNotEqual(a.stdout,b.stdout)
        self.assertIn('تم التحقق',b.stderr)
        self.assertEqual((old/'keep').read_text(),'existing')
        self.assertEqual(len(list(self.output.iterdir())),3)

    def test_cosign_v2_omits_new_bundle_format_flag(self):
        result = self.run_check(env=dict(self.env, COSIGN_VERSION='v2.6.1'))
        self.assertEqual(result.returncode, 0, result.stderr)
        cosign_calls = [e for e in self.events() if e[0] == 'cosign']
        self.assertEqual(len(cosign_calls), 1)
        self.assertNotIn('--new-bundle-format=false', cosign_calls[0])

    def test_cosign_v3_passes_new_bundle_format_false(self):
        result = self.run_check(env=dict(self.env, COSIGN_VERSION='v3.1.5'))
        self.assertEqual(result.returncode, 0, result.stderr)
        cosign_calls = [e for e in self.events() if e[0] == 'cosign']
        self.assertEqual(len(cosign_calls), 1)
        self.assertIn('--new-bundle-format=false', cosign_calls[0])

    def test_unsupported_cosign_version_rejected(self):
        for bad_ver in ('v1.13.1', 'v4.0.0', 'unknown'):
            with self.subTest(bad_ver=bad_ver):
                self.assert_failure(
                    self.run_check(env=dict(self.env, COSIGN_VERSION=bad_ver)),
                    'Unsupported cosign version',
                    4,
                )
        self.assertEqual(self.events(), [])


if __name__ == '__main__':
    unittest.main()
