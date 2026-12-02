import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1] / 'bin/vibress-prepare-install'


class PrepareTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.bin = self.root / 'trusted tools'
        self.bin.mkdir()
        self.script = self.bin / SOURCE.name
        shutil.copyfile(SOURCE, self.script)
        self.log = self.root / 'calls'
        self.parent = self.root / 'private staging'
        self.target = self.root / 'not installed'
        self.env = dict(os.environ, CALLS=str(self.log))
        self.stub('vibress-preflight', 'printf "%s\\n" preflight "$@" >> "$CALLS"; echo checks; exit "${PREFLIGHT_EXIT:-0}"')
        self.stub('vibress-fetch-release', 'printf "%s\\n" fetch "$@" >> "$CALLS"; printf "/private/staged\\n"; exit "${FETCH_EXIT:-0}"')
        self.args = ['--version', '1.2.0', '--revision', 'a'*40,
                     '--descriptor-sha256', 'b'*64, '--output-parent', str(self.parent),
                     '--dir', str(self.target), '--lang', 'ar']

    def stub(self, name, content):
        (self.bin / name).write_text('#!/bin/bash\n' + content + '\n')

    def run_prepare(self, args=None, **env):
        return subprocess.run(['/bin/bash', str(self.script), *(self.args if args is None else args)],
                              cwd=self.root, env=dict(self.env, **env), capture_output=True,
                              text=True, timeout=5)

    def events(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def test_order_arguments_stdout_and_no_mutation(self):
        result = self.run_prepare()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, '/private/staged\n')
        self.assertIn('checks', result.stderr)
        self.assertEqual(self.events(), ['preflight', '--dir', str(self.target), '--lang', 'ar', '--prepare-release',
                                        'fetch', *self.args[:8], '--lang', 'ar'])
        self.assertFalse(self.target.exists())
        self.assertFalse(self.parent.exists())

    def test_failed_preflight_never_fetches(self):
        result = self.run_prepare(PREFLIGHT_EXIT='4')
        self.assertEqual(result.returncode, 4)
        self.assertNotIn('fetch', self.events())
        self.assertEqual(result.stdout, '')

    def test_fetch_failure_propagates(self):
        self.assertEqual(self.run_prepare(FETCH_EXIT='1').returncode, 1)
        self.assertIn('fetch', self.events())

    def test_invalid_arguments_do_not_run_helpers(self):
        for args in ([], self.args + ['--insecure-skip-signature-verification'],
                     self.args + ['--version', '1.3.0'], self.args[:-1],
                     ['--version', 'latest', *self.args[2:]],
                     ['--version', '1.2.0-rc.1', *self.args[2:]]):
            with self.subTest(args=args):
                self.assertEqual(self.run_prepare(args).returncode, 2)
        self.assertEqual(self.events(), [])

    def test_missing_helper_fails_before_preflight(self):
        (self.bin / 'vibress-fetch-release').unlink()
        self.assertEqual(self.run_prepare().returncode, 4)
        self.assertEqual(self.events(), [])

    def bootstrap_fixture(self):
        scripts = self.root / 'scripts'
        scripts.mkdir()
        helper = scripts / 'prepare_bootstrap.py'
        helper.write_text(
            "import os,sys\n"
            "with open(os.environ['CALLS'],'a') as f: f.write('bootstrap\\n'+'\\n'.join(sys.argv[1:])+'\\n')\n"
            "if os.environ.get('BOOTSTRAP_EXIT'): sys.exit(int(os.environ['BOOTSTRAP_EXIT']))\n"
            "print('/private/bootstrap')\n"
        )
        return helper

    def test_bootstrap_orders_all_helpers_and_returns_final_path(self):
        self.bootstrap_fixture()
        r = self.run_prepare(self.args + ['--bootstrap'])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, '/private/bootstrap\n')
        self.assertIn('/private/staged', r.stderr)
        self.assertEqual(self.events(), ['preflight', '--dir', str(self.target), '--lang', 'ar', '--prepare-release',
                          'fetch', *self.args[:8], '--lang', 'ar', 'bootstrap', '--stage', '/private/staged',
                          '--output-parent', str(self.parent), *self.args[:6]])
        self.assertFalse(self.target.exists())

    def test_bootstrap_failure_propagates_and_reports_stage(self):
        self.bootstrap_fixture()
        r = self.run_prepare(self.args + ['--bootstrap'], BOOTSTRAP_EXIT='7')
        self.assertEqual(r.returncode, 7)
        self.assertEqual(r.stdout, '')
        self.assertIn('/private/staged', r.stderr)

    def test_bootstrap_not_called_after_failed_fetch(self):
        self.bootstrap_fixture()
        r = self.run_prepare(self.args + ['--bootstrap'], FETCH_EXIT='1')
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout, '')
        self.assertNotIn('bootstrap', self.events())

    def test_bootstrap_missing_helper_fails_before_preflight(self):
        r = self.run_prepare(self.args + ['--bootstrap'])
        self.assertEqual(r.returncode, 4)
        self.assertEqual(self.events(), [])

    def test_duplicate_bootstrap_rejected(self):
        self.bootstrap_fixture()
        self.assertEqual(self.run_prepare(self.args + ['--bootstrap', '--bootstrap']).returncode, 2)
        self.assertEqual(self.events(), [])

    def test_invalid_stage_output_rejected(self):
        self.bootstrap_fixture()
        self.stub('vibress-fetch-release', 'printf "/first\\n/second\\n"')
        r = self.run_prepare(self.args + ['--bootstrap'])
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout, '')
        self.assertNotIn('bootstrap', self.events())

    def test_help_does_not_run_helpers(self):
        result = self.run_prepare(['--help'])
        self.assertEqual(result.returncode, 0)
        self.assertIn('Does not extract or install', result.stdout)
        self.assertEqual(self.events(), [])


if __name__ == '__main__':
    unittest.main()
