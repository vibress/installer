"""Exercise the owner-only gate with synthetic decisions, never a real approval."""
import datetime as dt
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('admission', ROOT / 'scripts/rehearsal/check_solo_admission.py')
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


class SoloAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.now = dt.datetime(2026, 12, 4, 12, tzinfo=dt.timezone.utc)
        self.record = {**gate.PINS, 'decisionReference': 'fixture-only', 'installerRevision': 'a' * 40,
                       'issuedAt': '2026-12-04T11:00:00Z', 'expiresAt': '2026-12-04T23:00:00Z'}
        self.env = {**gate.CONTEXT, 'APPROVED_KEY': gate.PINS['testKeyFingerprint'],
                    'APPROVAL_REFERENCE': 'fixture-only', 'GITHUB_SHA': 'a' * 40}

    def admit(self):
        return gate.admit({**self.env, 'SOLO_AUTHORIZATION': json.dumps(self.record)}, self.now)

    def test_valid_nonproduction_record(self):
        result = self.admit()
        self.assertEqual(result['authorization'], self.record)
        self.assertFalse(result['independentHumanReview'])
        self.assertFalse(result['productionAuthorized'])

    def test_wrong_context(self):
        for name in gate.CONTEXT:
            with self.subTest(name=name):
                old = self.env[name]
                self.env[name] = 'wrong'
                with self.assertRaises(ValueError):
                    self.admit()
                self.env[name] = old

    def test_wrong_input(self):
        for name in ('APPROVED_KEY', 'APPROVAL_REFERENCE', 'GITHUB_SHA'):
            with self.subTest(name=name):
                old = self.env[name]
                self.env[name] = 'wrong'
                with self.assertRaises(ValueError):
                    self.admit()
                self.env[name] = old

    def test_wrong_record_pins(self):
        for name in (*gate.PINS, 'installerRevision', 'decisionReference'):
            with self.subTest(name=name):
                old = self.record[name]
                self.record[name] = 'wrong'
                with self.assertRaises(ValueError):
                    self.admit()
                self.record[name] = old

    def test_missing_or_extra_fields(self):
        old = self.record.pop('mode')
        with self.assertRaises(ValueError):
            self.admit()
        self.record['mode'] = old
        self.record['extra'] = True
        with self.assertRaises(ValueError):
            self.admit()

    def test_missing_malformed_duplicate_or_oversized_json(self):
        for raw in ('', '[', '[]', '{"mode":"a","mode":"b"}', 'x' * 4097):
            with self.subTest(raw=raw[:20]), self.assertRaises(ValueError):
                gate.admit({**self.env, 'SOLO_AUTHORIZATION': raw}, self.now)

    def test_time_window(self):
        for issued, expires in (
            ('2026-12-04T11:00:00Z', '2026-12-04T12:00:00Z'),
            ('2026-12-04T13:00:00Z', '2026-12-04T14:00:00Z'),
            ('2026-12-03T11:00:00Z', '2026-12-04T23:00:00Z'),
            ('2026-12-04T11:00:00Z', '2027-01-03T00:00:00Z'),
            ('2026-12-04T11:00:00Z', 'invalid'),
        ):
            with self.subTest(issued=issued, expires=expires), self.assertRaises(ValueError):
                self.record.update(issuedAt=issued, expiresAt=expires)
                self.admit()

    def test_revoked_or_wrong_types(self):
        for name, value in (('revoked', True), ('revoked', 0), ('schemaVersion', True)):
            with self.subTest(name=name, value=value):
                old = self.record[name]
                self.record[name] = value
                with self.assertRaises(ValueError):
                    self.admit()
                self.record[name] = old


if __name__ == '__main__':
    unittest.main()
