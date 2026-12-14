from pathlib import Path
import re
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
CORE_SIGNER_IDENTITY = (
    'https://github.com/vibress/vibress/.github/workflows/ghcr-publish.yml@refs/heads/main'
)
FORBIDDEN_STRIPE_PATTERNS = (
    re.compile(r'STRIPE_SECRET_KEY'),
    re.compile(r'STRIPE_WEBHOOK_SECRET'),
    re.compile(r'\bsk_(?:test|live)_[A-Za-z0-9]+'),
    re.compile(r'\bwhsec_[A-Za-z0-9]+'),
)


class InstallerContractInvariantTests(unittest.TestCase):
    def test_entrypoints_contain_zero_synthetic_stripe_credentials(self):
        targets = [
            REPO_ROOT / 'bin/vibress-preflight',
            REPO_ROOT / 'bin/vibress-fetch-release',
            REPO_ROOT / 'bin/vibress-prepare-install',
            REPO_ROOT / 'scripts/prepare_bootstrap.py',
        ]
        for path in targets:
            content = path.read_text(encoding='utf-8')
            for pattern in FORBIDDEN_STRIPE_PATTERNS:
                with self.subTest(file=path.name, pattern=pattern.pattern):
                    self.assertIsNone(
                        pattern.search(content),
                        f'{path.name} must not require or inject Stripe credentials',
                    )

    def test_single_core_release_signing_authority_pinned(self):
        for rel_path in ('bin/vibress-fetch-release', 'scripts/prepare_bootstrap.py'):
            content = (REPO_ROOT / rel_path).read_text(encoding='utf-8')
            with self.subTest(file=rel_path):
                self.assertIn(CORE_SIGNER_IDENTITY, content)
                self.assertNotIn('--insecure-skip-signature-verification', content)

    def test_docs_state_stripe_free_and_single_signing_authority(self):
        distribution = (REPO_ROOT / 'docs/DISTRIBUTION.md').read_text(encoding='utf-8')
        prepare_en = (REPO_ROOT / 'docs/PREPARE_INSTALL.md').read_text(encoding='utf-8')
        prepare_ar = (REPO_ROOT / 'docs/PREPARE_INSTALL.ar.md').read_text(encoding='utf-8')

        self.assertIn('Stripe-free installation', distribution)
        self.assertIn('zero Stripe credentials', distribution)
        self.assertIn('Single release-signing authority', distribution)
        self.assertIn('scripts/install.sh', distribution)
        self.assertIn('Stripe-free by default', prepare_en)
        self.assertIn('single release-signing authority', prepare_en)
        self.assertIn('خالية من Stripe افتراضيًا', prepare_ar)


if __name__ == '__main__':
    unittest.main()
