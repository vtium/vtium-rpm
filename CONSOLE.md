# Test VTium console RPMs

**Keep the console RPMs in disposable guests.** Fedora and Tumbleweed build the trial SELinux policy against their own headers. Keep a separate recovery connection available.

This local trial uses Fedora 44 and openSUSE Tumbleweed on x86_64. It builds the packages of vtium, vtium-config and vtium-tools from the files that [ci/suite.tsv](ci/suite.tsv) names. Each program is built twice: at revision 0, which exists to be upgraded, and at the revision of its row. Keep these test packages and their disposable keys away from production systems.

The [CI workflow](.github/workflows/console.yml) runs `ci/test` on every pull request and on main. It also builds the images of both distributions there, checks the specs and the SELinux policy in them, and downloads and checks every input that is published. The trial itself runs on pushes to `review/rpm-*` branches and on manual dispatch, once all three rows of ci/suite.tsv name releases. Each distribution uploads its unsigned packages after its client checks pass, in one folder for each program. Open the run summary and download the corresponding `unsigned-review` artifact within 14 days. Extract the archive into an empty directory and run `sha256sum -c SHA256SUMS` in each folder.

The artifacts leave out revision 0, test signatures and repository keys. These are review builds for disposable guests. The VM and SELinux checks run separately. This workflow creates no release or package repository.

The [public RPM key](ci/release.asc) has fingerprint `B379F20FDAE63904BBCA98459488D5B384A02A08`. Compare the entire fingerprint with the **Fedora and openSUSE** entry in the [official package signing fingerprints](https://packages.vtium.org/#signing-keys) before importing a production key. The trials below use disposable keys. Keep the release key out of the trial keyrings.

## Prepare the builder and runtime images

Use Docker on Linux and a trusted checkout of this repository. The first step downloads two base images by digest. The next ones add the build tools, and prepare two clients that hold the dependencies of the packages and no compiler. The images use each distribution's current repositories, so record the image IDs when comparing runs.

```sh
export FEDORA_BUILDER=vtium-console-fedora:local SUSE_BUILDER=vtium-console-tumbleweed:local
export FEDORA_CLIENT=vtium-client-fedora:local SUSE_CLIENT=vtium-client-tumbleweed:local
docker build -t vtium-rpm-fedora:local - <ci/Fedora
docker build -t vtium-rpm-tumbleweed:local - <ci/Tumbleweed
docker build -t "$FEDORA_BUILDER" - <ci/Fedora.console
docker build -t "$SUSE_BUILDER" - <ci/Tumbleweed.console
docker build -t "$FEDORA_CLIENT" - <ci/Fedora.runtime
docker build -t "$SUSE_CLIENT" - <ci/Tumbleweed.runtime
```

## Build and install

Use Bash from the repository root. Keep about 20 GiB free. Only the first command needs network access. It downloads the releases that ci/suite.tsv names and checks them. When something fails, it goes on with the rest and names the failures at the end. Run the command again to fetch what is missing. While a row names a trial, [make its files](README.md#before-a-release-exists) in the same `inputs` folder first.

```sh
work=$(mktemp -d)
ci/fetch-inputs "$work/inputs"
for os in fedora tumbleweed; do
    ci/rehearse "$os" "$work/inputs" "$work/$os"
done
```

[ci/build-suite](ci/build-suite) checks every file against the pins again. The build runs as your user, with no network. The upstream font checks verify the generated Cullet Mono faces against their pins. The Tumbleweed recipe adapts FontForge's version label while preserving the actual version.

The build uses ThinLTO for the console. Fedora's Rust 1.94.1 and 1.100.1 abort during full LTO in the renderer's `doubled_glyph` function. The Cargo profile keeps the upstream feature set and size optimization.

A separate container signs the RPMs and indexes with a disposable key. Then each scenario of [ci/check-packages](ci/check-packages) runs in a fresh client, with `dnf` or `zypper` resolving the dependencies.

| Scenario | What it checks |
| --- | --- |
| `fields` | Every relation of each package, compared with a written list |
| `altered`, `unsigned`, `signatures` | The client rejects changed metadata, unsigned packages and damaged ones |
| `alone` | `vtium` without the recommended packages, a `vtium.conf` written by hand, the removal scripts, and what a removal leaves |
| `removal_refused` | The removal that a person types is refused while a console runs, and `vtium` and `vtium-terminfo` stay. The removal works afterwards. |
| `removal_orders` | `vtium` and `vtium-terminfo` go in either order, and `vtium-terminfo` goes alone |
| `removal_offline` | Without a running systemd, the removal is refused while links to vtium's units exist. The commands of its message make it work. |
| `everything` | The default installation. Every program runs, vtium-config reads a font through the font helper, and the License tags cover the crates. |
| `vt_offered` | Another repository offers a package that holds `/usr/bin/vt`, and it stays out |
| `vt_taken` | Another package holds `/usr/bin/vt` before, or arrives in the same step |
| `upgrade` | Revision 0 to the present one, with an edited `vtium.conf` and `batch.conf` |
| `upgrade_alone` | The same for the console alone, with a `batch.conf` that vtium refuses to use |
| `beside_alpha18` | `vtium-config` and `vtium-tools` are refused beside Alpha 18 |
| `reinstall_over_alpha18` | Alpha 18 removed and `vtium` installed again, with the files in `/etc/vtium` |

All of them run, whatever the earlier ones did. Their logs are in `$work/$os/trial/logs`. To run some again, use `ci/test-packages` with their names. Inspect the signed files under `$work/$os/trial/repository`. Embedded signatures change the file digests.

## Boot the packages

Use Linux with KVM, QEMU, xorriso, Python 3.11 or newer, and the full vtium checkout with the pinned guest tools. Set `images` to the folder where you keep the two images. Download the [Fedora 44 Cloud image](https://dl.fedoraproject.org/pub/fedora/linux/releases/44/Cloud/x86_64/images/) and the [Tumbleweed cloud image](https://download.opensuse.org/tumbleweed/appliances/) named in [the image list](ci/native/images.sha256). Verify their signed checksums against the distribution keys. Tumbleweed rotates snapshots. A missing snapshot requires review of the new image and its checksum.

```sh
upstream=$work/vtium
git clone https://github.com/vtium/vtium.git "$upstream"
git -C "$upstream" fetch origin feat/a18-native-vm
ci/test-native fedora "$upstream" "$images/Fedora-Cloud-Base-Generic-44-1.7.x86_64.qcow2" \
    "$work/fedora/trial/repository" "$work/boot-fedora"
ci/test-native tumbleweed "$upstream" "$images/openSUSE-Tumbleweed-Minimal-VM.x86_64-1.0.0-Cloud-Snapshot20261219.qcow2" \
    "$work/tumbleweed/trial/repository" "$work/boot-tumbleweed"
```

Use a fresh output directory per run. The seed boot installs runtime dependencies from the distribution. Keep the test disks private. They contain a local test account. The upgrade guest goes from revision 0 to the present one. The seven offline boots use the shared [tier 3 guest probes](https://github.com/vtium/vtium/tree/bc927bf05642c52a645110d52f870b7dfbdfba11/tools/tier3/native) and the RPM adapter. In each guest the tester runs `vtium-config preview` on the console, and `preview.ppm` shows the result. [ci/native/check-denials](ci/native/check-denials) fails when SELinux denied anything that [the list of known denials](ci/native/denials) lacks. It also fails on an empty log and on a login log without the denial that the image test provokes. The base policy hides some denials with `dontaudit` rules. SELinux does not log those, so the check cannot see them. Inspect each boot's serial logs and screenshots. The standalone RPM trial leaves release approval, graphical login, and security policy review open.

## Fedora login under SELinux

Read the [Fedora policy and recovery notes](selinux/README.md) before the trial. They cover the comparison with Fedora’s kmscon policy, the scope of the broker’s capabilities and how to check a removal that stopped partway through.

### Fedora 45 compatibility check

Use the [Fedora 45 cloud image](https://dl.fedoraproject.org/pub/fedora/linux/releases/45/Cloud/x86_64/images/) after checking Fedora’s signed manifest. This test uses the Fedora 44 RPMs on Fedora 45. It does not produce a Fedora 45 build.

The stock image selects kmscon. VTium refuses to take its VTs. In the disposable overlays only, `fedora45-getty` selects the getty template before the first installation. The RPM never disables kmscon.

```sh
ci/test-native fedora45-getty "$upstream" "$images/Fedora-Cloud-Base-Generic-45-1.4.x86_64.qcow2" \
    "$work/fedora/trial/repository" "$work/boot-fedora45"
```

### Fedora removal and the RPM transaction lock

The removal script runs while `vtium` still provides `vtium-console`. It checks which packages provide the console before changing any getty links. A failed query or a list missing `vtium` stops removal. If both `vtium` and a replacement appear, the script leaves the links in place. The [offline test](ci/test-policy-removal) simulates each outcome with the scriptlet of the spec, and on the client with the installed one.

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

The guests exercise direct mode with CPU drawing. Both builds of an upgrade come from the same source, so the trial cannot show a change between two releases. The [policy notes](selinux/README.md#what-remains-unverified) describe the remaining denials.

For an independent recovery test, pass `--recovery` before the distribution name and choose a new output directory. This test installs the packages, reboots, removes them, and checks that a user can start a shell through getty on tty1 after another reboot. The three recovery boots do not count as a full trial.
