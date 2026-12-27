# Vibress installer

Official installation entrypoint and distribution documentation · نقطة الدخول الرسمية للتثبيت

**Status:** Foundation draft; no independently released artifact.

Own the download and onboarding experience; the Core release pipeline owns signed artifacts and installer implementation.

Read the [distribution contract](docs/DISTRIBUTION.md) and [installation readiness](docs/READINESS.md).

## Ecosystem

- [Core](https://github.com/vibress/vibress) — authoritative implementation and release assets.
- [Core releases](https://github.com/vibress/vibress/releases) — select an explicitly supported version.
- [Core self-hosting](https://github.com/vibress/docs/blob/main/guides/deployment/SELF_HOSTING.md)
- [Security reporting](SECURITY.md) · [Contributing](CONTRIBUTING.md)

No download URL, package name, install command or compatibility claim is advertised as available until the corresponding artifact has been authorized and verified. This repository foundation does not authorize publication.

## بالعربية

نقطة الدخول الرسمية للتثبيت. هذا المستودع في مرحلة التأسيس؛ لا يمثل إصدارًا متاحًا للتثبيت. المصدر الأساسي للتنفيذ والإصدارات هو مستودع Core.

## License

Proposed MIT license: see [LICENSE.proposed](LICENSE.proposed). Adoption and publication require the repository owner's decision.

## Read-only installation preflight (preview)

From this repository checkout, run:

```sh
bash bin/vibress-preflight --dir /opt/vibress
bash bin/vibress-preflight --lang ar --dir /opt/vibress
```

The checker does not install packages, download code, create an installation
folder, or start containers. It checks Linux and macOS (AMD64/ARM64) host
architecture, local tools (with actionable Homebrew/package-manager hints),
Docker Engine reachability and Compose (Docker Desktop on macOS), the target
filesystem and reported host RAM. Docker queries use the configured Docker
context. A passing result is not release approval, production sizing guidance,
or a guarantee that an install will succeed. No Node.js is needed by this checker.

See [English preflight guide](docs/PREFLIGHT.md) or [الدليل العربي](docs/PREFLIGHT.ar.md).
The optional local installer digest check requires an independently authenticated
release digest; it does not verify signatures or execute the file. The signed
Core distribution remains the only authority for the actual installation.

Validation: `bash -n bin/vibress-preflight` and
`python3 -B -m unittest discover -s tests -v` (Python is test-only).

## Verified release staging (preview)

`bin/vibress-fetch-release` stages an explicitly approved stable release from
Core GitHub Releases into a new private directory. It requires an independently
authenticated descriptor SHA-256 and exact source revision, verifies the Cosign
signer, checks the signed metadata and archive digest, and never extracts or
executes downloaded files. It requires curl, Cosign, jq, and standard coreutils (GNU or macOS BSD).

See [English staging guide](docs/FETCH_RELEASE.md) or [الدليل العربي](docs/FETCH_RELEASE.ar.md).
No compatible signed release is confirmed available yet. This is not a
one-command production installer. The trusted release record, revocation check,
actual publisher identity and release-asset handoff must be approved separately.

## Combined installation preparation (preview)

`bin/vibress-prepare-install` runs preflight first, then stages the explicitly
approved signed release. It invokes the existing helpers without adding a
signature bypass and preserves their exit codes. It does not extract, execute,
install, or deploy anything. See the [English guide](docs/PREPARE_INSTALL.md)
or [الدليل العربي](docs/PREPARE_INSTALL.ar.md) for the required release pins
and preparation instructions. Actual installation remains release-gated.

## Verified bootstrap handoff (preview)

The optional Python 3.11+ helper prepares a private copy of the Core installer
from a verified staged release without executing it. See [English guide](docs/BOOTSTRAP.md)
and [الدليل العربي](docs/BOOTSTRAP.ar.md). Actual installation remains release-gated.

For an opt-in combined preflight, download and bootstrap preparation, append
`--bootstrap` to the documented preparation command (Python 3.11+ required).
The default preparation behavior is unchanged; neither mode installs Core.
