# Prepare the Core installer — preview only

The candidate Core [publisher](https://github.com/vibress/vibress/blob/32eafda0399baa9ba8ba63ce19ca1f2a0d0c7ebc/.github/workflows/ghcr-publish.yml#L180-L206) packages `scripts/install.sh` inside the signed distribution archive. This opt-in helper bridges the already verified staging directory to a private copy containing the bootstrap script and its exact release assets. The existing preparation command remains unchanged.

Use a trusted Linux host, Python 3.11+, Cosign, trusted tools/environment, and private caller-owned directories with trusted ancestors. Obtain the current independently authenticated stable version, Core revision, descriptor SHA-256 and approval/revocation status. Use the staging directory returned by [preparation](PREPARE_INSTALL.md), and a new or existing absolute private output parent:

```sh
python3 -B scripts/prepare_bootstrap.py \
  --stage "$STAGED_RELEASE" --output-parent "$PRIVATE_PARENT" \
  --version "$APPROVED_VERSION" --revision "$APPROVED_REVISION" \
  --descriptor-sha256 "$APPROVED_DESCRIPTOR_SHA256"
```

The helper reads bounded regular private assets without following final symlinks, verifies the independent descriptor pin and exact release identity, matches the bundle hash, and runs Cosign against private copies using the fixed main publisher identity and issuer. It checks the candidate's seven expected regular files, rejects unexpected members, and checks the Compose digest. It copies **only** the installer script from the archive, without extracting arbitrary paths, executing it, or changing the installation. Compressed archive limit: 100 MiB; expanded limit: 16 MiB; individual file limit: 2 MiB. Future inventory changes require a reviewed contract update. Output is a new private directory containing the four release assets, locally generated `SHA256SUMS`, and non-executable `bootstrap-install.sh`. The source stage remains unchanged. On normal failure, only the incomplete output directory is removed.

The returned directory is preparation, not authorization. The tool does not authenticate the owner's approval, verify revocation, certify all image digests, or prove that Core's subsequent archive extraction is safe. Protect the private directory and ancestors against concurrent changes; the operator's tools, environment and same-user writes are trusted. The real Cosign/release/installation acceptance tests remain outstanding. Do not execute the script until the exact release and its Core installation instructions have been authorized and verified; pass the exact `--version`, `--bundle-dir`, target `--dir`, approved HTTPS `--site-url` and signature verification to Core, never an alternate public key or signature bypass. Core owns extraction, configuration, migrations and startup. This preview is not a public install command.

[العربية](BOOTSTRAP.ar.md)
