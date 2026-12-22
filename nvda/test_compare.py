import importlib.util
import json
import marshal
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import compare  # noqa: E402


def pyc(source, filename, stamp=b"\0" * 12):
    return importlib.util.MAGIC_NUMBER + stamp + marshal.dumps(compile(source, filename, "exec"))


def com_module(classes, path="C:\\x\\ia2.tlb", mtime=1795000000.5, methods=("first", "second"), version="1.4.16", value=1):
    """The shape of a module comtypes generates: imports, one statement per definition, `__all__` and a version check."""
    lines = [f"from comtypes import {', '.join(reversed(classes) if classes[0] > classes[-1] else classes)}"]
    for name in classes:
        lines += [f"class {name}:", f"    _methods_ = {list(methods)!r}", f"{name}_value = {value}"]
    lines += [f"typelib_path = {path!r}", f"_check_version({version!r}, {mtime!r})", f"__all__ = {classes!r}"]
    return "\n".join(lines) + "\n"


class Compare(unittest.TestCase):
    def tree(self, loose, modules):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for name, data in loose.items():
            with open(os.path.join(folder.name, name), "wb") as handle:
                handle.write(data)
        with zipfile.ZipFile(os.path.join(folder.name, "library.zip"), "w") as packed:
            for name, data in modules.items():
                packed.writestr(name, data)
        return folder.name

    def run_compare(self, ours, theirs):
        report = os.path.join(ours, "..", os.path.basename(ours) + ".report.json")
        code = None
        try:
            compare.main([ours, theirs, "--report", report])
        except SystemExit as stopped:
            code = str(stopped)
        with open(report, encoding="utf-8") as handle:
            result = json.load(handle)
        os.remove(report)
        return code, result

    def test_another_build_folder_source_time_and_line_ending_are_not_differences(self):
        source = "def f():\n    return 1\n"
        ours = self.tree({"copying.txt": b"a\r\nb\r\n"}, {"api.pyc": pyc(source, "C:/ours/api.py")})
        theirs = self.tree({"copying.txt": b"a\nb\n"}, {"api.pyc": pyc(source, "D:/theirs/api.py", b"\1" * 12)})
        code, report = self.run_compare(ours, theirs)
        self.assertIsNone(code)
        self.assertEqual((report["compared"], report["differ"]), (2, []))

    def generated(self, ours_source, theirs_source):
        """The exit message of a run over one generated module built twice, or None when they are the same."""
        name = "comInterfaces/_ia2.pyc"
        ours = self.tree({}, {name: pyc(ours_source, "a.py")})
        theirs = self.tree({}, {name: pyc(theirs_source, "b.py")})
        return self.run_compare(ours, theirs)[0]

    def test_a_generated_module_may_differ_in_statement_order_and_the_build_machines_path_and_time(self):
        ours = com_module(["IA", "IB"], "D:\\a\\ours\\ia2.tlb", 1795000000.5)
        theirs = com_module(["IB", "IA"], "C:\\nv\\ia2.tlb", 1790000000.25)
        self.assertIsNone(self.generated(ours, theirs))

    def test_a_generated_module_may_not_differ_in_what_it_defines(self):
        ours = com_module(["IA", "IB"])
        for theirs in (
            com_module(["IA", "IB"], methods=("second", "first")),  # the order of methods is the binary layout
            com_module(["IA", "IB"], version="1.4.99"),
            com_module(["IA", "IB"], value=2),
            com_module(["IA"]),
        ):
            self.assertIn("unexplained", self.generated(ours, theirs))

    def test_a_generated_module_may_not_differ_in_any_other_large_number_or_library_path(self):
        ours = com_module(["IA"])
        for extra, other in (
            ("LIMIT = 1000000000.0", "LIMIT = 1000000001.0"),
            ("class C:\n    top = 1795000000.5", "class C:\n    top = 1790000000.25"),
            ("server = 'C:\\\\a\\\\x.dll'", "server = 'C:\\\\b\\\\x.dll'"),
        ):
            self.assertIn("unexplained", str(self.generated(ours + extra, ours + other)), (extra, other))

    def test_a_generated_module_may_not_differ_where_only_names_or_order_inside_a_statement_change(self):
        for ours, theirs in (
            ("from m import a as b, c as d", "from m import a as d, c as b"),
            ("from . import x", "from .. import x"),
            ("__all__ = ['A', 'B']", "__all__ = ['A', 'C']"),
            ("def f(self, a, b): pass", "def f(self, b, a): pass"),
            ("def f(a): pass", "def f(*a): pass"),
            ("if T:\n    A = 1\nB = 2", "if T:\n    B = 2\nA = 1"),
        ):
            self.assertIn("unexplained", self.generated(ours, theirs), (ours, theirs))

    def test_a_generated_modules_if_block_may_stand_elsewhere_and_import_names_in_any_order(self):
        block = "if T:\n    from m import h\n"
        ours = block + "A = 1\nfrom n import x, y\n__all__ = ['A', 'x']"
        theirs = "A = 1\n" + block + "from n import y, x\n__all__ = ['x', 'A']"
        self.assertIsNone(self.generated(ours, theirs))

    def test_a_module_outside_the_generated_ones_may_not_differ_in_a_time(self):
        ours = self.tree({}, {"api.pyc": pyc("x = 1795000000.5", "a.py")})
        theirs = self.tree({}, {"api.pyc": pyc("x = 1790000000.25", "a.py")})
        self.assertIn("unexplained", self.run_compare(ours, theirs)[0])

    def test_a_binary_may_differ_and_is_listed(self):
        ours = self.tree({"nvda.exe": b"unsigned"}, {})
        theirs = self.tree({"nvda.exe": b"signed"}, {})
        code, report = self.run_compare(ours, theirs)
        self.assertIsNone(code)
        self.assertEqual(report["differ"], ["nvda.exe"])

    def test_a_module_whose_code_differs_or_is_missing_fails_the_run(self):
        ours = self.tree({}, {"api.pyc": pyc("x = 1", "api.py")})
        theirs = self.tree({}, {"api.pyc": pyc("x = 2", "api.py"), "gone.pyc": pyc("y = 1", "gone.py")})
        code, report = self.run_compare(ours, theirs)
        self.assertIn("unexplained", code)
        self.assertEqual(report["unexplainedModules"], ["library.zip/api.pyc", "library.zip/gone.pyc"])

    def test_the_build_version_is_ours_by_intent(self):
        ours = self.tree({}, {"_buildVersion.pyc": pyc("publisher = 'a11ign'", "v.py")})
        theirs = self.tree({}, {"_buildVersion.pyc": pyc("publisher = 'NV Access'", "v.py")})
        code, report = self.run_compare(ours, theirs)
        self.assertIsNone(code)
        self.assertEqual(report["differ"], ["library.zip/_buildVersion.pyc"])

    def test_it_runs_as_the_build_runs_it_isolated_from_the_scripts_folder(self):
        ours = self.tree({"a.bin": b"1"}, {})
        report = os.path.join(ours, "report.json")
        script = os.path.join(HERE, "compare.py")
        run = subprocess.run([sys.executable, "-I", script, ours, ours, "--report", report], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_nothing_in_common_fails_the_run(self):
        ours = self.tree({"a.bin": b"1"}, {})
        theirs = tempfile.TemporaryDirectory()
        self.addCleanup(theirs.cleanup)
        code, _ = self.run_compare(ours, theirs.name)
        self.assertIn("0 files compared", code)


if __name__ == "__main__":
    unittest.main()
