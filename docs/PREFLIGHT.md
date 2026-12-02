# Prepare your Linux server

This is a preview tool, not a published installer. Use it from a reviewed copy
of this repository before attempting a supported Core installation.

```sh
bash bin/vibress-preflight --dir /opt/vibress
```

The preflight checks the current host (Linux, AMD64 or ARM64), command
availability, Docker Engine 24 or newer in the selected Docker context,
Compose v2 or newer, the nearest existing installation directory ancestor,
free space on that filesystem (5 GiB), and reported host RAM (1536 MiB).
The last two are preliminary candidate checks, not production capacity targets.
For example, the published [v1.1.0 self-hosting guide](https://github.com/vibress/vibress/blob/v1.1.0/docs/deployment/SELF_HOSTING.md)
specifies higher minimum RAM and storage; use the requirements for your chosen
release. A remote Docker context, cgroup limit or separate Docker storage volume
may change the resources actually available. Verify those separately. Docker and
filesystem queries require GNU timeout and have a 10-second deadline (with a
2-second forced termination grace period). Use `--prepare-release` to check
all additional signed staging commands, including jq and GNU sha256sum.
Standalone preflight still accepts shasum as an alternative.

## Fix failures

- Missing command: install the necessary trusted OS package or tool according to
  its official instructions; no dependency is installed automatically.
- Docker not reachable: check the daemon, your Docker context and user access.
  Do not make the Docker socket world-writable.
- Directory not writable: choose a suitable absolute path or ask the system
  administrator to provision it. Do not recursively change existing permissions.
- Disk/RAM below threshold: allocate appropriate resources, including separate
  space for media, database, backups and Docker images.

## Optional local artifact check

If an authorized release provides an installer file and its independently
authenticated SHA-256 digest, verify a local copy:

```sh
bash bin/vibress-preflight --installer ./install.sh --sha256 "$APPROVED_INSTALLER_SHA256"
```

`APPROVED_INSTALLER_SHA256` must be the 64 lowercase hexadecimal digest from a
trusted release record, not a digest calculated from the suspect file or taken
from an untrusted download. The checker does not authenticate the digest,
validate release authority, verify a signed release descriptor, or execute the
file. Reverify the actual bytes before any execution. Continue with the official
version-specific Core installation instructions only after the release and
bootstrap trust have been approved. No production bootstrap URL is offered here.

Exit codes: 0 preliminary checks passed; 2 invalid input; 4 checks failed.

[العربية](PREFLIGHT.ar.md) · [Release readiness](READINESS.md)
