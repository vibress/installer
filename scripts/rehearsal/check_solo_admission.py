#!/usr/bin/env python3
"""Fail-closed admission for the one pinned, non-production rehearsal only."""
import datetime as dt
import json
import os
import re
import sys


OWNER_ID = '29790195'
OWNER = 'AbdullahZaher'
PINS = {
    'schemaVersion': 1,
    'mode': 'solo-maintainer',
    'artifactId': 15765517793,
    'artifactSha256': 'd0ad027cf169dce224fa1dc0975b4844998c648310c532f61bb799d6ff0f4b55',
    'testKeyFingerprint': 'bcadb3907205d8d3f7c781aee27e25ec03984baf78c432de86846b06a2dee4c1',
    'coreRevision': 'f674de8cfefa869864f289bd7b9ccc0705ec0bcb',
    'revoked': False,
}
ARTIFACT_EXPIRY = dt.datetime(2027, 1, 2, 19, 38, 6, tzinfo=dt.timezone.utc)
CONTEXT = {
    'GITHUB_REPOSITORY': 'vibress/installer',
    'GITHUB_REF': 'refs/heads/main',
    'GITHUB_EVENT_NAME': 'workflow_dispatch',
    'GITHUB_ACTOR_ID': OWNER_ID,
    'GITHUB_ACTOR': OWNER,
    'GITHUB_TRIGGERING_ACTOR': OWNER,
    'GITHUB_RUN_ATTEMPT': '1',
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'Duplicate authorization field')
        result[key] = value
    return result


def utc(value):
    require(isinstance(value, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z', value),
            'Expected UTC timestamp')
    try:
        return dt.datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=dt.timezone.utc)
    except ValueError:
        raise ValueError('Invalid UTC timestamp') from None


def admit(env, now):
    for name, expected in CONTEXT.items():
        require(env.get(name) == expected, 'Unauthorized workflow context: ' + name)
    raw = env.get('SOLO_AUTHORIZATION', '')
    require(0 < len(raw) <= 4096, 'Missing or oversized owner authorization')
    try:
        record = json.loads(raw, object_pairs_hook=unique_object)
    except (ValueError, RecursionError):
        raise ValueError('Invalid authorization JSON') from None
    require(isinstance(record, dict) and set(record) == set(PINS) | {
        'decisionReference', 'installerRevision', 'issuedAt', 'expiresAt'}, 'Invalid authorization schema')
    for name, expected in PINS.items():
        require(type(record[name]) is type(expected) and record[name] == expected,
                'Authorization pin mismatch: ' + name)
    revision = env.get('GITHUB_SHA', '')
    require(re.fullmatch(r'[0-9a-f]{40}', revision) and record['installerRevision'] == revision,
            'Installer revision mismatch')
    ref = env.get('APPROVAL_REFERENCE', '')
    require(re.fullmatch(r'[A-Za-z0-9._:/#-]{1,300}', ref) and record['decisionReference'] == ref,
            'Decision reference mismatch')
    require(env.get('APPROVED_KEY') == PINS['testKeyFingerprint'], 'Test key input mismatch')
    issued, expires = utc(record['issuedAt']), utc(record['expiresAt'])
    require(issued <= now < expires <= ARTIFACT_EXPIRY and expires - issued <= dt.timedelta(hours=24),
            'Authorization expired, premature or exceeds 24 hours/artifact expiry')
    return {'authorization': record, 'actorId': OWNER_ID, 'actor': OWNER,
            'independentHumanReview': False, 'productionAuthorized': False}


def main():
    try:
        result = admit(os.environ, dt.datetime.now(dt.timezone.utc))
    except ValueError as exc:
        print('Solo rehearsal denied: ' + str(exc), file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    sys.exit(main())
