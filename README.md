# VTium RPM packages

**Keep the console RPMs in disposable guests.** Fedora and Tumbleweed build the trial SELinux policy against their own headers. Keep a separate recovery connection available.

This repository builds the RPM packages of [vtium](https://github.com/vtium/vtium), [vtium-config](https://github.com/vtium/vtium-config) and [vtium-tools](https://github.com/vtium/vtium-tools) for Fedora 44 and openSUSE Tumbleweed. The [packaging plan](https://github.com/vtium/vtium/issues/349) tracks distribution work.

For signed direct downloads, compare the full fingerprint of [the RPM key](ci/release.asc) with the **Fedora and openSUSE** entry in the [official package signing fingerprints](https://packages.vtium.org/#signing-keys). Stop on any mismatch. Follow [the verification and installation guide](delivery.md). There is no subscription URL. The [console trial](CONSOLE.md) uses disposable keys.

## The packages

Each program has a spec of its own, because the three are released at different times.

| Package | Spec | What it holds |
| --- | --- | --- |
| `vtium` | [vtium.spec](vtium.spec) | The console, its font and image helpers, its services, its fonts and the SELinux module |
| `vtium-terminfo` | vtium.spec | The terminal description `xterm-vtium` and its alias `vtium`. Install it alone on a machine that you reach over SSH from vtium. |
| `vtium-config` | [vtium-config.spec](vtium-config.spec) | The configuration editor, `vtium-config` and `vtcfg` |
| `vtium-tools` | [vtium-tools.spec](vtium-tools.spec) | A markdown reader, an ANSI art viewer and a clipboard tool, with the names `vtium-tools`, `vtium-clipboard` and `vticlip` |
| `vtium-tools-vt` | vtium-tools.spec | The short command `vt` |

The names below work once a repository holds the packages. `dnf install vtium` and `zypper install vtium` bring all five. `vtium` needs only `vtium-terminfo` and recommends the others, so you can leave them out and write `/etc/vtium/vtium.conf` by hand:

```sh
dnf --setopt=install_weak_deps=False install vtium
zypper install --no-recommends vtium
```

- **On openSUSE, an upgrade asks for the recommended packages again.** To keep them away, run `zypper addlock vtium-config vtium-tools`.
- Some small openSUSE images carry the package `zypp-no-recommends`, which turns recommended packages off. Add `--recommends` there to get all five.
- When another package on the machine holds `/usr/bin/vt`, or arrives in the same step, `vtium-tools-vt` stays out and everything else is installed. `vtium-tools-vt` conflicts with such a package, so remove `vtium-tools-vt` before you install another `vt`. Neither Fedora 44 nor Tumbleweed has one today. To put the command into `vtium-tools` again, change the line `%bcond_without vt_package` in vtium-tools.spec.

### From Alpha 18 to Alpha 19

Up to Alpha 18, the package `vtium` held `vtium-config`, `vtcfg`, `vtium-clipboard` and `vticlip`. Remove `vtium` and `vtium-terminfo`, then install `vtium` again. Your `vtium.conf` and `batch.conf` in `/etc/vtium` stay. RPM keeps a file of the package that you edited, such as a font set, with `.rpmsave` after its name.

## Distribution differences

| Target | Console trial |
| --- | --- |
| Fedora 44 | The console RPM installs a [targeted SELinux module](selinux/README.md). The guide explains VT switching, login and safe removal. |
| Fedora 45 | The [compatibility trial](CONSOLE.md#fedora-45-compatibility-check) uses the Fedora 44 RPMs. The stock image assigns the consoles to kmscon. |
| openSUSE Tumbleweed | The [enforcing guest](CONSOLE.md#tumbleweed-login-under-selinux) exercises login, display handoff, upgrade and recovery on a pinned snapshot. |

## What the packages are built from

[ci/suite.tsv](ci/suite.tsv) has one row for each program: the version, the package revision, the commit, its time, and the SHA-256 of the release's `SHA256SUMS`, which lists every file. The font sources are in [ci/fonts.tsv](ci/fonts.tsv).

One command moves a program to its newest release, or to the tag that you name:

```sh
ci/bump-release vtium
ci/bump-release vtium-config
ci/bump-release vtium-tools v0.1.0-alpha.19
```

It downloads the release and changes the row only after [ci/verify](ci/verify) passes. The check ties the maintainer's signature, the name inside the tag, the commit, the release workflow, the checksum list and the files together. Compare the key in [ci/allowed_signers](ci/allowed_signers) with the maintainer's key through a separate trusted channel. When only the packaging changes, raise the revision in the row by hand.

You need Bash, curl, jq, Git with SSH signing support, and a GitHub CLI that is logged in and supports `gh attestation verify`.

### Before a release exists

A version with a plus sign, such as `0.1.0-alpha.19+a1e136b03a8a`, is a local trial of that commit. **ci/suite.tsv names trials of all three programs until Alpha 19 is out.** Trials are for disposable clients, and `ci/check-release` refuses them. This makes the files of a trial and its row:

```sh
ci/make-trial vtium-config ../vtium-config 0.1.0-alpha.19 "$inputs"
```

The command needs cargo, and the network for crates that cargo does not have yet. Another version of cargo, tar or zstd can make other bytes from the same commit, and the build refuses those. So make the files again on each machine that builds a trial.

## Tests

`ci/test` runs every test that needs no container, no network and no key. Every pull request runs it. Each pull request also builds the images of both distributions, checks the specs and the SELinux policy in them with [ci/check-recipe](ci/check-recipe), and checks every pinned input that is published. The [console trial](CONSOLE.md) builds the packages offline, installs them with `dnf` and `zypper` on clean clients, and boots them in virtual machines.

## Try a signed repository on a disposable client

[The rehearsal](CONSOLE.md#build-and-install) performs the whole test. To repeat an installation by hand, mount `trial/repository/` of the matching target at `/srv/vtium` read-only inside a fresh test container. Supply `test.asc` from the same folder as `/etc/pki/rpm-gpg/vtium-test.asc`. Only trust this key inside that disposable container. Importing a key into the RPM database affects other repositories on that machine.

As root inside the container, import the key with `rpmkeys --import /etc/pki/rpm-gpg/vtium-test.asc`. Save the following file as `/etc/yum.repos.d/vtium.repo` on Fedora or `/etc/zypp/repos.d/vtium.repo` on openSUSE.

```ini
[vtium]
name=VTium local test
baseurl=file:///srv/vtium
enabled=1
gpgcheck=1
pkg_gpgcheck=1
repo_gpgcheck=1
gpgkey=file:///etc/pki/rpm-gpg/vtium-test.asc
```

| Client | Install | Remove |
|---|---|---|
| [Fedora DNF](https://dnf5.readthedocs.io/en/latest/dnf5.conf.5.html) | `dnf install vtium` | `dnf remove vtium` |
| [openSUSE zypper](https://manpages.opensuse.org/Tumbleweed/libzypp/zypp.conf.5.en.html) | `zypper install --recommends vtium` | `zypper remove --clean-deps vtium` |

Before accepting a key prompt, compare its full fingerprint with the signing step's public key. Run `rpm -V vtium` after installation. A successful verification prints nothing. Remove the packages from the running system, because only there can vtium give its virtual terminals back. [Remove the trial from a guest](selinux/README.md#remove-the-trial-from-a-guest) says when a removal is refused, and what to do then.

## Before publication

Pin the build tools and repository snapshots. Select key rotation and hosting separately. Sign only approved inputs, test the final signed bytes, and publish those exact bytes with their digests and provenance.

The packaging files use the [MIT license](LICENSE). Each installed package includes the license files of its program and `crate-notices.txt`, the copyright notices of the crates that its programs link. Its License tag names every license in that file.
