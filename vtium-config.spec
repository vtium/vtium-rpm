Name:           vtium-config
Version:        %{package_version}
%if 0%{?suse_version}
Release:        %{revision}.tw
%else
Release:        %{revision}%{?dist}
%endif
Summary:        Configuration editor for the vtium console
License:        MIT
URL:            https://github.com/vtium/%{name}
Source0:        %{name}-%{upstream}.tar.gz
Source1:        %{name}-%{upstream}-vendor.tar.zst
Source2:        %{name}-%{upstream}-dependencies.tsv
ExclusiveArch:  x86_64
BuildRequires:  make gcc cargo >= 1.88 zstd
BuildRequires:  pkgconfig(libudev) pkgconfig(xkbcommon)
Requires:       vtium >= %{split_version}
%global debug_package %{nil}
%global _build_id_links none

%description
Edit and check the console configuration, font sets and display settings.

%prep
%setup -q -n %{name}-%{upstream}
tar -xf %{SOURCE1}

%build
export RUSTFLAGS="--remap-path-prefix=$PWD=/usr/src/%{name}-%{upstream}"
make build

%install
make install DESTDIR=%{buildroot} PREFIX=%{_prefix}
install -Dm644 -t %{buildroot}%{_licensedir}/%{name} LICENSE NOTICES vendor/vtium-LICENSE vendor/vtium-COPYING
install -Dm644 -t %{buildroot}%{_docdir}/%{name} %{SOURCE2}

%check
test "$(readlink %{buildroot}%{_bindir}/vtcfg)" = vtium-config

%files
%license %{_licensedir}/%{name}
%doc %{_docdir}/%{name}
%{_bindir}/%{name}
%{_bindir}/vtcfg
%{_mandir}/man1/vtium-config.1*
%{_mandir}/man1/vtcfg.1*
%{_datadir}/bash-completion/completions/vtium-config
%{_datadir}/bash-completion/completions/vtcfg
%{_datadir}/fish/vendor_completions.d/vtium-config.fish
%{_datadir}/fish/vendor_completions.d/vtcfg.fish
%{_datadir}/zsh/site-functions/_vtium-config
