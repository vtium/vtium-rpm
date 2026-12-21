# Test VTium console RPMs

**Keep the console RPMs in disposable guests.** Fedora has a trial SELinux policy for direct console login. Tumbleweed still blocks the login shell under enforcement. Keep a separate recovery connection available.

This local trial uses Fedora 44 and openSUSE Tumbleweed on x86_64. It builds the console and its matching terminfo package twice from vtium 0.1.0-alpha.17. Revision 1 supplies the starting point for an upgrade to revision 2. Both contain the same upstream release. Keep these test packages and their disposable keys away from production systems.

The [manual CI workflow](.github/workflows/console.yml) runs the build and client trials. It has read access only. No workflow publishes these packages. The VM trials run locally.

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

Use Bash from the repository root. Keep about 10 GiB free. The checkout in `upstream` must contain the signed release tag. Only the download and verification steps need network access.

```sh
set -euo pipefail
work=$(mktemp -d)
upstream=$work/vtium
git clone --depth 1 --branch v0.1.0-alpha.17 https://github.com/vtium/vtium.git "$upstream"
mkdir "$work/inputs"
gh release download v0.1.0-alpha.17 --repo vtium/vtium -p SHA256SUMS -D "$work/inputs"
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

A separate container signs the RPMs and indexes with a disposable key. Fresh clients check rejection of altered metadata and unsigned packages. A third client installs with DNF or Zypper, edits a configuration file, upgrades, and removes the packages. Inspect the signed files under `$work/$os/trial/repository`. Embedded signatures change the file digests.

## Boot the package pairs

Use Linux with KVM, QEMU, xorriso, Python 3.11 or newer, and the full vtium checkout with the pinned guest tools. Set `images` to the folder where you keep the two images. Download the [Fedora 44 Cloud image](https://dl.fedoraproject.org/pub/fedora/linux/releases/44/Cloud/x86_64/images/) and the [Tumbleweed cloud image](https://download.opensuse.org/tumbleweed/appliances/) named in [the image list](ci/native/images.sha256). Verify their signed checksums against the distribution keys. Tumbleweed rotates snapshots. A missing snapshot requires review of the new image and its checksum.

```sh
git -C "$upstream" fetch origin feat/a18-native-vm
ci/test-native fedora "$upstream" "$images/Fedora-Cloud-Base-Generic-44-1.7.x86_64.qcow2" \
    "$work/fedora/trial/repository" "$work/boot-fedora"
ci/test-native tumbleweed "$upstream" "$images/openSUSE-Tumbleweed-Minimal-VM.x86_64-1.0.0-Cloud-Snapshot20261219.qcow2" \
    "$work/tumbleweed/trial/repository" "$work/boot-tumbleweed"
```

Use a fresh output directory per run. The seed boot installs runtime dependencies from the distribution. Keep the test disks private. They contain a local test account. The seven offline boots use the shared [tier 3 guest probes](https://github.com/vtium/vtium/tree/bc927bf05642c52a645110d52f870b7dfbdfba11/tools/tier3/native) and the RPM adapter. Inspect each boot's serial logs and screenshots. The standalone RPM trial leaves release approval, graphical login, and security policy review open.

## Fedora login under SELinux

The Fedora builder compiles [the policy](selinux/vtium.te) with the distribution’s headers. The console RPM includes the module. The separate terminfo package leaves the policy alone. [Proposed ADR-1527](https://github.com/vtium/vtium/blob/235a2fd06/docs/architecture/project/ADR-1527-the-fedora-packager-confines-console-login-with-selinux.md) records the boundary.

The systemd console units start `/usr/libexec/vtium/vtium` in `vtium_t`. The administrator command and the emergency getty unit use `/usr/bin/vtium`. Both files contain the same bytes. A hard link would give them the same label and prevent the recovery command from querying systemd. Fedora’s duplicate finder runs only on the data directory in this recipe.

The RPM installs the targeted policy at priority 200. On an active SELinux system it checks the labels on the service, workers, and units before enabling the console. The service hands authentication to Fedora’s `local_login_t`. The user’s SELinux mapping determines the shell context.

One rule affects the whole `init_t` domain. It allows reading and writing PTY masters that systemd receives in its descriptor store. The rule grants no permission to open the device. The module adds no permissive domain or audit suppression.

### What the guest checks

The test requires enforcement on each boot. It checks the service label, the login process, its parent broker, and the tester’s shell. The pinned images map the tester to `unconfined_t`. The drawing and session workers must have empty permitted, effective, and bounding capability sets with NoNewPrivs enabled. The guest checks for a stored descriptor and exercises the getty fallback on a free VT while the policy is installed.

The removal test first attempts to erase the console with its service running. The RPM must refuse. The guest then stops the test units, removes both RPMs, reboots, and checks getty and the absence of the module. For a manual trial, save work and log out first. Use a separate recovery connection to stop the VTium units before removing the RPM. Stopping a unit ends activity on its VT.

### Fedora 45 compatibility check

Use the [Fedora 45 cloud image](https://dl.fedoraproject.org/pub/fedora/linux/releases/45/Cloud/x86_64/images/) after checking Fedora’s signed manifest. This test uses the Fedora 44 RPMs on Fedora 45. It does not produce a Fedora 45 build.

The stock image selects kmscon. VTium refuses to take its VTs. In the disposable overlays only, `fedora45-getty` selects the getty template before the first installation. The RPM never disables kmscon.

```sh
ci/test-native fedora45-getty "$upstream" "$images/Fedora-Cloud-Base-Generic-45-1.4.x86_64.qcow2" \
    "$work/fedora/trial/repository" "$work/boot-fedora45"
```

### Limits of the trial

**Direct VT switching remains under review.** Both Fedora guests reached login, but repeated runs sometimes left VT 3 without DRM master. The getty fallback can then appear in its place. The clean guest switches back to VT 1 and returns to VT 3. It checks the active broker against the virtio card’s DRM client table at both steps.

These tests cover direct mode in a virtual machine. The guest used CPU drawing. In particular, SELinux denied executable memory for the software GPU driver. The policy also leaves access to kernel messages and some shader cache operations restricted. Keep the audit logs for review. The trial leaves hardware acceleration, seat mode, and other user mappings open.

The Fedora recipe leaves Tumbleweed’s policy unchanged. Its enforcing guest denies the transition to the shell after authentication. Keep the Tumbleweed console RPM out of installation instructions until the corresponding guest passes.

For an independent recovery test, pass `--recovery` before the distribution name and choose a new output directory. This test installs the packages, reboots, removes them, and checks that a user can start a shell through getty on tty1 after another reboot. The three recovery boots do not count as a full trial.

Fedora's RPM provider query during removal reports contention on the transaction lock. The query returns the installed provider and the removal restores getty in the tested guest. Investigate the warning before publication. The first two revisions share an upstream version, so this trial also leaves upgrades across upstream releases open.
