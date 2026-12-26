# Check a signed RPM download

Use a disposable virtual machine with a separate recovery login. These direct downloads target Fedora 44 and openSUSE Tumbleweed x86-64. The Tumbleweed trial used the 19 December 2026 snapshot. Fedora 45 used the Fedora 44 packages with getty selected in a test overlay. There is no Fedora 45 build or repository subscription.

The console needs Linux 6.12 or later. Installation can enable VTium on free virtual terminals for the next boot. It installs a targeted SELinux module. Read [the policy and removal guide](selinux/README.md) before installing. Keep SELinux enforcing. The tests cover direct mode with CPU drawing. Fedora still denies executable memory for the software GPU driver. File access, signalling and kernel message denials remain under review on both distributions.

## Verify the files

Each program has releases of its own, one for each distribution. A tag of `vtium` names the distribution, the version and the package revision. A tag of `vtium-config` or `vtium-tools` also names the program, as in `fedora-44-x86_64-vtium-config-v0.1.0-alpha.19-1`. Alpha 18 has releases of `vtium` alone, which hold all commands.

Choose one tag and download its assets into a new directory. Use a trusted checkout of the packaging repository with the corresponding signed tag and a trusted copy of the maintainer's SSH signing key. Compare the key in `ci/allowed_signers` with that copy. Run these commands from the root of the checkout. The second tag is for openSUSE.

```sh
tag=fedora-44-x86_64-v0.1.0-alpha.18-1
# tag=tumbleweed-x86_64-v0.1.0-alpha.18-1
git -c gpg.ssh.allowedSignersFile="$PWD/ci/allowed_signers" verify-tag "$tag"
git switch --detach "$tag"
gpg --show-keys --fingerprint ci/release.asc
```

Stop on any verification failure. Compare the entire RPM fingerprint with the **Fedora and openSUSE** entry in the [official package signing fingerprints](https://packages.vtium.org/#signing-keys) before importing it. The expected fingerprint is `B379F20FDAE63904BBCA98459488D5B384A02A08`.

```sh
set -eu
files=$(mktemp -d)
gh release download "$tag" -R vtium/vtium-rpm -D "$files"
ci/check-release "$tag" "$files"
for asset in "$files"/*; do
    gh attestation verify "$asset" --repo vtium/vtium-rpm \
        --signer-workflow vtium/vtium-rpm/.github/workflows/delivery.yml \
        --source-ref refs/heads/main --source-digest "$(git rev-parse HEAD)" \
        --deny-self-hosted-runners
done
```

The SSH tag signs the digest of `SHA256SUMS`. The [verifier](ci/check-release) checks both RPM signatures in a separate key database. The [workflow](.github/workflows/delivery.yml) attests to the verified delivery files. The packages were built locally with networking disabled. The receipt in `delivery.json` records the recipe, source, builder images, hashes before and after signing and the guest tests.

## Try the packages

After verification, an administrator can import the RPM key with `rpmkeys --import ci/release.asc`. That import trusts the key in the system RPM database. Use `dnf --setopt=localpkg_gpgcheck=1 install "$files"/*.rpm` on Fedora or `zypper install "$files"/*.rpm` on Tumbleweed. Review the transaction and stop on an unexpected signer. From Alpha 19 on, `vtium` recommends `vtium-config` and `vtium-tools`. Without a repository that holds them, download the releases of all three programs and give their files in one command. `vtium-tools-vt` adds `/usr/bin/vt`, so leave its file out where another program is called `vt`. Keep a recovery connection available through reboot. Before removing the console, save work and [stop it from the recovery login](selinux/README.md). Check that getty accepts a login after removal. [Fedora 44 can report an RPM lock error](CONSOLE.md#fedora-removal-and-the-rpm-transaction-lock) during the provider lookup.

## Prepare a release

Release vtium first, then vtium-config, and vtium-tools last. `vtium-config` needs a `vtium` that is at least Alpha 19. Move each program with [ci/bump-release](README.md#what-the-packages-are-built-from) and merge the changed ci/suite.tsv before you build.

Follow the [offline build and guest guide](CONSOLE.md). Record the tested recipe and unsigned digests. Sign copies of only the approved packages of one program for each target using the maintainer's vault. Keep private keys off runners. Verify the embedded signatures and compare the main header and payload with the unsigned files. Record the signed hashes. Repeat clean install, upgrade, reboot, idle VT activation, removal and getty recovery with these exact files.

Name the downloads and the tag as `read_target` in [ci/suite.sh](ci/suite.sh) does. GitHub takes no tilde in a name, so a hyphen takes its place. Write the hashes of the packages, in that order, and the hash of `delivery.json` to `SHA256SUMS`. At the reviewed main commit, sign the annotated tag with the output of `sha256sum SHA256SUMS` as its message. Check the files locally, push the protected tag and stage a prerelease draft. Include the [official package signing fingerprints](https://packages.vtium.org/#signing-keys) in the release notes. Run the delivery workflow on main with the numeric draft ID. Download all files again and repeat both verification commands above. Check the maintainer's authorization, release notes, asset IDs and SHA-256 digests before publishing. Verify the public files and immutability afterwards. A correction needs a new revision.
