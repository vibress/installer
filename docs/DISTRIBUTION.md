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

## Stripe-free installation & single release-signing authority

- **Core `0.2.0` early-development version target & SemVer reset:** Core's active early-development release target is `0.2.0` (`v0.2.0`, currently unpublished while publication remains frozen). Core intentionally reset from legacy pre-GA `1.2.0-rc.*` candidate versioning to the `0.x` early-development SemVer line; historical published tags (`v1.1.0`, `v1.2.0-rc.1`) remain immutable historical artifacts and must never be re-labeled as `0.2.0`. Because SemVer sorters consider `1.x` higher than `0.2.0`, installers and operators must never auto-select stale `1.x` tags—always pin explicit release versions, source revisions, and SHA-256 digests.
- **Single release-signing authority:** Core (`vibress/vibress`, via `scripts/install.sh` and `.github/workflows/ghcr-publish.yml`) is the sole authority for building, packaging, and signing release bundles (`vibress-release-descriptor.json`, `.sig`, `.pem`, `vibress-dist-v<VERSION>.tar.gz`, and `SHA256SUMS`). `vibress/installer` keeps `scripts/install.sh` authoritative in Core, pins verification to Core's keyless Cosign publisher identity, and never forks signing logic or adds a signature-bypass mode.
- **Stripe-free installation (zero synthetic credentials):** Standard CMS and free-membership installations require **zero Stripe credentials**. Core's `scripts/install.sh` generates `.env` without any `STRIPE_*` variables, and `infrastructure/env.prod.example` leaves `STRIPE_SECRET_KEY` and `STRIPE_WEBHOOK_SECRET` empty by default. Neither `vibress/installer` nor Core injects synthetic or placeholder billing keys; if an operator later opts into paid Stripe subscriptions, partial or test-mode credentials fail closed at startup.

## Download-only delivery seam (preview)

The candidate Core publisher places `scripts/install.sh` within the signed
archive rather than providing a confirmed standalone installer asset. The
[release staging helper](FETCH_RELEASE.md) stages the descriptor, signature,
certificate and archive using an independent approved descriptor pin and the
candidate's exact keyless publisher identity. Its checksum list is generated
locally from verified bytes. It does not execute or extract the archive, adopt
a trust policy, or replace Core's release verifier. A live approved asset
handoff and actual keyless signature verification remain required before launch.
