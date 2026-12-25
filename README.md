<h1 align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/hero-dark.webp">
  <img src="docs/img/hero-light.webp" width="880" alt="Lume80: RGB lighting for the NuPhy WH80 keyboard on Linux">
</picture>
</h1>

<p align="center">
  <b>Live RGB lighting for the NuPhy WH80 keyboard on Linux.</b><br>
  Typing ripples, a music spectrum, CPU load and a colour of your own for every key, at 60 frames per second.
</p>

<p align="center">
  <a href="#effects"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/nav-en-1-dark.webp"><img src="docs/img/nav-en-1-light.webp" height="42" alt="Effects"></picture></a>
  <a href="#install"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/nav-en-2-dark.webp"><img src="docs/img/nav-en-2-light.webp" height="42" alt="Install"></picture></a>
  <a href="#safety"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/nav-en-3-dark.webp"><img src="docs/img/nav-en-3-light.webp" height="42" alt="Safety"></picture></a>
  <a href="#keyboards"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/nav-en-4-dark.webp"><img src="docs/img/nav-en-4-light.webp" height="42" alt="Keyboards"></picture></a>
  <a href="#faq"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/nav-en-5-dark.webp"><img src="docs/img/nav-en-5-light.webp" height="42" alt="FAQ"></picture></a>
</p>

<p align="center"><a href="README.ru.md">Русский</a></p>

## In short

- **Your computer draws the light, not the firmware.** So the keys can show what built-in effects can't: the spectrum of your music, or the load of every CPU thread.
- **It can't mess up your keyboard's settings.** Lume80 never writes to permanent memory. Close it, and your usual lighting is back in a couple of seconds.
- **The keyboard on screen is the real one.** It shows what is lit right now, front light bar included.

<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/window-en-dark.webp">
  <img src="docs/img/window-en-light.webp" width="880" alt="Lume80 window with a NuPhy WH80 layout, backgrounds, key response and colours">
</picture>
</p>

The interface speaks English and Russian.

## Effects

Pick a background and a key response separately and combine them any way you like.

<table>
  <tr>
    <td width="25%" align="center" valign="top"><img src="docs/img/bg-flow.webp" width="190" alt="Flow"><br><b>Flow</b><br>colours drift slowly</td>
    <td width="25%" align="center" valign="top"><img src="docs/img/bg-rain.webp" width="190" alt="Rain"><br><b>Rain</b><br>drops fall to the space bar</td>
    <td width="25%" align="center" valign="top"><img src="docs/img/bg-snow.webp" width="190" alt="Snow"><br><b>Snow</b><br>snow piles up at the bottom</td>
    <td width="25%" align="center" valign="top"><img src="docs/img/bg-fire.webp" width="190" alt="Fire"><br><b>Fire</b><br>flames rise from the space bar</td>
  </tr>
  <tr>
    <td width="25%" align="center" valign="top"><img src="docs/img/bg-music.webp" width="190" alt="Music"><br><b>Music</b><br>bass left, treble right</td>
    <td width="25%" align="center" valign="top"><img src="docs/img/bg-load.webp" width="190" alt="Load"><br><b>Load</b><br>a column per CPU thread</td>
    <td width="25%" align="center" valign="top"><img src="docs/img/bg-still.webp" width="190" alt="Still"><br><b>Still</b><br>a gradient that doesn't move</td>
    <td width="25%" align="center" valign="top"><img src="docs/img/bg-paint.webp" width="190" alt="Paint"><br><b>Paint</b><br>colour the keys with the mouse</td>
  </tr>
</table>

**Key response.** You can also turn it off, and then only an open Key check reads presses from the keyboard.

<table>
  <tr>
    <td width="33%" align="center" valign="top"><img src="docs/img/re-wave.webp" width="260" alt="Wave"><br><b>Wave</b><br>a ring spreads from the key</td>
    <td width="33%" align="center" valign="top"><img src="docs/img/re-flash.webp" width="260" alt="Flash"><br><b>Flash</b><br>the key lights up and fades</td>
    <td width="33%" align="center" valign="top"><img src="docs/img/re-trace.webp" width="260" alt="Trace"><br><b>Trace</b><br>keys heat up and cool down</td>
  </tr>
  <tr>
    <td width="33%" align="center" valign="top"><img src="docs/img/re-pull.webp" width="260" alt="Magnet"><br><b>Magnet</b><br>the key pulls colours in</td>
    <td width="33%" align="center" valign="top"><img src="docs/img/re-sparks.webp" width="260" alt="Sparks"><br><b>Sparks</b><br>sparks fly from under the key</td>
    <td width="33%" align="center" valign="top"><img src="docs/img/re-boost.webp" width="260" alt="Boost"><br><b>Boost</b><br>the faster you type, the hotter</td>
  </tr>
</table>

Colours: six ready palettes, and you can replace any colour in them.

## Training

The keyboard itself shows you where to press.

- **Typing.** The next key is lit. Four levels, from the home row to text with punctuation, in English and Russian. In Blind mode the keyboard goes dark and flashes only on a mistake.
- **Catch the key.** A reaction game: press the lit key before it goes out. Each one fades faster.
- **Key check.** Press every key in turn and see which ones didn't work.

Typing and the game each have a personal rating with ranks, a best result and a chart of recent runs. They are stored only on your computer.

<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/train-en-dark.webp">
  <img src="docs/img/train-en-light.webp" width="880" alt="Typing practice in Lume80: the next key is lit, a typo flashes red, and a new rank arrives at the end">
</picture>
</p>

## Install

Download the package for your system from the [release page](https://github.com/BlackBee777/Lume80/releases/latest) and install it with one command:

| System | Command in the folder with the file |
|---|---|
| Fedora | `sudo dnf install ./lume80-*.noarch.rpm` |
| Debian 13, Ubuntu 26.04 | `sudo apt install ./lume80_*_all.deb` |
| Arch, CachyOS | `sudo pacman -U lume80-*-any.pkg.tar.zst` |

Plug the WH80 in with a cable, set the connection switch to CBL and open Lume80 from the application menu. The red switch on the drawing turns the light on.

Every package is installed and started on a clean system before a release. With a real keyboard I have tested Fedora 45 with KDE Plasma (Wayland).

No keyboard at hand? Try the demo: `lume80 --demo`.

<details>
<summary>Without a package, from source</summary>
<br>

You need Python 3.12, PySide6 6.8 and numpy or newer, and the `parec` program for the Music background.

```bash
git clone https://github.com/BlackBee777/Lume80.git
cd Lume80
./run.py
```

Allow access to the keyboard once, then plug the cable in again:

```bash
sudo cp packaging/70-lume80.rules /etc/udev/rules.d/
sudo udevadm control --reload
```

This copy can update itself with a button in the window. The menu entry is turned on in the settings.
</details>

## Safety

Lume80 can send only five commands to the keyboard. Everything else is refused before it is sent: reset, calibration, key mapping, writes to permanent memory, firmware.

| Command | What it does | Changes anything? |
|---|---|---|
| `0x03` | reads the firmware version | no |
| `0x05` | reads the lighting settings | no |
| `0x0A` | reads the saved key colours | no |
| `0xDE` | reads what is lit now | no |
| `0xDD` | shows a frame | only working memory, the frame fades by itself |

- **Unknown firmware.** Lume80 won't light it, it only reads and tells you so.
- **Key presses.** Read only from the WH80, for the key response and the key check, and never stored. Training saves only results: speed, accuracy and date.
- **Music.** It listens to what plays in your headphones or speakers, not to the microphone. Nothing is recorded.
- **Network.** Once a day it asks GitHub whether a new version is out and sends nothing about you. You can turn this off in the settings. It never updates by itself, only when you press the button.

The protocol is unofficial and NuPhy has not published it. Use at your own risk.

## Keyboards

| Keyboard | Status |
|---|---|
| NuPhy WH80, firmware 1.22, cable | works, tested |
| NuPhy WH80, firmware 1.23, cable | should work, the protocol is described as the same, but I haven't tested it |
| NuPhy WH80 over the 2.4 GHz dongle or Bluetooth | not yet |
| Air75 HE, Halo65 HE, Field75 HE | maybe, their protocol looks similar; an owner is needed to test |

Do you have one and want to help? [Open an issue](https://github.com/BlackBee777/Lume80/issues) with the model and firmware version.

## FAQ

<details>
<summary>Why is it dim?</summary>
<br>
Lume80's brightness is multiplied by the keyboard's own brightness. Turn that up with the Fn keys.
</details>

<details>
<summary>Can it control the front light bar?</summary>
<br>
No. The firmware keeps the bar to itself and doesn't allow live changes. The drawing shows its real state.
</details>

<details>
<summary>Can I keep NuPhyIO or OpenRGB open?</summary>
<br>
Better not: two programs will fight over one keyboard and the light will flicker.
</details>

<details>
<summary>It says there is no access to the keyboard</summary>
<br>
Plug the cable in again. If that doesn't help, add the access rule as described in the installation from source.
</details>

<details>
<summary>I remapped my keys and the response lights up in the wrong place</summary>
<br>
Lume80 recognises a key by its code. If the code is changed in the keyboard itself, the response starts from the original key's place.
</details>

<details>
<summary>Is there a Windows or macOS version?</summary>
<br>
Not now, keyboard access is written for Linux. On Windows, <a href="https://github.com/The-DarkMatter/nuphy-rgb">nuphy-rgb</a> supports the WH80.
</details>

## For developers

How it works, how to add an effect and how to run the tests: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

## Credits and license

The WH80 protocol was worked out by [nuphy-rgb](https://github.com/The-DarkMatter/nuphy-rgb), which is also the source of the LED map ([MIT](licenses/nuphy-rgb.txt)). Lume80 wouldn't exist without it. The code was written together with [Claude Code](https://claude.com/claude-code).

Lume80 is licensed under [GPL-3.0](LICENSE). It is unofficial: not affiliated with or endorsed by NuPhy. NuPhy and WH80 are names of their respective owner.
