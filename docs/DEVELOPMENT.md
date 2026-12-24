# Lume80 for developers

[Русский](DEVELOPMENT.ru.md)

Comments in the code are in Russian.

## Layout

| File | What it does |
|---|---|
| `lume80/protocol.py` | USB frames and the list of allowed commands |
| `lume80/device.py` | finds the keyboard and talks to it |
| `lume80/layout.py` | key positions, LEDs, key codes |
| `lume80/effects.py` | backgrounds and key responses |
| `lume80/engine.py` | 60 frames per second, connection, smooth transitions |
| `lume80/sensors.py` | key presses, sound, CPU load |
| `lume80/trainer.py`, `lume80/progress.py`, `lume80/words.py` | training, rating and words |
| `lume80/app.py`, `lume80/qml/` | the window |
| `lume80/art.py`, `lume80/shaders/` | the keyboard drawing: Python prepares layers, the GPU combines them |
| `lume80/fake.py` | a fake WH80 for tests and the demo |

## Adding an effect

A background is a class with a `draw(scene)` method in `effects.py` that returns key colours from 0 to 1. A response also receives the finished background. Add the class to `BACKGROUNDS` or `RESPONSES` a tile to `Main.qml`, and its name and hint to `lume80/lang/en.json`. The tests check its limits by themselves.

## Texts

Texts in the code are Russian and wrapped in `Lang.t("…")` in QML. The English translation is in `lume80/lang/en.json`; a test tells you if a line is missing there.

## Rules learned the hard way

- Never add flash-writing commands to `ALLOWED`. Live light uses `0xDD` only.
- Add a firmware to `KNOWN_FIRMWARE` only after checking that `0xDD` means the same thing on it.
- Don't paint from Python inside Qt's rendering (`QQuickPaintedItem`): the render thread and the main thread deadlock.
- Reading an `app` property from QML is a Python call. Keep it out of mouse handlers: a gaming mouse sends thousands of moves per second. `Backend._touch` gathers setting changes into 120 updates per second.
- After editing a `.frag` file run `lume80/shaders/build.sh`; it needs the `qt6-qtshadertools` package.

## Tests

No keyboard or screen needed, about 20 seconds:

```bash
python3 tests/run.py
```

On a real WH80: lights it and checks that the saved settings stayed the same:

```bash
python3 tests/hardware.py
```

Window smoothness on a real screen. With `--keyboard` it uses the real keyboard; close Lume80 first:

```bash
python3 tests/smooth.py
```

## README pictures

```bash
python3 tools/readme_art.py
```

Lume80 draws them itself on a virtual KWin screen, so just run the script again after changing the look.

## Releasing

1. Raise `VERSION` in `lume80/__init__.py` and `pkgver` in `packaging/PKGBUILD`.
2. Write `docs/releases/X.Y.Z.md`: Russian first, English after a `---` line. Lume80 shows the Russian part in its update window.
3. Add the release to `packaging/io.github.blackbee777.Lume80.metainfo.xml` and change the tag in the screenshot addresses. App stores read this file; the tests compare it with the version.
4. Push the tag `vX.Y.Z`. GitHub Actions builds the packages, checks them on clean systems and publishes the release.

To build a package yourself: `packaging/build.sh rpm`, `deb` or `arch`.
