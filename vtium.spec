%global upstream 0.1.0-alpha.17
%global debug_package %{nil}
%global _build_id_links none
%global settings PREFIX=/usr FEATURES="images logind gpu bidi libseat filters scroll-pan split session-processes" HWACCEL=on DISPLAY_BUFFERS=3 CARGO_BUILD_FLAGS=--frozen
Name:           vtium
Version:        0.1.0~alpha.17
%if 0%{?suse_version}
Release:        %{revision}.tw
BuildRequires:  ncurses-utils
BuildRequires:  ncurses-devel
%else
Release:        %{revision}%{?dist}
BuildRequires:  ncurses
Requires:       systemd-pam
%endif
Summary:        Terminal emulator for the Linux console
License:        MIT
URL:            https://github.com/vtium/vtium
Source0:        vtium-%{upstream}.tar.gz
Source1:        vtium-%{upstream}-vendor.tar.zst
Source2:        vtium-%{upstream}-dependencies.tsv
Source3:        terminus-font-4.49.1.tar.gz
Source4:        terminus-ttf-4.49.3.zip
Source5:        FontPatcher.zip
ExclusiveArch:  x86_64
BuildRequires:  make gcc cargo >= 1.88
BuildRequires:  fontforge python3 zstd
BuildRequires:  pkgconfig(libudev) pkgconfig(libsystemd) pkgconfig(libseat) pkgconfig(xkbcommon)
Requires:       vtium-terminfo = %{version}-%{release}
Requires:       libEGL.so.1()(64bit) libgbm.so.1()(64bit)
Requires:       systemd
Requires:       /usr/bin/login
Requires(post): /usr/bin/systemd-sysusers
Provides:       vtium-console = %{version}-%{release}

%description
vtium draws on a Linux virtual terminal through DRM/KMS. It includes
the font and image helpers, configuration tool, and clipboard tool.

%package terminfo
Summary:        Terminal description for the vtium Linux console
BuildArch:      noarch

%description terminfo
The xterm-vtium entry and its alias vtium describe the console to applications.

%prep
%setup -q -n vtium-%{upstream}
tar -xf %{SOURCE1}
install -Dm644 -t "$XDG_CACHE_HOME/vtium/fonts" %{SOURCE3}
install -Dm644 -t "$XDG_CACHE_HOME/vtium/cullet-mono" %{SOURCE4} %{SOURCE5}

%build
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
export RUSTFLAGS="--remap-path-prefix=$PWD=/usr/src/vtium-%{upstream}"
make %{settings} install DESTDIR=%{buildroot} PKGNAME=vtium
make install-terminfo PREFIX=/usr DESTDIR=%{buildroot} PKGNAME=vtium-terminfo
install -Dm644 -t %{buildroot}/usr/share/doc/vtium %{SOURCE2}

%check
%{buildroot}/usr/bin/vtium --version | grep -Fx 'vtium %{upstream}'
for name in xterm-vtium vtium; do
    infocmp -A %{buildroot}/usr/share/terminfo -x "$name" | grep -F 'xterm-vtium|vtium|'
done

%post
systemd-sysusers /usr/lib/sysusers.d/vtium-image.conf /usr/lib/sysusers.d/vtium-split.conf || exit 1
if [ "$1" -eq 1 ]; then
    vtium console enable --direct --all || echo 'To claim free VTs later, run vtium console enable --direct --all as root.'
else
    vtium-config activate-shipped || echo 'Check the new resources with vtium-config activate-shipped.'
    echo 'Running sessions keep the old build until the next login service start.'
fi

%preun
# A replacement console can already own the same VTs at this point.
if [ "$1" -eq 0 ]; then
    providers=$(rpm -q --whatprovides vtium-console --qf '%%{NAME}\n') || exit 1
    if [ "$providers" = vtium ]; then
        vtium console disable --all || echo 'Check the getty links under /etc/systemd/system before rebooting.'
    fi
fi

%files
%config(noreplace) /etc/pam.d/vtium
%config(noreplace) /etc/vtium
/usr/bin/vtium*
/usr/bin/vtcfg
/usr/bin/vticlip
/usr/lib/sysusers.d/vtium-*.conf
/usr/lib/systemd/system/vtium*.service
/usr/share/vtium
/usr/share/man/man*/vtium*
/usr/share/man/man1/vticlip.1*
/usr/share/man/man1/vtcfg.1*
/usr/share/bash-completion/completions/vtcfg
/usr/share/fish/vendor_completions.d/vtcfg.fish
/usr/share/bash-completion/completions/vtium-config
/usr/share/fish/vendor_completions.d/vtium-config.fish
/usr/share/zsh/site-functions/_vtium-config
%doc /usr/share/doc/vtium
%license /usr/share/licenses/vtium

%files terminfo
%license /usr/share/licenses/vtium-terminfo
/usr/share/terminfo/x/xterm-vtium
/usr/share/terminfo/v/vtium
