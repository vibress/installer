# One-off native candidate rehearsal — solo maintainer policy

This workflow is a **non-production subset** of A01/A02/A07. It does not install, activate, start containers, promote OCI, or satisfy the production bootstrap/keyless trust contract. It is pinned to candidate artifact 15765517793, Core run 47185684495, Core `f674de8cfefa869864f289bd7b9ccc0705ec0bcb`, and the accepted Installer/CLI baselines. Artifact expiry is `2027-01-02T19:38:06Z`; check availability and revocation before execution. Do not replace pins automatically.

## Solo Maintainer Governance Policy (isolated rehearsal only)

The project owner authorized this policy change for a single-maintainer workflow on 2026-12-04. It permits owner authorization in place of a second human deployment reviewer for this **specific pinned non-production rehearsal only**. It does not authorize any individual run. AI engineering/security review is useful but is not independent human approval. Keep any existing required reviewer protection; do not bypass it. No production trust, release authorization, risk acceptance, publishing, or other repository policy is changed. The owner must review the exact change and authorize its merge before using it.

## Required owner-controlled setup

1. Keep the `isolated-acceptance` environment restricted to `main`, with admin bypass disabled. Verify settings through the GitHub UI or authenticated API before every dispatch. A YAML reference alone is not evidence of environment protection. Never remove an existing required reviewer rule to use this policy. The solo gate requires a fresh manual dispatch on `main` by the designated owner account `AbdullahZaher` (immutable account ID `29790195`); reruns are denied. A change of owner identity requires reviewed code changes.
2. Independently authenticate the original artifact SHA-256 `d0ad027cf169dce224fa1dc0975b4844998c648310c532f61bb799d6ff0f4b55` and test public-key DER SHA-256 `bcadb3907205d8d3f7c781aee27e25ec03984baf78c432de86846b06a2dee4c1` against the trusted source run and owner-controlled records. Check expiry, revocation, and the reviewed Installer `main` SHA. Values here are observations, not authorization. Do not reuse the earlier conditional decision that required a second reviewer.
3. Record a fresh, non-secret owner decision reference in the audit trail and create an **environment variable** (not a secret) named `VIBRESS_SOLO_REHEARSAL_AUTHORIZATION` in `isolated-acceptance`. Do not define it at repository or organization scope. The JSON record must contain exactly the fields below. Replace placeholders with the actual decision, exact merged Installer revision, and UTC times. Use a window no longer than 24 hours, ending no later than artifact expiry. Do not create the record unless the owner has completed the checks and explicitly authorized this run.

```json
{
  "schemaVersion": 1,
  "mode": "solo-maintainer",
  "artifactId": 15765517793,
  "artifactSha256": "d0ad027cf169dce224fa1dc0975b4844998c648310c532f61bb799d6ff0f4b55",
  "testKeyFingerprint": "bcadb3907205d8d3f7c781aee27e25ec03984baf78c432de86846b06a2dee4c1",
  "coreRevision": "f674de8cfefa869864f289bd7b9ccc0705ec0bcb",
  "revoked": false,
  "decisionReference": "REPLACE-WITH-ACTUAL-OWNER-DECISION",
  "installerRevision": "REPLACE-WITH-EXACT-MERGED-SHA",
  "issuedAt": "YYYY-MM-DDTHH:MM:SSZ",
  "expiresAt": "YYYY-MM-DDTHH:MM:SSZ"
}
```

4. Keep `VIBRESS_CANDIDATE_READ_TOKEN` as a short-lived environment secret authorized to read only Actions artifacts in Core. Verify scope and expiry with the issuer; secret-name presence is insufficient. No production credential, package write permission or OIDC signing authority. Keep token out of logs and evidence. Revoke it after the run. No secrets are needed in candidate-execution subprocesses.
5. Confirm native GitHub-hosted `ubuntu-24.04` and `ubuntu-24.04-arm` runners, adequate resources and local Docker/Compose. Do not substitute emulation or remote/shared Docker. Review action pins and tool availability. If any requirement is missing, do not dispatch.

## Dispatch, evidence and revocation

Manually dispatch `native-candidate-rehearsal.yml` on Installer `main` using the exact authenticated fingerprint and the decision reference in the environment record. Admission validates GitHub-provided identity, event, ref, attempt, exact record schema/pins, revision, reference and UTC window before artifact download or candidate execution. Both architecture jobs retain `admission.json` with the accepted non-secret record and explicit `independentHumanReview: false` and `productionAuthorized: false`. The gate checks a runner-time snapshot; it does not verify the environment settings, credential scope, or revocation source itself, and it is not a single-use server-side ledger. The owner must dispatch only once per decision, cancel pending/running jobs on revocation, remove the variable after use, revoke the credential, and issue a fresh decision before retrying. A repo admin with workflow-edit rights remains trusted; these controls do not protect against a compromised owner account. Preserve review history and review both jobs and allowlisted evidence for sensitive data before redistribution.

A successful result means only `REHEARSAL_SUBSET_PASSED`. All authoritative native acceptance cases remain `NOT_RUN` until their complete conditions are met. A02 production keyless trust and A03 production bootstrap are not satisfied by this key-based rehearsal. Live registry promotion, fresh installation and operational tests are separate reviewed work. Preserve `PRODUCTION_NO_GO`, `RISK_ACCEPTANCE_NONE`, `RELEASE_AUTHORIZATION_PENDING`, and disabled production publication.
