# Stage a signed release — preview

This helper prepares a Core distribution for a **separate** installation step.
No signed release assets have been confirmed published for this contract. Do
not infer a release approval from a tag, PR, workflow run, or this repository.

## Requirements and trust

Use a reviewed copy of this helper on a trusted Linux host. It requires Bash,
curl, Cosign (`v2.x` tested with `v2.6.1`, or `v3.x` tested with `v3.1.5`;
unsupported versions are rejected), jq, and standard GNU coreutils. On Cosign
`v3.x`, legacy detached certificate/signature verification explicitly passes
`--new-bundle-format=false` while preserving Fulcio issuer, certificate
identity, and Rekor transparency verification. It does not require Node.js,
Docker, a source build, or elevated permissions for staging. Run
[preflight](PREFLIGHT.md) separately before installing. The destination must be
an existing private directory owned by the caller, with trusted ancestors.

Obtain the exact stable version, source revision (40 lowercase hex characters),
and SHA-256 of the signed descriptor (64 lowercase hex characters) from an
independently authenticated, current owner-approved release record. Confirm
that the release has not been revoked. Do not derive the pin from the same
untrusted download, select `latest`, or use a PR SHA as release approval.

```sh
mkdir -m 700 "$HOME/vibress-release-staging"
bash bin/vibress-fetch-release \
  --version "$APPROVED_VERSION" \
  --revision "$APPROVED_REVISION" \
  --descriptor-sha256 "$APPROVED_DESCRIPTOR_SHA256" \
  --output-parent "$HOME/vibress-release-staging"
```

The environment variables above are placeholders populated from the trusted
record, not defaults. The helper prints the new staging directory on stdout;
status messages go to stderr. Each successful invocation uses a separate
private directory. A failed invocation removes only its own staging directory.
Use a fresh name if the parent does not yet exist; never make an existing
installation directory public to satisfy a prerequisite.

## What is verified

- Fixed, version-specific GitHub Releases source, HTTPS-only transfers and
  redirects, bounded transfer time and artifact size checks.
- Exact approved descriptor SHA-256; Cosign verifies the descriptor using the
  candidate Core publisher's main-branch workflow identity and GitHub OIDC
  issuer. No custom key or signature bypass is exposed by this helper.
- Descriptor schema version, repository, tag, version, source revision and
  archive digest; then SHA-256 of the downloaded distribution archive.

The result contains the descriptor, its signature and certificate, the
archive, and a **locally generated** `SHA256SUMS` for the two verified files
(the descriptor and the archive). This checksum file is not a signed or
publisher-provided release asset. It provides the layout expected by Core's
candidate `--bundle-dir` interface. Do not replace a release's own authenticated
metadata with an untrusted checksum file.

This is a download-only helper: no archive extraction, script execution,
Docker calls, `.env` changes, or migrations. Core remains responsible for
checking the complete release, Compose and image digest bindings, installation,
upgrades, and data safety. Follow the accepted version-specific instructions for
obtaining the installer from the authenticated bundle and invoking Core with
that staging directory; reverify the bytes before execution. No automatic
execution or public bootstrap URL is provided by this change.

The helper does not query revocation or release authorization services itself.
A correct digest and signature do not by themselves prove a current approval.
The signer identity, file names, and descriptor schema are based on the current
Core candidate and must be revalidated when the release contract is accepted.

[العربية](FETCH_RELEASE.ar.md) · [Release readiness](READINESS.md)
