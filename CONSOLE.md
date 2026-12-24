# Test VTium console RPMs

**Keep the console RPMs in disposable guests.** Fedora and Tumbleweed build the trial SELinux policy against their own headers. Keep a separate recovery connection available.

This local trial uses Fedora 44 and openSUSE Tumbleweed on x86_64. It builds the console and terminfo packages once from each of two signed releases. The clients upgrade from Alpha 17 revision 1 to Alpha 18 revision 1. Keep these test packages and their disposable keys away from production systems.

The [CI workflow](.github/workflows/console.yml) runs on pushes to `review/rpm-*` branches and on manual dispatch. Each distribution uploads its unsigned Alpha 18 console and terminfo RPMs after its client checks pass. Open the run summary and download the corresponding `unsigned-review` artifact within 14 days. Extract the archive into an empty directory and run `sha256sum -c SHA256SUMS` there.

The archive excludes the Alpha 17 packages, test signatures and repository keys. These are review builds for disposable guests. The VM and SELinux checks run separately. This workflow creates no release or package repository.

The [public RPM key](ci/release.asc) has fingerprint `B379F20FDAE63904BBCA98459488D5B384A02A08`. Compare the entire fingerprint with the **Fedora and openSUSE** entry in the [official package signing fingerprints](https://packages.vtium.org/#signing-keys) before importing a production key. The trials below use disposable keys. Keep the release key out of the trial keyrings.

## Prepare the builder and runtime images

Use the tools and trusted checkout from the [terminfo trial](README.md). Build the two base builders there first. The next commands prepare the additional builders and two clients. The runtime images contain vtium's dependencies and no compiler. The images use each distribution's current repositories, so record the image IDs when comparing runs.

```sh
export FEDORA_BUILDER=vtium-console-fedora:local SUSE_BUILDER=vtium-console-tumbleweed:local
export FEDORA_CLIENT=vtium-client-fedora:local SUSE_CLIENT=vtium-client-tumbleweed:local
docker build -t "$FEDORA_BUILDER" - <ci/Fedora.console
docker build -t "$SUSE_BUILDER" - <ci/Tumbleweed.console
docker build -t "$FEDORA_CLIENT" - <ci/Fedora.runtime
docker build -t "$SUSE_CLIENT" - <ci/Tumbleweed.runtime
```

## Build and install

Use Bash from the repository root. Keep about 20 GiB free. The checkout in `upstream` must contain both signed release tags. Only the download and verification steps need network access.

```sh
set -euo pipefail
work=$(mktemp -d)
upstream=$work/vtium
git clone --depth 1 --branch v0.1.0-alpha.18 https://github.com/vtium/vtium.git "$upstream"
mkdir "$work/inputs"
git -C "$upstream" fetch --depth 1 origin tag v0.1.0-alpha.17
gh release download v0.1.0-alpha.17 --repo vtium/vtium -p SHA256SUMS -O "$work/inputs/SHA256SUMS.17"
gh release download v0.1.0-alpha.18 --repo vtium/vtium -p SHA256SUMS -D "$work/inputs"
while IFS=$'\t' read -r name hash url; do
    curl -fLsS --retry 3 "$url" -o "$work/inputs/$name"
    (cd "$work/inputs" && printf '%s  %s\n' "$hash" "$name" | sha256sum --strict -c -)
done <ci/inputs.tsv
for os in fedora tumbleweed; do
    ci/rehearse-console "$os" "$upstream" "$work/inputs" "$work/$os"
done
```

The [input list](ci/inputs.tsv) pins the source, vendored crates, dependency manifest, and font sources. The release files must match the upstream checksums and attestations. The build runs as your user. The upstream font checks verify the generated Cullet Mono faces against their pins. The Tumbleweed recipe adapts FontForge's version label while preserving the actual version.

The build uses ThinLTO for the console. Fedora's Rust 1.94.1 and 1.100.1 abort during full LTO in the renderer's `doubled_glyph` function. The Cargo profile keeps the upstream feature set and size optimization.

A separate container signs the RPMs and indexes with a disposable key. Two clients try to install Alpha 18 and must reject altered metadata and unsigned packages respectively. A third client installs Alpha 18 directly. A fourth installs Alpha 17 and upgrades to Alpha 18. Each successful installation tests the installed removal scripts before editing a configuration file. Both clients check that removal preserves the edit and unloads the policy. Inspect the signed files under `$work/$os/trial/repository`. Embedded signatures change the file digests.

## Boot the package pairs

Use Linux with KVM, QEMU, xorriso, Python 3.11 or newer, and the full vtium checkout with the pinned guest tools. Set `images` to the folder where you keep the two images. Download the [Fedora 44 Cloud image](https://dl.fedoraproject.org/pub/fedora/linux/releases/44/Cloud/x86_64/images/) and the [Tumbleweed cloud image](https://download.opensuse.org/tumbleweed/appliances/) named in [the image list](ci/native/images.sha256). Verify their signed checksums against the distribution keys. Tumbleweed rotates snapshots. A missing snapshot requires review of the new image and its checksum.

```sh
git -C "$upstream" fetch origin feat/a18-native-vm
# The upgrade starts from the published packages.
for tag in fedora-44-x86_64-v0.1.0-alpha.18-1 tumbleweed-x86_64-v0.1.0-alpha.18-1; do
    gh release download "$tag" --repo vtium/vtium-rpm -p '*.rpm' -D "$work/published"
done
ci/test-native fedora "$upstream" "$images/Fedora-Cloud-Base-Generic-44-1.7.x86_64.qcow2" \
    "$work/fedora/trial/repository" "$work/published" "$work/boot-fedora"
ci/test-native tumbleweed "$upstream" "$images/openSUSE-Tumbleweed-Minimal-VM.x86_64-1.0.0-Cloud-Snapshot20261219.qcow2" \
    "$work/tumbleweed/trial/repository" "$work/published" "$work/boot-tumbleweed"
```

Use a fresh output directory per run. The seed boot installs runtime dependencies from the distribution. Keep the test disks private. They contain a local test account. The seven offline boots use the shared [tier 3 guest probes](https://github.com/vtium/vtium/tree/bc927bf05642c52a645110d52f870b7dfbdfba11/tools/tier3/native) and the RPM adapter. Inspect each boot's serial logs and screenshots. The standalone RPM trial leaves release approval, graphical login, and security policy review open.

## Fedora login under SELinux

Read the [Fedora policy and recovery notes](selinux/README.md) before the trial. They cover the comparison with Fedora’s kmscon policy, the scope of the broker’s capabilities and how to check a removal that stopped partway through.

### Fedora 45 compatibility check

Use the [Fedora 45 cloud image](https://dl.fedoraproject.org/pub/fedora/linux/releases/45/Cloud/x86_64/images/) after checking Fedora’s signed manifest. This test uses the Fedora 44 RPMs on Fedora 45. It does not produce a Fedora 45 build.

The stock image selects kmscon. VTium refuses to take its VTs. In the disposable overlays only, `fedora45-getty` selects the getty template before the first installation. The RPM never disables kmscon.

```sh
ci/test-native fedora45-getty "$upstream" "$images/Fedora-Cloud-Base-Generic-45-1.4.x86_64.qcow2" \
    "$work/fedora/trial/repository" "$work/published" "$work/boot-fedora45"
```

### Fedora removal and the RPM transaction lock

The removal script runs while `vtium` still provides `vtium-console`. It checks which packages provide the console before changing any getty links. A failed query or a list missing `vtium` stops removal. If both `vtium` and a replacement appear, the script leaves the links in place. The [offline test](ci/test-policy-removal) simulates each outcome with the installed scriptlet.

The Fedora 44 guest with RPM 6.0.1 and the Fedora 44 container with RPM 6.0.2 both printed `can't create transaction lock` during that lookup. The Fedora 45 guest with RPM 6.1.0 completed the same lookup without the diagnostic. We reproduced the [upstream regression](https://github.com/rpm-software-management/rpm/issues/4110) with an unrelated installed package while another process held the transaction lock. The key store used the same lock. [RPM 6.1](https://rpm.org/releases/6.1.0) separated the locks.

Keep the diagnostic visible. On Fedora 44 the query returned the installed provider and the guest recovered getty. Check the RPM version and provider outside the transaction, then verify the removal log and the next login. A successful package manager exit alone cannot establish that the console returned.

```sh
rpm --version
rpm -q --whatprovides vtium-console
```

## Tumbleweed login under SELinux

The [pinned snapshot](ci/native/images.sha256) from 19 December 2026 uses `selinux-policy-targeted-20261215-1.1` and RPM 4.20.1. Its installed kmscon module permits `sys_admin` and `sys_tty_config` in `kmscon_t`. The Tumbleweed builder compiles the [shared source](selinux/vtium.te) against its own headers. The RPM uses `selinux-tools` and `procps` where Fedora uses `libselinux-utils` and `procps-ng`. The terminfo package remains separate. [Proposed ADR-1528](https://github.com/vtium/vtium/blob/e798a6d42be16507cab1aca2a36908dc66dea569/docs/architecture/project/ADR-1528-the-tumbleweed-console-rpm-builds-and-tests-its-own-selinux-module.md) records the decision.

Before the module, login accepted the password but could not transition from `unconfined_service_t` to the tester’s `unconfined_t` when it executed Bash. Systemd in `init_t` also lacked read and write access to `ptmx_t`. The [policy guide](selinux/README.md) explains the service entry point, the login domain, the scope of the descriptor rule and the removal procedure.

A trial without `sys_admin` reached a shell once. On another boot the kernel activated tty3 while the DRM client table showed no master. The broker reported a busy device and the audit log recorded repeated capability denials. With the permission in place, the same upstream version passed seven boots on fresh overlays. The console and shell kept their process IDs during upgrade. Three extra boots checked ownership on all six VTs.

The permission applies throughout `vtium_t` wherever a process already holds that capability. Keep the worker capability checks in the guest test. The audit log still records denials for some file access checks, signalling and kernel messages. Review those operations separately. Keep enforcement on when repeating the trial after a snapshot change.

## Limits of the trial

The guests exercise direct mode with CPU drawing. The [policy notes](selinux/README.md#what-remains-unverified) describe the remaining denials.

For an independent recovery test, pass `--recovery` before the distribution name and choose a new output directory. This test installs the packages, reboots, removes them, and checks that a user can start a shell through getty on tty1 after another reboot. The three recovery boots do not count as a full trial.

The upgrade starts with unpublished Alpha 17 packages. Both releases use the same trial policy and packaging scripts.
