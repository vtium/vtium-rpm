%global upstream 0.1.0-alpha.18
Name:           vtium-terminfo
Version:        0.1.0~alpha.18
%if 0%{?suse_version}
Release:        1.tw
BuildRequires:  ncurses-utils
BuildRequires:  ncurses-devel
%else
Release:        1%{?dist}
BuildRequires:  ncurses
%endif
Summary:        Terminal description for the vtium Linux console
License:        MIT
URL:            https://github.com/vtium/vtium
Source0:        https://github.com/vtium/vtium/releases/download/v%{upstream}/vtium-%{upstream}.tar.gz
BuildArch:      noarch
BuildRequires:  diffutils
BuildRequires:  findutils
BuildRequires:  make

%description
The xterm-vtium terminfo entry and its vtium alias tell applications
which terminal capabilities the console provides. Install this package
on the remote end of an SSH session from vtium.

%prep
%setup -q -n vtium-%{upstream}

%build

%install
make install-terminfo PREFIX=%{_prefix} PKGNAME=%{name} DESTDIR=%{buildroot}

%check
for name in xterm-vtium vtium; do
    infocmp -A %{buildroot}%{_datadir}/terminfo -x "$name" > "$name.dump"
    grep -F 'xterm-vtium|vtium|' "$name.dump"
done
cmp %{buildroot}%{_datadir}/terminfo/x/xterm-vtium %{buildroot}%{_datadir}/terminfo/v/vtium
for file in LICENSE COPYING; do
    cmp "$file" "%{buildroot}%{_datadir}/licenses/%{name}/$file"
done

%files
%license %{_datadir}/licenses/%{name}
%{_datadir}/terminfo/x/xterm-vtium
%{_datadir}/terminfo/v/vtium

%changelog
* Wed Dec 23 2026 Aaron Bockelie <aaron@bockelie.com> - 0.1.0~alpha.18-2
- Show images sent by file and shared memory under SELinux.

* Mon Dec 21 2026 Aaron Bockelie <aaron@bockelie.com> - 0.1.0~alpha.18-1
- Build the terminal entries from Alpha 18.

* Sun Dec 20 2026 Aaron Bockelie <aaron@bockelie.com> - 0.1.0~alpha.17-1
- Package the two terminfo names from the alpha 17 source release.
