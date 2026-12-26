Name:           vtium-tools
Version:        %{package_version}
%if 0%{?suse_version}
Release:        %{revision}.tw
%else
Release:        %{revision}%{?dist}
%endif
Summary:        Command-line tools for vtium
License:        MIT
URL:            https://github.com/vtium/%{name}
Source0:        %{name}-%{upstream}.tar.gz
Source1:        %{name}-%{upstream}-vendor.tar.zst
Source2:        %{name}-%{upstream}-dependencies.tsv
ExclusiveArch:  x86_64
BuildRequires:  make gcc cargo >= 1.88 zstd
# Alpha 18 owns both clipboard commands.
Conflicts:      vtium < %{split_version}
%bcond_without vt
%if %{with vt}
# An installed provider of the short name satisfies this recommendation.
Recommends:     (vtium-tools-vt or /usr/bin/vt)
%endif
%global debug_package %{nil}
%global _build_id_links none

%description
Copy text and run the other vtium tools. The clipboard commands
vtium-clipboard and vticlip also work under their old names.

%if %{with vt}
%package vt
Summary:        The vt command for vtium-tools
Requires:       %{name} = %{version}-%{release}

%description vt
Run vtium-tools by its short name, vt.
%endif

%prep
%setup -q -n %{name}-%{upstream}
tar -xf %{SOURCE1}

%build
export RUSTFLAGS="--remap-path-prefix=$PWD=/usr/src/%{name}-%{upstream}"
make build

%install
make install DESTDIR=%{buildroot} PREFIX=%{_prefix}
install -Dm644 -t %{buildroot}%{_licensedir}/%{name} vendor/vtium-LICENSE vendor/vtium-COPYING
install -Dm644 -t %{buildroot}%{_docdir}/%{name} %{SOURCE2}
%if %{without vt}
unlink %{buildroot}%{_bindir}/vt
%endif

%check
test "$(readlink %{buildroot}%{_bindir}/vticlip)" = vtium-tools
test "$(readlink %{buildroot}%{_bindir}/vtium-clipboard)" = vtium-tools
%if %{with vt}
test "$(readlink %{buildroot}%{_bindir}/vt)" = vtium-tools
%endif

%files
%license %{_licensedir}/%{name}
%doc %{_docdir}/%{name}
%{_bindir}/%{name}
%{_bindir}/vtium-clipboard
%{_bindir}/vticlip

%if %{with vt}
%files vt
%{_bindir}/vt
%endif
