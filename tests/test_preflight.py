import hashlib
import os
import pathlib
import subprocess
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / 'bin/vibress-preflight'


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name)
        self.tools = self.root / 'bin'
        self.tools.mkdir()
        # Fixed commands, never host Docker, and deterministic disk/RAM fixtures.
        for command in ('openssl', 'curl', 'cosign', 'tar', 'sed', 'grep', 'tr', 'head', 'jq', 'mktemp', 'rm', 'wc', 'chmod', 'stat'):
            self.stub(command, 'exit 0')
        self.stub('uname', 'case "$1" in -s) echo Linux;; -m) echo x86_64;; esac')
        self.stub('docker', 'case "$1" in info) echo 24.0.9;; compose) echo v2.30.0;; *) exit 99;; esac')
        self.stub('df', 'printf "header\\n/dev/fake 99999999 0 99999999 0%% /\\n"')
        self.stub('awk', 'case "$*" in *MemTotal*) echo 4194304;; *) while IFS= read -r line; do :; done; echo 99999999;; esac')
        # Actual sha256sum, called without any stubbed hashing code.
        import shutil
        real = shutil.which('sha256sum')
        if not real:
            self.skipTest('sha256sum required for test fixtures')
        (self.tools / 'sha256sum').symlink_to(real)
        timeout = shutil.which('timeout')
        if not timeout:
            self.skipTest('GNU timeout required for test fixtures')
        (self.tools / 'timeout').symlink_to(timeout)
        self.env = dict(os.environ, PATH=str(self.tools))
        self.target = self.root / 'not-created' / 'vibress'

    def stub(self, name, body):
        p = self.tools / name
        p.write_text('#!/bin/bash\n' + body + '\n')
        p.chmod(0o755)

    def run_check(self, *args):
        return subprocess.run(['/bin/bash', str(SCRIPT), '--dir', str(self.target), *args], env=self.env, text=True, capture_output=True, timeout=40)

    def test_pass_without_mutation(self):
        p = self.run_check()
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertFalse(self.target.exists())
        self.assertIn('No installation was attempted', p.stdout)

    def test_missing_tool(self):
        (self.tools / 'cosign').unlink()
        p = self.run_check()
        self.assertEqual(p.returncode, 4)
        self.assertIn('Missing: cosign', p.stderr)

    def test_prepare_release_checks_staging_dependencies(self):
        self.assertEqual(self.run_check('--prepare-release').returncode, 0)
        (self.tools / 'jq').unlink()
        self.assertEqual(self.run_check().returncode, 0)
        p = self.run_check('--prepare-release')
        self.assertEqual(p.returncode, 4)
        self.assertIn('Missing release staging prerequisite: jq', p.stderr)

    def test_prepare_and_standalone_allow_shasum_without_sha256sum(self):
        (self.tools / 'sha256sum').unlink()
        self.stub('shasum', 'exit 0')
        self.assertEqual(self.run_check().returncode, 0)
        self.assertEqual(self.run_check('--prepare-release').returncode, 0)

    def test_missing_timeout_never_queries_docker(self):
        (self.tools / 'timeout').unlink()
        marker = self.root / 'docker-called'
        self.stub('docker', f'echo called > "{marker}"')
        p = self.run_check()
        self.assertEqual(p.returncode, 4)
        self.assertIn('Missing: timeout', p.stderr)
        self.assertFalse(marker.exists())

    def test_timed_out_docker_fails_preflight(self):
        (self.tools / 'timeout').unlink()
        self.stub('timeout', '[[ "$1 $2" == "--kill-after=2s 10s" ]] || exit 99; shift 2; [[ "$1" != docker ]] || exit 124; exec "$@"')
        p = self.run_check()
        self.assertEqual(p.returncode, 4)
        self.assertIn('reachable within 10 seconds', p.stderr)
        self.assertIn('respond within 10 seconds', p.stderr)

    def test_real_timeout_bounds_unresponsive_docker(self):
        self.stub('docker', 'case "$1" in info) exec /bin/sleep 60;; compose) echo v2.30.0;; esac')
        p = subprocess.run(['/bin/bash', str(SCRIPT), '--dir', str(self.target)],
                           env=self.env, text=True, capture_output=True, timeout=18)
        self.assertEqual(p.returncode, 4)
        self.assertIn('reachable within 10 seconds', p.stderr)
        self.assertFalse(self.target.exists())

    def test_unreachable_docker(self):
        self.stub('docker', 'exit 1')
        self.assertEqual(self.run_check().returncode, 4)

    def test_old_engine(self):
        self.stub('docker', 'case "$1" in info) echo 23.0.6;; compose) echo 2.0.0;; esac')
        self.assertEqual(self.run_check().returncode, 4)

    def test_unsupported_architecture(self):
        self.stub('uname', 'case "$1" in -s) echo Linux;; -m) echo riscv64;; esac')
        self.assertEqual(self.run_check().returncode, 4)

    def test_arm64_fixture(self):
        self.stub('uname', 'case "$1" in -s) echo Linux;; -m) echo aarch64;; esac')
        self.assertEqual(self.run_check().returncode, 0)

    def test_macos_darwin_arm64_supported(self):
        self.stub('uname', 'case "$1" in -s) echo Darwin;; -m) echo arm64;; esac')
        self.stub('sysctl', 'echo 8589934592')
        self.assertEqual(self.run_check().returncode, 0)

    def test_unsupported_os(self):
        self.stub('uname', 'case "$1" in -s) echo FreeBSD;; -m) echo amd64;; esac')
        self.assertEqual(self.run_check().returncode, 4)

    def test_old_compose(self):
        self.stub('docker', 'case "$1" in info) echo 24.0.9;; compose) echo 1.29.0;; esac')
        self.assertEqual(self.run_check().returncode, 4)

    def test_low_memory(self):
        self.stub('awk', 'case "$*" in *MemTotal*) echo 1024;; *) while IFS= read -r line; do :; done; echo 99999999;; esac')
        p = self.run_check()
        self.assertEqual(p.returncode, 4)
        self.assertIn('Host RAM: cannot confirm', p.stderr)
        self.assertNotIn('Installation filesystem: cannot confirm', p.stderr)

    def test_low_disk(self):
        self.stub('awk', 'case "$*" in *MemTotal*) echo 4194304;; *) while IFS= read -r line; do :; done; echo 1024;; esac')
        p = self.run_check()
        self.assertEqual(p.returncode, 4)
        self.assertIn('Installation filesystem: cannot confirm', p.stderr)
        self.assertNotIn('Host RAM: cannot confirm', p.stderr)

    def test_arabic_summary(self):
        p = self.run_check('--lang', 'ar')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn('نجح الفحص المسبق', p.stdout)

    def test_invalid_input(self):
        for args in (('--sha256', '0'*64), ('--lang', 'xx'), ('--dir', 'relative'), ('--dir', '/tmp/a\nB=1'), ('--install',), ('--installer',)):
            with self.subTest(args=args):
                self.assertEqual(self.run_check(*args).returncode, 2)

    def test_digest_matches_and_never_executes(self):
        installer = self.root / 'install script.sh'
        marker = self.root / 'executed'
        installer.write_text(f'#!/bin/bash\ntouch "{marker}"\n')
        digest = hashlib.sha256(installer.read_bytes()).hexdigest()
        p = self.run_check('--installer', str(installer), '--sha256', digest)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertFalse(marker.exists())
        installer.write_text('tampered')
        self.assertEqual(self.run_check('--installer', str(installer), '--sha256', digest).returncode, 4)

    def test_missing_installer(self):
        self.assertEqual(self.run_check('--installer', str(self.root/'missing'), '--sha256', '0'*64).returncode, 4)


if __name__ == '__main__':
    unittest.main()
