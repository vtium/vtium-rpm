# The configuration editor of vtium, from its own releases. ci/build-suite
# reads the version from ci/suite.tsv and defines upstream, package_version
# and revision.
%global debug_package %{nil}
%global _build_id_links none
# The first vtium that leaves vtium-config's files to this package.
%global first_vtium 0.1.0~alpha.19
Name:           vtium-config
Version:        %{package_version}
%if 0%{?suse_version}
Release:        %{revision}.tw
%else
Release:        %{revision}%{?dist}
%endif
Summary:        Configuration editor for the vtium console
# vtium-config is MIT. crate-notices.txt adds the licenses of the crates that
# it links, and the CC BY 2.0 FR of the sample sentences from Tatoeba. The
# built-in font, X.Org's color names and Unicode's tables, which vtium's
# crates hold, add OFL-1.1, MIT-open-group and Unicode-3.0.
License:        MIT AND Apache-2.0 AND BSD-2-Clause AND BSD-3-Clause AND bzip2-1.0.6 AND ISC AND LicenseRef-CC-BY-2.0-FR AND MIT-open-group AND OFL-1.1 AND Unicode-3.0 AND Zlib
URL:            https://github.com/vtium/%{name}
Source0:        %{name}-%{upstream}.tar.gz
Source1:        %{name}-%{upstream}-vendor.tar.zst
Source2:        %{name}-%{upstream}-dependencies.tsv
ExclusiveArch:  x86_64
# Python writes the copyright notices of the crates.
BuildRequires:  make gcc cargo >= 1.88 python3 >= 3.11 zstd
BuildRequires:  pkgconfig(libudev) pkgconfig(xkbcommon)
# vtium-config starts vtium's font helper for its previews, and vtium to check
# a configuration. The two have releases of their own, so the versions need
# not match.
Requires:       vtium >= %{first_vtium}
# Older packages of vtium hold vtium-config's files.
Conflicts:      vtium < %{first_vtium}

%description
vtium-config sets up vtium, a terminal emulator for the Linux console. You
can choose fonts, colors and effects, place terminals on displays, and check
a change before it is installed, in a full-screen editor or with commands.

It runs as "vtium config", "vtium-config" or "vtcfg".

%prep
%setup -q -n %{name}-%{upstream}
# The archive holds the crates, and in vendor/vtium-notices the program that
# writes their notices. The Makefile looks for both inside the source tree.
tar -xf %{SOURCE1}

%build
export RUSTFLAGS="--remap-path-prefix=$PWD=/usr/src/%{name}-%{upstream}"
# The defaults that vtium.spec builds the console with. vtium-config shows
# them, so change them together.
export VTIUM_HWACCEL=on VTIUM_DISPLAY_BUFFERS=3
make build

%install
make install DESTDIR=%{buildroot} PREFIX=%{_prefix}
# The program holds vtium's crates, so vtium's LICENSE and COPYING come with
# it, and the texts that COPYING names for the parts that it holds.
install -Dm644 -t %{buildroot}%{_datadir}/licenses/%{name} LICENSE NOTICES vendor/vtium-LICENSE \
    vendor/vtium-COPYING vendor/vtium-font/data/OFL-1.1.txt vendor/vtium-font-helper/licenses/tiny-skia-LICENSE
install -Dm644 vendor/vtium-script-samples/NOTICE %{buildroot}%{_datadir}/licenses/%{name}/script-samples-NOTICE
install -Dm644 -t %{buildroot}%{_datadir}/doc/%{name} %{SOURCE2}

%check
version=$(sed -n 's/^version = "\([^"]*\)"$/\1/p' Cargo.toml | head -1)
test -n "$version"
%{buildroot}%{_bindir}/%{name} --version | grep -Fx "%{name} $version"
grep "^- %{name} [0-9]" %{buildroot}%{_datadir}/licenses/%{name}/crate-notices.txt

%files
%license %{_datadir}/licenses/%{name}
%doc %{_datadir}/doc/%{name}
%{_bindir}/%{name}
%{_bindir}/vtcfg
%{_mandir}/man1/vtium-config.1*
%{_mandir}/man1/vtcfg.1*
%{_datadir}/bash-completion/completions/vtium-config
%{_datadir}/bash-completion/completions/vtcfg
%if 0%{?suse_version}
# No package of openSUSE that vtium-config needs owns these folders.
%dir %{_datadir}/fish
%dir %{_datadir}/fish/vendor_completions.d
%endif
%{_datadir}/fish/vendor_completions.d/vtium-config.fish
%{_datadir}/fish/vendor_completions.d/vtcfg.fish
%{_datadir}/zsh/site-functions/_vtium-config
