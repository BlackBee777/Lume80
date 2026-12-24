Name:           lume80
Version:        %{lume_version}
Release:        1
Summary:        Live RGB lighting for the NuPhy WH80 keyboard
License:        GPL-3.0-only AND MIT
URL:            https://github.com/BlackBee777/Lume80
BuildArch:      noarch
Requires:       python3 >= 3.12
Requires:       python3-pyside6
Requires:       python3-numpy
Requires:       qt6-qtdeclarative
Requires:       hicolor-icon-theme
Requires:       google-roboto-fonts
Recommends:     pulseaudio-utils
Recommends:     qt6-qtwayland

%description
Typing ripples, a music spectrum, CPU load and per-key colours for the
NuPhy WH80, drawn live by the computer. Never writes to the keyboard's
permanent memory.

%install
%{lume_source}/packaging/install.sh %{buildroot}

%post
%{lua: print((io.open(rpm.expand("%{lume_source}").."/packaging/udev-reload.sh"):read("a")))}

%files
%{_bindir}/lume80
%{_datadir}/lume80
%{_datadir}/applications/lume80.desktop
%{_datadir}/icons/hicolor/256x256/apps/lume80.png
%{_datadir}/metainfo/io.github.blackbee777.Lume80.metainfo.xml
%{_prefix}/lib/udev/rules.d/70-lume80.rules
%license %{_datadir}/licenses/lume80
