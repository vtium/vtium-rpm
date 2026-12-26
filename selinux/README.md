# Console login under SELinux on Fedora and Tumbleweed

Each builder compiles [the policy](vtium.te) with the distribution’s headers. The console RPM includes the module. The separate terminfo package leaves the policy alone. [Proposed ADR-1527](https://github.com/vtium/vtium/blob/4758faca1/docs/architecture/project/ADR-1527-the-fedora-packager-confines-console-login-with-selinux.md) records the Fedora boundary. The [Tumbleweed trial](../CONSOLE.md#tumbleweed-login-under-selinux) checks the same rules on a rolling release.

## Which processes change context

The [RPM recipe](../vtium.spec) and [file contexts](vtium.fc) work together. The systemd console units start `/usr/libexec/vtium/vtium` in `vtium_t`. The administrator command and the emergency getty unit use `/usr/bin/vtium`. Both files contain the same bytes. A hard link would give them the same label and prevent the recovery command from querying systemd. Fedora’s duplicate finder runs only on the data directory in this recipe.

The commands of `vtium-config` and `vtium-tools` have no label or domain of their own. They run in the domain of the user who starts them, and so does the font helper when `vtium-config` starts it.

The RPM installs the targeted policy at priority 200. On an active SELinux system it checks the labels on the service, workers, and units before enabling the console. The service hands authentication to the distribution’s `local_login_t`. The user’s SELinux mapping determines the shell context.

One rule affects the whole `init_t` domain. It allows reading and writing PTY masters that systemd receives in its descriptor store. The rule grants no permission to open the device. The module adds no permissive domain or audit suppression.

## Starting a console on an idle VT

In direct mode, `autovt@.service` points to `vtium@.service`. When a user selects an idle VT, logind asks systemd to start the matching instance. Previously all six VTs could have running brokers while logind lacked permission to start a new one. Stopping the idle broker on tty5 and switching to that VT left the service inactive. The logind journal reported access denied on Fedora 44, Fedora 45 with getty and Tumbleweed.

The [file contexts](vtium.fc) assign `vtium_direct_unit_t` to the direct template. The [policy](vtium.te) lets `systemd_logind_t` start instances of that template. The permission applies to every instance, including instances outside tty1 to tty6. It adds no stop permission. The seat and recovery templates retain `vtium_service_t` and receive no new permission.

The [guest test](../ci/native/packages) keeps the tester on tty3, stops the idle service on tty5 and checks that it is inactive. It then switches to tty5 without issuing a start command. The new broker must take DRM master and the original console must take it back on tty3. This runs after a fresh install and after rebooting the upgraded guest. Keep the test inside a disposable VM. Stopping an occupied VT would end its session.

## Who controls the display

The direct console follows Fedora’s SELinux policy for kmscon. We inspected the installed `kmscon` module on each test image. All three allow `kmscon_t` to use `sys_admin` and `sys_tty_config`.

| Guest | Installed `selinux-policy-targeted` | Console before the trial |
| --- | --- | --- |
| Fedora 44 | `43.3-1.fc44` | getty |
| Fedora 45 | `45.23-1.fc45` | kmscon |
| Tumbleweed 20261219 | `20261215-1.1` | getty |

To repeat the comparison, run these commands as root in a disposable guest. The extraction writes a copy of the installed policy in a temporary directory.

```sh
getenforce
rpm -q selinux-policy-targeted
(
    cd "$(mktemp -d)" || exit 1
    semodule -n -c -E kmscon || exit 1
    grep -F '(allow kmscon_t self (capability ' kmscon.cil
)
```

On a VT switch the card can already be open in several brokers. When a descriptor has never held DRM master, the [kernel’s permission check](https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/drm_auth.c) requires `CAP_SYS_ADMIN`. Without permission to use that capability, the first VT could work while the next VT fell back to getty.

The rule covers `vtium_t`. It allows use of the [broader capability](https://man7.org/linux/man-pages/man7/capabilities.7.html) wherever the process already has it. The root broker holds it. The drawing and session workers drop their Linux capabilities. The permission applies throughout the domain, including operations outside DRM. For example, Linux checks the same capability for mounts. Other SELinux checks still apply. Keep the worker checks with the handoff test.

A separate experiment could ask [logind for a device](https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.login1.html) through `TakeDevice` in seat mode. That would change who manages the device. This direct mode trial provides no evidence that the broker can drop the capability in seat mode.

## Which images the console can show

A program can send VTium an image inline, or name a file, a temporary file or a shared-memory object. VTium opens a named file with its image helper, `/usr/bin/vtium-image`, which runs as the logged-in user in a domain of its own, `vtium_image_t`. The root broker stays in `vtium_t`, and the policy gives it no direct access to home files. It chooses the account that each helper runs as, so a compromised broker could still ask a helper to read one. [ADR-1527 D4](https://github.com/vtium/vtium/blob/main/docs/architecture/project/ADR-1527-the-fedora-packager-confines-console-login-with-selinux.md) records the decision.

| Place | Allowed |
| --- | --- |
| Ordinary files in the home directory, and `~/.cache` | yes |
| The user’s files in `/tmp` and `/dev/shm`, and those in `/run/user`, which have the same type | yes |
| Files that packages install under `/usr` | yes |
| `~/.ssh`, `~/.gnupg`, `~/.config` and other home files with a type of their own | no |
| Files on NFS or Samba | with `use_nfs_home_dirs` or `use_samba_home_dirs` |
| FAT, exFAT and NTFS file systems, on removable and fixed drives | with `vtium_image_read_removable`, off by default |

**Network home directories lose the protection for `~/.ssh` and `~/.gnupg`.** Files on NFS and Samba normally share one type, so SELinux cannot tell a key from a picture there. The user’s file permissions still apply. The Tumbleweed image we tested has `use_nfs_home_dirs` on, and the Fedora 44 image has it off.

A program gets the same answer for a refused file as for a missing one. To allow images from USB drives, run `sudo setsebool -P vtium_image_read_removable on`.

Before the broker starts a helper for a file, it finds out who is logged in. It reads the owner of the session’s terminal, the control groups of the login process and of process 1, and logind’s session records. Two of these rules reach further than VTium needs, because SELinux gives the things they cover one label. The broker may open any user’s terminal, SSH sessions included, where file ownership allows it. It may also read the other files in `/proc` of login processes and of process 1. VTium refuses every file when it cannot read them.

The broker also uses the `kill` capability, because the helper runs under another account. Without it, a helper that hung kept running after its user logged out. The policy limits the signals to VTium’s own domains.

## What the guest checks

The guest sends one image from each allowed place and one from `~/.ssh`, and compares VTium’s replies with [the expected list](../ci/native/images.expected). It turns each boolean on and off. Memory file systems with the labels of a FAT drive and of NFS and Samba shares stand in for the real ones. It checks that neither domain may read SSH keys, GnuPG keys or `~/.config`, and that the broker may not read home files. It also freezes the image helper, logs out and requires VTium to stop it.

The [guest test](../ci/native/packages) requires enforcement on each boot. It checks the service label, the login process, its parent broker, and the tester’s shell. The pinned images map the tester to `unconfined_t`. The drawing and session workers must have empty permitted, effective, and bounding capability sets with NoNewPrivs enabled. The guest checks for a stored descriptor and exercises the getty fallback on a free VT while the policy is installed.

A shell alone could be the recovery getty. The clean guest visits VTs 1, 2, 4, 5 and 6 and returns to VT 3. It checks the active broker against the virtio card’s DRM client table after every switch.

## Remove the trial from a guest

The removal test first attempts to erase the console with its service running. The RPM must refuse. The guest then stops the test units, removes every package, reboots, and checks getty and the absence of the module. For a manual trial, save work and log out first. Use a separate recovery connection to stop the VTium units before removing the RPM. Stopping a unit ends activity on its VT.

**A refused removal can still take the other packages away.** `dnf remove vtium` also removes `vtium-config`, `vtium-tools` and `vtium-tools-vt`, and goes on with them after `vtium` refuses. zypper stops at `vtium`, and has removed some of the others by then. `vtium-terminfo` refuses to go while `vtium` is installed, because every session on the console needs its terminal description. If you keep the console, run `dnf install` or `zypper install` with `vtium-config vtium-tools vtium-tools-vt`. When you try the removal again with zypper, name every package that is left, because zypper has forgotten that they came along with `vtium`.

**Remove the packages from the running system.** Where systemd does not run, such as in a rescue chroot, vtium cannot give its VTs back to getty. The removal is then refused while `/etc/systemd/system` holds links to vtium's units. The message lists the links, and the commands that delete them and enable getty. An image build has no such links, so the packages can be removed there.

The [offline test](../ci/test-policy-removal) runs the installed scriptlets with simulated service changes. On a running systemd system, a failed disable, or a new `vtium_t` or `vtium_image_t` process during disable, stops the erase. If the final check detects a late start after the files are gone, the RPM leaves the module loaded. These checks sample the process list. They cannot prevent a concurrent manual start.

Keep the recovery connection open. Check the remaining state before retrying.

```sh
rpm -q vtium
systemctl list-units 'vtium@*.service'
ps -eZ | grep -E ':vtium(_image)?_t:'
semodule -lfull | grep -w vtium
```

If the RPM is still installed, stop the remaining consoles after their users log out and retry removal. If only the policy remains in the disposable guest, collect the journal and restore the guest snapshot. Never unload a domain while its processes are running.

## What remains unverified

These tests cover direct mode in a virtual machine. The guest used CPU drawing. In particular, SELinux denied executable memory for the software GPU driver. The policy also leaves access to kernel messages and some shader cache operations restricted. [A list](../ci/native/denials) names the denials that the guests show, and a new one fails the test. Denials that the base policy hides with `dontaudit` never reach the log or the test. Keep the audit logs for review. The trial leaves hardware acceleration, seat mode, physical USB drives, network shares, and other user mappings open.
