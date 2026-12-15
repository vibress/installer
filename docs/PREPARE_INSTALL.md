# Prepare a verified installation — preview

This single entrypoint combines the existing read-only server preflight and
signed release staging helper. It never extracts archives, runs the Core
installer, starts containers or changes an installation. A successful result
means preparation only, not installation or release approval.

Use a reviewed checkout on a trusted Linux host. The target path must be
writable or have a writable existing ancestor. Prepare a private, caller-owned
staging parent with trusted ancestors. See [preflight](PREFLIGHT.md) and
[release staging](FETCH_RELEASE.md) for the full tool requirements and limits.
The entrypoint enables `--prepare-release` so missing staging dependencies are reported before download.

Obtain the exact approved release version, source revision and descriptor
SHA-256 from an independently authenticated, current owner-approved record;
confirm that the approval is not revoked. Core's current early-development
target is `0.2.0` (an intentional SemVer reset from legacy pre-GA `1.2.0-rc.*`
candidates; historical published releases such as `v1.1.0` and `v1.2.0-rc.1`
remain immutable records and must never be disguised as `0.2.0`). Because
SemVer sorters treat `1.x` as higher than `0.2.0`, never auto-select stale
`1.x` tags—always pass an explicit pinned `--version`, `--revision`, and
`--descriptor-sha256`. The placeholders below are not defaults or a claim that
a compatible release is available.

```sh
mkdir -m 700 "$HOME/vibress-release-staging"
bash bin/vibress-prepare-install \
  --dir /opt/vibress \
  --version "$APPROVED_VERSION" \
  --revision "$APPROVED_REVISION" \
  --descriptor-sha256 "$APPROVED_DESCRIPTOR_SHA256" \
  --output-parent "$HOME/vibress-release-staging"
```

Choose a fresh parent path for the mkdir command; the helper itself accepts an
existing private parent. If preflight fails, no release download is attempted.
If verification fails, staging cleans its own incomplete directory. A successful
invocation prints the private staging directory on stdout; status and errors
are on stderr. The wrapper forwards helper exit codes and has no signature
bypass. Use `--lang ar` for Arabic summaries.

Continue only with the approved release's installation instructions. No signed
release has been confirmed available under this contract. Actual bootstrap
trust, current release authority, safe extraction and full-stack installation
remain separate gates. Node.js is not required for this preparation tool.
Prepared installations are **Stripe-free by default** (zero synthetic billing
credentials are generated or required) and remain governed solely by Core's
single release-signing authority.

[العربية](PREPARE_INSTALL.ar.md) · [Release readiness](READINESS.md)

## Optional single-command bootstrap preparation

Append `--bootstrap` to the same preparation command to also prepare a private
copy of the Core installer. This mode requires Python 3.11+ in addition to the
existing prerequisites, and verifies the bundle again using the fixed Cosign
identity. See [bootstrap contract and limitations](BOOTSTRAP.md).
Default behavior and stdout remain unchanged. With the flag, stdout returns
only the final private bootstrap directory; the intermediate verified staging
path is reported on stderr and retained for recovery if handoff fails. Both
directories are retained after success; plan for additional disk usage and
remove them only when no longer needed. No installer execution occurs.
