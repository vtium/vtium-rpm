# The console and its terminfo entry. ci/build-suite reads the version from
# ci/suite.tsv and defines upstream, package_version and revision.
%global debug_package %{nil}
%global _build_id_links none
%global settings PREFIX=%{_prefix} FEATURES="images logind gpu bidi libseat filters scroll-pan split session-processes" HWACCEL=on DISPLAY_BUFFERS=3 CARGO_BUILD_FLAGS=--frozen
Name:           vtium
Version:        %{package_version}
%if 0%{?suse_version}
Release:        %{revision}.tw
BuildRequires:  ncurses-utils
BuildRequires:  ncurses-devel
BuildRequires:  policycoreutils-devel
Requires(post): policycoreutils selinux-tools
Requires(postun): policycoreutils selinux-tools procps
Requires(preun):  procps selinux-tools findutils grep sed
%else
Release:        %{revision}%{?dist}
BuildRequires:  ncurses
Requires:       systemd-pam
# Identical program bytes must have separate SELinux labels. Only
# deduplicate data files, since the build root lacks the new policy.
%define linkdupes_paths %{buildroot}%{_datadir}
Requires(post): policycoreutils libselinux-utils
Requires(postun): policycoreutils libselinux-utils procps-ng
Requires(preun):  procps-ng libselinux-utils findutils grep sed
%endif
Source6:        vtium.te
Source7:        vtium.fc
BuildRequires:  selinux-policy-devel checkpolicy
Requires:       selinux-policy-targeted
Summary:        Terminal emulator for the Linux console
# vtium is MIT. crate-notices.txt adds the licenses of the crates that the
# programs link. The font files, the icons of Cullet Mono, X.Org's color names
# and Unicode's tables add OFL-1.1, CC-BY-4.0, MIT-open-group and Unicode-3.0.
License:        MIT AND Apache-2.0 AND BSD-2-Clause AND BSD-3-Clause AND bzip2-1.0.6 AND CC-BY-4.0 AND ISC AND MIT-open-group AND OFL-1.1 AND Unicode-3.0
URL:            https://github.com/vtium/vtium
Source0:        vtium-%{upstream}.tar.gz
Source1:        vtium-%{upstream}-vendor.tar.zst
Source2:        vtium-%{upstream}-dependencies.tsv
Source3:        terminus-font-4.49.1.tar.gz
Source4:        terminus-ttf-4.49.3.zip
Source5:        FontPatcher.zip
ExclusiveArch:  x86_64
BuildRequires:  make gcc cargo >= 1.88
# Python writes the copyright notices of the crates.
BuildRequires:  fontforge python3 >= 3.11 zstd
BuildRequires:  pkgconfig(libudev) pkgconfig(libsystemd) pkgconfig(libseat) pkgconfig(xkbcommon)
Requires:       vtium-terminfo = %{version}-%{release}
Requires:       libEGL.so.1()(64bit) libgbm.so.1()(64bit)
# The configuration editor and the small tools have releases of their own.
# vtium runs without them, from a vtium.conf that is written by hand.
Recommends:     vtium-config
Recommends:     vtium-tools
Requires:       systemd
Requires:       /usr/bin/login
Requires(post): /usr/bin/systemd-sysusers
Provides:       vtium-console = %{version}-%{release}

%description
vtium draws on a Linux virtual terminal through DRM/KMS. It includes
the font and image helpers. The package vtium-config holds the
configuration editor, and vtium-tools holds small programs for the
terminal.

%package terminfo
Summary:        Terminal description for the vtium Linux console
License:        MIT
BuildArch:      noarch

%description terminfo
The xterm-vtium entry and its alias vtium describe the console to applications.

%prep
%setup -q -n vtium-%{upstream}
tar -xf %{SOURCE1}
install -Dm644 -t "$XDG_CACHE_HOME/vtium/fonts" %{SOURCE3}
install -Dm644 -t "$XDG_CACHE_HOME/vtium/cullet-mono" %{SOURCE4} %{SOURCE5}

%build
mkdir policy
cp %{SOURCE6} policy/
# Label the files where this build installs them.
sed 's|^@PREFIX@/|%{_prefix}/|' %{SOURCE7} >policy/vtium.fc
if grep -n @PREFIX@ policy/vtium.fc; then exit 1; fi
make -C policy -f /usr/share/selinux/devel/Makefile vtium.pp
# Use upstream Cargo profiles. Fedora overrides minspec with opt-level=3.
export RUSTFLAGS="--remap-path-prefix=$PWD=/usr/src/vtium-%{upstream}"
make %{settings} install-build
make %{settings} font-files
%if 0%{?suse_version}
# Tumbleweed reports "libfontforge VERSION". The font tool expects
# "fontforge VERSION". Preserve the version and every other invocation.
mkdir tools-bin
cat >tools-bin/fontforge <<'SCRIPT'
#!/bin/bash
set -eo pipefail
if [[ ${!#} == --version ]]; then
    /usr/bin/fontforge "$@" | sed 's/^libfontforge /fontforge /'
else
    exec /usr/bin/fontforge "$@"
fi
SCRIPT
chmod 755 tools-bin/fontforge
export PATH="$PWD/tools-bin:$PATH"
%endif
if test -f "$CARGO_TARGET_DIR/cullet-mono/build.tsv"; then
    make %{settings} cullet-mono-check
else
    make %{settings} cullet-mono
fi

%install
install -Dm644 policy/vtium.pp %{buildroot}%{_datadir}/selinux/packages/vtium.pp
export RUSTFLAGS="--remap-path-prefix=$PWD=/usr/src/vtium-%{upstream}"
make %{settings} install DESTDIR=%{buildroot} PKGNAME=vtium
make install-terminfo PREFIX=/usr DESTDIR=%{buildroot} PKGNAME=vtium-terminfo
install -Dm644 -t %{buildroot}/usr/share/doc/vtium %{SOURCE2}

# The service has a separate inode and entry label. Administrator commands
# and the emergency getty helper must retain their own caller's permissions.
install -Dm755 %{buildroot}/usr/bin/vtium %{buildroot}/usr/libexec/vtium/vtium
for unit in vtium vtium-seat vtium-seat-split; do
    file=%{buildroot}/usr/lib/systemd/system/$unit@.service
    sed -i 's|^ExecStart=/usr/bin/vtium |ExecStart=/usr/libexec/vtium/vtium |' "$file"
    grep -q '^ExecStart=/usr/libexec/vtium/vtium ' "$file" || exit 1
done

%check
cmp %{buildroot}/usr/bin/vtium %{buildroot}/usr/libexec/vtium/vtium
if [ %{buildroot}/usr/bin/vtium -ef %{buildroot}/usr/libexec/vtium/vtium ]; then exit 1; fi
version=$(sed -n 's/^version = "\([^"]*\)"$/\1/p' Cargo.toml | head -1)
test -n "$version"
%{buildroot}/usr/bin/vtium --version | grep -Fx "vtium $version"
for name in xterm-vtium vtium; do
    infocmp -A %{buildroot}/usr/share/terminfo -x "$name" | grep -F 'xterm-vtium|vtium|'
done
# The programs that crate-notices.txt names. The build writes the file.
for name in vtium vtium-font-helper vtium-image; do
    grep "^- $name [0-9]" %{buildroot}/usr/share/licenses/vtium/crate-notices.txt
done

%post
# Install into the targeted store before changing any getty links. A
# container can populate an offline store but cannot load kernel policy.
module=%{_datadir}/selinux/packages/vtium.pp
if selinuxenabled; then
    if ! grep -Eq '^SELINUXTYPE=targeted$' /etc/selinux/config; then
        echo 'The console trial requires targeted policy.' >&2
        exit 1
    fi
    semodule -s targeted -X 200 -i "$module" || exit 1
    check_type() {
        restorecon "$1" && matchpathcon -V "$1" || return 1
        case "$(stat -c %%C "$1")" in
            *:object_r:"$2":*) ;;
            *) echo "Check the SELinux label on $1 before enabling the console." >&2; return 1 ;;
        esac
    }
    check_type /usr/libexec/vtium/vtium vtium_exec_t || exit 1
    check_type /usr/bin/vtium-font-helper vtium_worker_exec_t || exit 1
    check_type /usr/bin/vtium-image vtium_image_exec_t || exit 1
    for file in /usr/lib/systemd/system/vtium*.service; do
        case "$file" in
            */vtium@.service) check_type "$file" vtium_direct_unit_t || exit 1 ;;
            *) check_type "$file" vtium_service_t || exit 1 ;;
        esac
    done
    for dir in /run/vtium /var/cache/vtium; do
        if [ -d "$dir" ]; then restorecon -R "$dir" || exit 1; fi
    done
else
    semodule -n -s targeted -X 200 -i "$module" || exit 1
fi
systemd-sysusers /usr/lib/sysusers.d/vtium-image.conf /usr/lib/sysusers.d/vtium-split.conf || exit 1
if [ "$1" -eq 1 ]; then
    vtium console enable --direct --all || echo 'To claim free VTs later, run vtium console enable --direct --all as root.'
else
    echo 'Running sessions keep the old build until the next login service start.'
fi
# A batch.conf in /etc/vtium can come from an earlier version, also after a
# removal. vtium adds what this version newly ships to it, and says so.
# Without a batch.conf there is nothing to add. Status 0 also covers a
# batch.conf that vtium does not use and leaves alone, so only vtium's own
# words say what happened.
said=$(/usr/bin/vtium activate-shipped 2>&1) || said="$said
The command failed. Once the reason is gone, run it again as root."
if [ -n "$said" ]; then
    printf 'vtium activate-shipped said:\n%%s\n' "$said"
fi

%preun
# A replacement console can already own the same VTs at this point.
if [ "$1" -eq 0 ]; then
    # Removing the domain invalidates the contexts of running processes.
    # The administrator chooses when it is safe to stop existing sessions.
    require_idle() {
        if selinuxenabled; then
            contexts=$(ps -e -o label=) || exit 1
            case "$contexts" in
                *:vtium_t:*|*:vtium_image_t:*)
                    echo 'Stop the VTium consoles from a recovery login before removing the SELinux policy.' >&2
                    exit 1 ;;
            esac
        fi
    }
    require_idle
    providers=$(rpm -q --whatprovides vtium-console --qf '%%{NAME}\n') || exit 1
    # The installed package still provides the console at this point.
    # Only a second provider can justify leaving the links in place.
    if ! printf '%%s\n' "$providers" | grep -Fxq vtium; then
        echo 'Cannot confirm the installed VTium console provider. Stopping removal.' >&2
        exit 1
    fi
    if [ "$providers" = vtium ]; then
        if [ -d /run/systemd/system ]; then
            vtium console disable --all || exit 1
        elif [ -d /etc/systemd/system ]; then
            # vtium console changes nothing where systemd does not run, such
            # as in a rescue chroot. The links would then name units that are
            # gone, and the next boot would have no login on these VTs. An
            # image build has no such links, so the removal goes on there.
            links=$(find /etc/systemd/system/ -type l -lname '*/vtium*@.service') || exit 1
            if [ -n "$links" ]; then
                links=$(printf '%%s\n' "$links" | LC_ALL=C sort)
                {
                    echo 'vtium stays installed. systemd does not run here, so vtium cannot give its VTs'
                    echo 'back to getty. These links start vtium. Without the package, the VTs would have'
                    echo 'no text login:'
                    printf '%%s\n' "$links" | sed 's/^/  /'
                    echo 'Boot the system and remove the package there. To remove it here, delete the'
                    echo 'links and enable getty first, with these commands:'
                    printf '%%s\n' "$links" | sed 's/^/  rm /'
                    printf '%%s\n' "$links" |
                        sed -n 's|^.*/getty\.target\.wants/vtium.*@\(tty[0-9]*\.service\)$|  systemctl add-wants getty.target getty@\1|p'
                } >&2
                exit 1
            fi
        fi
    fi
    # An activation may have raced the change to the getty links.
    require_idle
fi

%postun
if [ "$1" -eq 0 ]; then
    if selinuxenabled; then
        # The files have gone. Keep the module if a console started in
        # the interval between the two scriptlets.
        contexts=$(ps -e -o label=) || exit 1
        case "$contexts" in
            *:vtium_t:*|*:vtium_image_t:*)
                echo 'VTium started during removal. Keeping its SELinux policy active.' >&2
                exit 1 ;;
        esac
        semodule -s targeted -X 200 -r vtium || exit 1
        for dir in /run/vtium /var/cache/vtium; do
            if [ -d "$dir" ]; then restorecon -R "$dir" || exit 1; fi
        done
    else
        semodule -n -s targeted -X 200 -r vtium || exit 1
    fi
fi

%preun terminfo
# dnf goes on when the scriptlet above refuses, and would remove this package
# from under the sessions that use it.
if [ "$1" -eq 0 ] && [ -e /usr/libexec/vtium/vtium ]; then
    echo 'vtium is still installed, and its sessions need vtium-terminfo. Remove vtium first.' >&2
    exit 1
fi

%files
%{_datadir}/selinux/packages/vtium.pp
/usr/libexec/vtium
%config(noreplace) /etc/pam.d/vtium
%config(noreplace) /etc/vtium
/usr/bin/vtium
/usr/bin/vtium-font-helper
/usr/bin/vtium-image
/usr/bin/vtium-gallery
/usr/lib/sysusers.d/vtium-*.conf
/usr/lib/systemd/system/vtium*.service
/usr/share/vtium
/usr/share/man/man1/vtium-gallery.1*
/usr/share/man/man5/vtium.conf.5*
/usr/share/man/man8/vtium.8*
%doc /usr/share/doc/vtium
%license /usr/share/licenses/vtium

%files terminfo
%license /usr/share/licenses/vtium-terminfo
/usr/share/terminfo/x/xterm-vtium
/usr/share/terminfo/v/vtium
