import hashlib
import os
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import assemble  # noqa: E402


def write(root, relative, text):
    path = os.path.join(root, relative)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


class Assemble(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = folder.name
        for relative, text in (
            ("dist/nvda_noUIAccess.exe", "no ui access"),
            ("dist/library.zip", "modules"),
            ("dist/userConfig/leftover.ini", "the build machine's"),
            ("addon/manifest.ini", "name = nvdaSpeechStream"),
            ("addon/globalPlugins/nvdaSpeechStream/__init__.py", "# plugin"),
            ("addon/globalPlugins/nvdaSpeechStream/settings.json", "{}"),
            ("addon/globalPlugins/nvdaSpeechStream/__pycache__/x.pyc", "cache"),
            ("addon/test_plugin.py", "# a test"),
            ("ours.ini", "schemaVersion = 22"),
        ):
            write(self.root, relative, text)

    def run_assemble(self, name):
        path = lambda relative: os.path.join(self.root, relative)
        args = ["--dist", path("dist"), "--ini", path("ours.ini"), "--addon", path("addon")]
        assemble.main(args + ["--portable", path(name), "--archive", path(name + ".zip")])
        return path(name), path(name + ".zip")

    def test_the_portable_copy_holds_dist_nvda_exe_our_config_and_our_addon_only(self):
        portable, _ = self.run_assemble("portable")
        plugin = "userConfig/addons/nvdaSpeechStream/"
        self.assertEqual(assemble.files_under(portable), sorted([
            "library.zip", "nvda.exe", "nvda_noUIAccess.exe", "userConfig/nvda.ini",
            plugin + "manifest.ini", plugin + "globalPlugins/nvdaSpeechStream/__init__.py",
        ]))
        with open(os.path.join(portable, "nvda.exe"), encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "no ui access")

    def test_every_file_and_the_archive_have_their_sha256(self):
        portable, archive = self.run_assemble("portable")
        with open(archive[:-4] + ".files.sha256", encoding="utf-8") as handle:
            sums = dict(reversed(line.split("  ", 1)) for line in handle.read().splitlines())
        with zipfile.ZipFile(archive) as packed:
            self.assertEqual(sorted(sums), sorted(packed.namelist()))
            for name in packed.namelist():
                self.assertEqual(sums[name], hashlib.sha256(packed.read(name)).hexdigest())
        with open(archive + ".sha256", encoding="utf-8") as handle:
            self.assertEqual(handle.read(), f"{assemble.sha256_of(archive)}  portable.zip\n")

    def test_the_same_files_give_the_same_archive_whenever_they_were_written(self):
        _, first = self.run_assemble("first")
        os.utime(os.path.join(self.root, "dist/library.zip"), (2_000_000_000, 2_000_000_000))
        _, second = self.run_assemble("second")
        self.assertEqual(assemble.sha256_of(first), assemble.sha256_of(second))


if __name__ == "__main__":
    unittest.main()
