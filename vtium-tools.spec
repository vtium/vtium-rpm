# The small tools of vtium, from their own releases. ci/build-suite reads the
# version from ci/suite.tsv and defines upstream, package_version and
# revision.
%global debug_package %{nil}
%global _build_id_links none
# The first vtium that leaves vtium-clipboard and vticlip to this package.
%global first_vtium 0.1.0~alpha.19
# The command vt has a package of its own, vtium-tools-vt, because another
# program may be called vt. Change this line to bcond_with, or build with
# --without vt_package, to put the command into vtium-tools again. Then
# vtium-tools takes the place of vtium-tools-vt.
%bcond_without vt_package
Name:           vtium-tools
Version:        %{package_version}
%if 0%{?suse_version}
Release:        %{revision}.tw
%else
Release:        %{revision}%{?dist}
%endif
Summary:        Small terminal tools: a markdown reader, ANSI art and copying
# crate-notices.txt shows that every crate is taken under MIT too.
License:        MIT
URL:            https://github.com/vtium/%{name}
Source0:        %{name}-%{upstream}.tar.gz
Source1:        %{name}-%{upstream}-vendor.tar.zst
Source2:        %{name}-%{upstream}-dependencies.tsv
ExclusiveArch:  x86_64
# Python writes the copyright notices of the crates.
BuildRequires:  make gcc cargo >= 1.88 python3 >= 3.11 zstd
# Older packages of vtium hold vtium-clipboard and vticlip.
Conflicts:      vtium < %{first_vtium}
%if %{with vt_package}
# The command comes along with vtium-tools. Where another package holds
# /usr/bin/vt, or brings it in the same step, vtium-tools-vt conflicts with
# that package. dnf and zypper then leave it out and install the rest.
Recommends:     %{name}-vt
%else
Provides:       %{name}-vt = %{version}-%{release}
Obsoletes:      %{name}-vt < %{version}-%{release}
%endif

%description
vtium-tools holds small programs for people who live in a terminal. They work
in any terminal, and look their best in vtium.

"vtium-tools edit" opens a markdown file as a reader, with large headings and
pictures. "vtium-tools art" shows BBS ANSI art, in a view that scrolls or as
text. "vtium-tools copy" copies text from a script or a pipe to the terminal's
clipboard. The older names vtium-clipboard and vticlip still work.

%if %{with vt_package}
%package vt
Summary:        The short command vt for vtium-tools
BuildArch:      noarch
Requires:       %{name} = %{version}-%{release}
# The solvers read this before they choose. Two packages with the same file
# would only fail later, when RPM tests the whole installation. RPM ignores a
# conflict of a package with itself.
Conflicts:      /usr/bin/vt

%description vt
This package adds the short name of vtium-tools, so that "vt edit FILE" does
what "vtium-tools edit FILE" does. The command has a package of its own because
another program may be called vt.
%endif

%prep
%setup -q -n %{name}-%{upstream}
# The archive holds the crates, and in vendor/vtium-notices the program that
# writes their notices. The Makefile looks for both inside the source tree.
tar -xf %{SOURCE1}

%build
export RUSTFLAGS="--remap-path-prefix=$PWD=/usr/src/%{name}-%{upstream}"
make build

%install
make install DESTDIR=%{buildroot} PREFIX=%{_prefix}
# The program holds a crate of vtium's, so vtium's LICENSE and COPYING come
# with it.
install -Dm644 -t %{buildroot}%{_datadir}/licenses/%{name} vendor/vtium-LICENSE vendor/vtium-COPYING
install -Dm644 -t %{buildroot}%{_datadir}/doc/%{name} %{SOURCE2}
%if %{with vt_package}
install -Dm644 -t %{buildroot}%{_datadir}/licenses/%{name}-vt LICENSE
%endif

%check
version=$(sed -n 's/^version = "\([^"]*\)"$/\1/p' Cargo.toml | head -1)
test -n "$version"
for name in vtium-tools vt vtium-clipboard vticlip; do
    test -x %{buildroot}%{_bindir}/$name
done
%{buildroot}%{_bindir}/%{name} --version | grep -Fx "%{name} $version"
grep "^- %{name} [0-9]" %{buildroot}%{_datadir}/licenses/%{name}/crate-notices.txt

%files
%license %{_datadir}/licenses/%{name}
%doc %{_datadir}/doc/%{name}
%{_bindir}/%{name}
%{_bindir}/vtium-clipboard
%{_bindir}/vticlip
%if %{with vt_package}

%files vt
%license %{_datadir}/licenses/%{name}-vt
%endif
%{_bindir}/vt
