#!/usr/bin/env bash
# Rehearsal only; no deployment, activation, registry writes, or production trust.
set -euo pipefail
umask 077
if [[ $# != 6 ]]; then
  echo 'Usage: bash run-native-dry-run.sh ARTIFACT INSTALLER_CHECKOUT CLI_CHECKOUT amd64|arm64 APPROVED_TEST_KEY_DER_SHA256 APPROVAL_REFERENCE' >&2
  exit 2
fi
[[ ! -L "$1" ]] || { echo 'Artifact symlink input rejected.' >&2; exit 2; }
artifact=$(realpath -e -- "$1")
installer=$(realpath -e -- "$2")
cli=$(realpath -e -- "$3")
arch=$4
key=$5
approval=$6
[[ -n "$approval" && "$key" == bcadb3907205d8d3f7c781aee27e25ec03984baf78c432de86846b06a2dee4c1 ]] || { echo 'Independent owner approval of this exact test key is required.' >&2; exit 2; }
[[ $(uname -s) == Linux ]] || { echo 'Native Linux host required.' >&2; exit 2; }
case "$(uname -m):$arch" in x86_64:amd64|aarch64:arm64) ;; *) echo 'Host architecture mismatch.' >&2; exit 2;; esac
[[ $EUID != 0 ]] || { echo 'Use a non-root operator on a disposable host.' >&2; exit 2; }
for cmd in python3 openssl cosign docker node git timeout; do command -v "$cmd" >/dev/null || { echo "Missing $cmd" >&2; exit 4; }; done
[[ $(node --version) =~ ^v24\.[0-9]+\.[0-9]+$ ]] || { echo 'Stable Node 24 required by this rehearsal.' >&2; exit 4; }
# Repository identities are pinned to the accepted supporting baselines.
for spec in "$installer|bf9825534203664af3738dd64732397d69a22e65" "$cli|3f39ded5933ed1013c2cf501cc5e8992d4ec98da"; do
  path=${spec%|*}; pin=${spec##*|}
  [[ $(git -C "$path" rev-parse --show-toplevel) == "$path" && $(git -C "$path" rev-parse HEAD) == "$pin" && -z $(git -C "$path" status --porcelain --untracked-files=normal) ]] || { echo 'Supporting checkout identity/cleanliness mismatch.' >&2; exit 2; }
done
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
root=$(mktemp -d "${TMPDIR:-/tmp}/vibress-rehearsal-XXXXXXXX")
root=$(realpath -e "$root")
# Evidence stays private and is not uploaded automatically. Retain it on failure too.
printf 'Evidence directory: %s\n' "$root"
mkdir "$root/home" "$root/tmp"
export PYTHONDONTWRITEBYTECODE=1
# Keep host Docker context local; no inherited registry credentials, interpreter hooks or secrets.
clean=(env -i "PATH=$PATH" "HOME=$root/home" "TMPDIR=$root/tmp" LANG=C.UTF-8 LC_ALL=C.UTF-8)
run() { "${clean[@]}" timeout --kill-after=5s 180s "$@"; }
cd "$root"
printf '%s\n' "$approval" > approval-reference.txt
run uname -a > host.txt
run node --version >> host.txt
server=$(run docker info --format '{{.ServerVersion}} {{.OSType}} {{.Architecture}}')
printf '%s\n' "$server" >> host.txt
case "$server:$arch" in *" linux x86_64:amd64"|*" linux amd64:amd64"|*" linux aarch64:arm64"|*" linux arm64:arm64") ;; *) echo 'Docker server architecture mismatch.' >&2; exit 4 ;; esac
run docker compose version >> host.txt
run cosign version >> host.txt
run python3 -B "$here/verify_candidate.py" "$artifact" --stage-parent "$root" > integrity.json
stage=$(run python3 -c 'import json;print(json.load(open("integrity.json"))["stage"])')
keyfile="$stage/candidate-rehearsal-cosign.pub"
for name in vibress-release-descriptor.json vibress-cli-v1.2.0.zip; do
  run cosign verify-blob --key "$keyfile" --signature "$stage/$name.sig" "$stage/$name" >> cosign.log 2>&1
done
# A01 positive path (not the full acceptance case).
run bash "$installer/bin/vibress-preflight" --lang en --dir "$root/absent-target" --prepare-release > preflight-en.log 2>&1
run bash "$installer/bin/vibress-preflight" --lang ar --dir "$root/absent-target" --prepare-release > preflight-ar.log 2>&1
[[ ! -e "$root/absent-target" ]]
# Explicit test-only signer; signed installer bytes verified above. Do not install.
run env "COSIGN_PUBLIC_KEY=$keyfile" bash "$stage/bootstrap-install.sh" --dir "$root/absent-target" --version 1.2.0 --site-url https://vibress.invalid --bundle-dir "$stage" --dry-run --verify-signatures --non-interactive > dry-run.log 2>&1
[[ ! -e "$root/absent-target" ]]
mkdir "$root/existing-target"
printf 'preserve this sentinel\n' > "$root/existing-target/.env"
cp "$root/existing-target/.env" "$root/sentinel"
run env "COSIGN_PUBLIC_KEY=$keyfile" bash "$stage/bootstrap-install.sh" --dir "$root/existing-target" --version 1.2.0 --site-url https://vibress.invalid --bundle-dir "$stage" --dry-run --verify-signatures --non-interactive > dry-run-existing.log 2>&1
cmp "$root/sentinel" "$root/existing-target/.env"
[[ $(find "$root/existing-target" -mindepth 1 -maxdepth 1 -printf '%f\n') == .env ]]
# A07 positive smoke subset: actual reviewed staging and bounded version-only probe.
for label in ordinary 'with spaces' 'hash#and%pct' 'مسار عربي'; do
  parent="$root/$label"; mkdir "$parent"
  staged=$(run python3 -B "$cli/scripts/cli_distribution.py" stage --archive "$stage/vibress-cli-v1.2.0.zip" --version 1.2.0 --revision f674de8cfefa869864f289bd7b9ccc0705ec0bcb --approved-sha256 e078dbe09b9dd4568fee588dcd977e1106c6a0edb7d36001e6108503b1dc194a --output-parent "$parent")
  run python3 -B "$cli/scripts/cli_smoke.py" --root "$parent" --staged-name "${staged##*/}" --archive "$stage/vibress-cli-v1.2.0.zip" --version 1.2.0 --revision f674de8cfefa869864f289bd7b9ccc0705ec0bcb --approved-sha256 e078dbe09b9dd4568fee588dcd977e1106c6a0edb7d36001e6108503b1dc194a > "$parent/smoke.json"
  [[ ! -e "$parent/active.json" ]]
done
printf '%s\n' '{"result":"REHEARSAL_SUBSET_PASSED","productionAcceptance":"NOT_RUN","deployed":false,"activated":false}' > result.json
printf 'Rehearsal subset passed; evidence: %s\n' "$root"
