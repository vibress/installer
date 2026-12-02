# Installer distribution contract — proposed

Core [candidate installer](https://github.com/vibress/vibress/blob/32eafda0399baa9ba8ba63ce19ca1f2a0d0c7ebc/scripts/install.sh) and [release descriptor](https://github.com/vibress/vibress/blob/32eafda0399baa9ba8ba63ce19ca1f2a0d0c7ebc/scripts/release-descriptor.mjs) remain authoritative implementation candidates. This repository must not fork their security logic.

## Proposed artifact handoff

An authorized Core release must publish a versioned installer entrypoint and signed distribution metadata. Candidate asset names observed in Core:

- `vibress-release-descriptor.json`, `.sig`, `.pem`
- `vibress-dist-v<VERSION>.tar.gz`
- `SHA256SUMS`

Before exposing a bootstrap URL, define and verify trust for the bootstrap script itself (pinned digest or independently verifiable signature, with a trusted verification path). Do not execute code fetched from a mutable branch, unsigned redirect, or untrusted release metadata. Verify the accepted signer identity and distribution bundle/Compose/image digest binding through Core's supported mechanism. Do not add an alternate signature bypass.

## Responsibility split

Core builds and signs artifacts; this repository owns onboarding, version selection and a thin approved delivery seam. The eventual bootstrap must delegate to the released installer and preserve failure exit codes. Never publish a bootstrap until signed assets and both architecture installation evidence are available.

Source-based self-hosting remains supported through Core's documented path. No bootstrap executable is provided by this foundation.
