# VTium RPM packages

**Keep the console RPMs in disposable guests.** Fedora and Tumbleweed build the trial SELinux policy against their own headers. Keep a separate recovery connection available.

This repository builds `vtium-terminfo` for Fedora 44 and openSUSE Tumbleweed. When you use SSH from [vtium](https://github.com/vtium/vtium), the remote machine needs a description of your terminal. This package supplies `xterm-vtium` and its alias `vtium`. Installing it alone leaves the login console unchanged.

For signed direct downloads, compare the full fingerprint of [the RPM key](ci/release.asc) with the **Fedora and openSUSE** entry in the [official package signing fingerprints](https://packages.vtium.org/#signing-keys). Stop on any mismatch. Follow [the verification and installation guide](delivery.md). There is no subscription URL. The [console trial](CONSOLE.md) uses disposable keys. The [packaging plan](https://github.com/vtium/vtium/issues/349) tracks distribution work.

## Distribution differences

| Target | Console trial |
| --- | --- |
| Fedora 44 | The console RPM installs a [targeted SELinux module](selinux/README.md). The guide explains VT switching, login and safe removal. |
| Fedora 45 | The [compatibility trial](CONSOLE.md#fedora-45-compatibility-check) uses the Fedora 44 RPMs. The stock image assigns the consoles to kmscon. |
| openSUSE Tumbleweed | The [enforcing guest](CONSOLE.md#tumbleweed-login-under-selinux) exercises login, display handoff, upgrade and recovery on a pinned snapshot. |

## Verify the release inputs

Use Bash, Git with SSH signing support, GNU coreutils, Docker on Linux, and a GitHub CLI that supports `gh attestation verify`. Start in this repository with a trusted copy of the recipe. Check the signing key in [ci/allowed_signers](ci/allowed_signers) against the maintainer's key through a separate trusted channel.

```sh
work=$(mktemp -d)
tag=v0.1.0-alpha.18
src=vtium-0.1.0-alpha.18.tar.gz
git clone --branch "$tag" --depth 1 https://github.com/vtium/vtium.git "$work/vtium"
gh release download "$tag" -R vtium/vtium -p SHA256SUMS -p "$src" -D "$work"
ci/verify "$work/vtium" "$work"
```

Stop if verification fails. The check ties the signed tag, commit, release workflow, checksum list and source archive together. The [spec](vtium-terminfo.spec) calls the upstream `make install-terminfo` target, which needs neither Rust nor vendored crates.

## Build and test locally

The first step downloads two base images by digest and installs the build tools from each distribution. The versions of those tools follow the distribution mirrors. Use a new output directory for every run.

```sh
export FEDORA_BUILDER=vtium-rpm-fedora:local
export SUSE_BUILDER=vtium-rpm-tumbleweed:local
docker pull "$(awk '/^FROM / {print $2}' ci/Fedora)"
docker pull "$(awk '/^FROM / {print $2}' ci/Tumbleweed)"
docker build -t "$FEDORA_BUILDER" - <ci/Fedora
docker build -t "$SUSE_BUILDER" - <ci/Tumbleweed
ci/rehearse fedora "$work/$src" "$work/fedora"
ci/rehearse tumbleweed "$work/$src" "$work/tumbleweed"
```

Each run disables networking for the following steps.

1. [Build](ci/build) as an ordinary user. Verify the source digest again before unpacking. Compile both names with tic, read each with infocmp, and check the entries, licenses and file list.
2. [Sign](ci/sign-test) a copy in a separate container. Generate a disposable key, sign the RPM, build the repository index and sign `repodata/repomd.xml`. The secret key disappears with the container.
3. [Exercise the client](ci/check-client) in fresh containers. Require the client to reject a modified index and an unsigned package in a correctly signed index. Check that rpmkeys refuses a damaged package. Install by name, verify the installed files and remove the package.

Each target directory has an `unsigned/` build, a signed `repository/` and a deliberately invalid `negative/` test fixture. Signing changes the RPM digest. Check the signed copy with `(cd "$work/fedora/repository" && sha256sum -c SHA256SUMS)` or use the corresponding Tumbleweed path. Keep the test key and all three directories out of production.

## Try a signed repository on a disposable client

The commands above perform the whole test. To repeat the successful installation manually, mount the matching target's `repository/` at `/srv/vtium` read-only inside a fresh test container. Supply the matching public test key from the signing step as `/etc/pki/rpm-gpg/vtium-test.asc`. Only trust this key inside that disposable container. Importing a key into the RPM database affects other repositories on that machine.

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
| [Fedora DNF](https://dnf5.readthedocs.io/en/latest/dnf5.conf.5.html) | `dnf --repo=vtium install vtium-terminfo` | `dnf --repo=vtium remove vtium-terminfo` |
| [openSUSE zypper](https://manpages.opensuse.org/Tumbleweed/libzypp/zypp.conf.5.en.html) | `zypper install --repo vtium vtium-terminfo` | `zypper --no-refresh remove vtium-terminfo` |

Before accepting a key prompt, compare its full fingerprint with the signing step's public key. Run `rpm -V vtium-terminfo` after installation. A successful verification prints nothing.

## Before publication

Pin the build tools and repository snapshots. Build the console for each target and verify its dependencies, PAM integration and service lifecycle in that distribution's VM. Rehearse an upgrade that leaves the current shell alive and restores the saved configuration on reboot. Select production signing, key rotation, and hosting separately. Sign only approved inputs, test the final signed bytes, and publish those exact bytes with their digests and provenance.

The packaging files use the [MIT license](LICENSE). The installed package includes upstream LICENSE and COPYING.
