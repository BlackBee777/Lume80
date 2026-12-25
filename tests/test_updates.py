"""Обновления: ответ GitHub и установка из учебного репозитория."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lume80 import VERSION
from lume80.updates import CannotUpdate, Release, check_folder, install, number, read_release


def git(folder, *arguments):
    return subprocess.run(
        ["git", "-C", str(folder), "-c", "user.name=t", "-c", "user.email=t@example.com", *arguments],
        check=True, capture_output=True, text=True,
    ).stdout.strip()


class Answer(unittest.TestCase):
    def read(self, **data):
        return read_release(json.dumps(data).encode())

    def test_good_release(self):
        r = self.read(tag_name="v1.20.3", body="### Новое\r\n* быстрее\r\n\r\n---\r\n\r\n### New")
        self.assertEqual((r.version, r.tag, r.notes, r.notes_en), ("1.20.3", "v1.20.3", "Новое\nбыстрее", "New"))
        self.assertTrue(r.page.startswith("https://github.com/BlackBee777/Lume80/releases/tag/v1.20.3"))

    def test_anything_strange_is_refused(self):
        for tag in ("1.2.3", "v1.2", "v1.2.3-rc1", "--upload-pack=x", "v1.2.3;rm", "v1.2.3\n", "", None, 5):
            self.assertIsNone(self.read(tag_name=tag), tag)
        self.assertIsNone(self.read(tag_name="v1.2.3", prerelease=True))
        self.assertIsNone(self.read(tag_name="v1.2.3", draft=True))
        for junk in (b"", b"[]", b"null", b"<html>", b'{"message": "Not Found"}'):
            self.assertIsNone(read_release(junk))

    def test_numbers_are_compared_as_numbers(self):
        self.assertGreater(number("0.10.0"), number("0.9.9"))
        self.assertRegex(VERSION, r"^\d+\.\d+\.\d+$")


class Files(unittest.TestCase):
    def test_release_files_match_the_version(self):
        root = Path(__file__).resolve().parent.parent
        if not (root / "packaging").exists():
            self.skipTest("установленная копия")
        self.assertIn(f"\npkgver={VERSION}\n", (root / "packaging/PKGBUILD").read_text())
        notes = (root / f"docs/releases/{VERSION}.md").read_text()
        release = read_release(json.dumps({"tag_name": f"v{VERSION}", "body": notes}).encode())
        for shown in (release.notes, release.notes_en):
            self.assertTrue(0 < len(shown) < 700, "в окне программы текст обрежется")
            self.assertNotIn("Install", shown)
        self.assertNotRegex(release.notes_en, "[А-Яа-я]")


class Store(unittest.TestCase):
    """Описание для магазинов приложений."""

    root = Path(__file__).resolve().parent.parent

    def setUp(self):
        self.path = self.root / "packaging/io.github.blackbee777.Lume80.metainfo.xml"
        if not self.path.exists():
            self.skipTest("установленная копия")
        self.tree = ElementTree.parse(self.path).getroot()

    def test_belongs_to_the_menu_entry(self):
        self.assertEqual(self.tree.findtext("launchable"), "lume80.desktop")
        self.assertTrue((self.root / "packaging/lume80.desktop").exists())
        self.assertEqual(self.path.name, self.tree.findtext("id") + ".metainfo.xml")

    def test_releases_match_the_version_and_the_notes(self):
        listed = [r.get("version") for r in self.tree.find("releases")]
        self.assertEqual(listed[0], VERSION)
        self.assertEqual(listed, sorted(listed, key=number, reverse=True))
        self.assertEqual(set(listed), {p.stem for p in (self.root / "docs/releases").glob("*.md")})
        for release in self.tree.find("releases"):
            self.assertRegex(release.get("date"), r"^\d{4}-\d\d-\d\d$")
            self.assertTrue(release.findtext("url").endswith("/v" + release.get("version")))

    def test_pictures_exist_and_are_pinned_to_this_release(self):
        start = f"https://raw.githubusercontent.com/BlackBee777/Lume80/v{VERSION}/"
        images = self.tree.findall("screenshots/screenshot/image")
        self.assertEqual(len(images), 6)
        for image in images:
            self.assertTrue(image.text.startswith(start), image.text)
            picture = self.root / image.text[len(start):]
            head = picture.read_bytes()[:24]
            self.assertEqual(head[:8], b"\x89PNG\r\n\x1a\n")
            size = tuple(int.from_bytes(head[i : i + 4], "big") for i in (16, 20))
            self.assertEqual(size, (int(image.get("width")), int(image.get("height"))), picture.name)

    def test_everything_is_said_in_both_languages(self):
        lang = "{http://www.w3.org/XML/1998/namespace}lang"
        for parent in self.tree.iter():
            for tag in ("p", "li", "caption", "summary", "image"):
                found = parent.findall(tag)
                self.assertEqual(len([e for e in found if e.get(lang) == "ru"]), len([e for e in found if e.get(lang) is None]), (parent.tag, tag))

    def test_official_validator_agrees(self):
        tool = shutil.which("appstreamcli")
        if not tool:
            self.skipTest("нет appstreamcli")
        done = subprocess.run([tool, "validate", "--no-net", str(self.path)], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


class Page(unittest.TestCase):
    """Картинки страницы GitHub."""

    def test_rounded_corners_show_the_page_behind(self):
        # Фон страницы бывает белым, чёрным и серым: залитый угол виден хотя бы на одном из них.
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("нет Pillow")
        docs = Path(__file__).resolve().parent.parent / "docs"
        pictures = [*docs.glob("img/*.webp"), *docs.glob("screens/*.png")]
        if not pictures:
            self.skipTest("установленная копия")
        for path in pictures:
            with Image.open(path) as image:
                for frame in {0, min(3, getattr(image, "n_frames", 1) - 1)}:
                    image.seek(frame)
                    alpha = image.convert("RGBA").getchannel("A")
                    w, h = alpha.size
                    corners = [alpha.getpixel(at) for at in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1))]
                    self.assertLess(max(corners), 40, (path.name, frame, corners))


class Install(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.origin, self.copy = Path(d.name) / "origin", Path(d.name) / "my copy"
        self.origin.mkdir()
        git(self.origin, "init", "-q", "-b", "main")
        self.publish("0.1.0")
        git(d.name, "clone", "-q", str(self.origin), str(self.copy))
        self.publish("0.2.0")
        (self.origin / "version").write_text("ещё не выпущено")
        git(self.origin, "commit", "-qam", "после выпуска")

    def publish(self, version):
        (self.origin / "version").write_text(version)
        git(self.origin, "add", "-A")
        git(self.origin, "commit", "-qm", version)
        git(self.origin, "tag", f"v{version}")

    def go(self, version="0.2.0"):
        install(self.copy, Release(version, ""), str(self.origin))

    def test_moves_to_the_release_and_no_further(self):
        self.go()
        self.assertEqual((self.copy / "version").read_text(), "0.2.0")
        self.assertEqual(git(self.copy, "rev-parse", "HEAD"), git(self.origin, "rev-parse", "v0.2.0^{commit}"))
        self.go()  # второй раз ничего не ломает

    def test_shallow_clone_works_too(self):
        shallow = self.copy.parent / "shallow"
        subprocess.run(["git", "clone", "-q", "--depth", "1", "--branch", "v0.1.0", f"file://{self.origin}", shallow],
                       check=True, capture_output=True)
        git(shallow, "checkout", "-qb", "main")
        install(shallow, Release("0.2.0", ""), f"file://{self.origin}")
        self.assertEqual((shallow / "version").read_text(), "0.2.0")

    def test_own_changes_are_never_touched(self):
        (self.copy / "version").write_text("моя правка")
        with self.assertRaisesRegex(CannotUpdate, "правки"):
            self.go()
        self.assertEqual((self.copy / "version").read_text(), "моя правка")

    def test_own_commits_are_never_touched(self):
        (self.copy / "version").write_text("мой коммит")
        git(self.copy, "commit", "-qam", "мой")
        with self.assertRaisesRegex(CannotUpdate, "разошлась"):
            self.go()
        self.assertEqual((self.copy / "version").read_text(), "мой коммит")

    def test_other_branch_missing_release_and_plain_folder(self):
        with self.assertRaisesRegex(CannotUpdate, "интернет"):
            self.go("0.3.0")
        git(self.copy, "checkout", "-qb", "мои-опыты")
        with self.assertRaisesRegex(CannotUpdate, "main"):
            self.go()
        with tempfile.TemporaryDirectory() as plain, self.assertRaisesRegex(CannotUpdate, "страницы выпуска"):
            check_folder(Path(plain))
        inside = self.copy / "sub"
        inside.mkdir()
        with self.assertRaisesRegex(CannotUpdate, "страницы выпуска"):
            check_folder(inside)


if __name__ == "__main__":
    unittest.main()
