"""Every NVDA name the add-on uses exists in NVDA's source.

Two checks. The first always runs: every NVDA module the add-on imports is in NVDA_NAMES. The second reads NVDA's source at
the tag the add-on was tested against; it needs the network, so it runs only with NVDA_SOURCE_CHECK=1 (the acceptance block sets it).
"""

import ast
import json
import os
import re
import sys
import unittest
import urllib.request
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent / "globalPlugins" / "nvdaSpeechStream"
sys.path.insert(0, str(PACKAGE.parent))


def add_on_names():
    """(NVDA_TAG, NVDA_NAMES, the NVDA modules imported), read from the file without importing it."""
    tree = ast.parse((PACKAGE / "__init__.py").read_text(encoding="utf-8"))
    values = {}
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and node.targets[0].id in ("NVDA_TAG", "NVDA_NAMES"):
            values[node.targets[0].id] = ast.literal_eval(node.value)
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            imported.add(node.module)
    return values["NVDA_TAG"], values["NVDA_NAMES"], imported


STANDARD = {"collections", "contextlib", "ntpath", "os", "threading", "time", "weakref"}


class Names(unittest.TestCase):
    def test_the_names_are_checked_at_the_tag_we_build(self):
        tag, _, _ = add_on_names()
        pin = json.loads((PACKAGE.parent.parent.parent / "nvda" / "pin.json").read_text(encoding="utf-8"))
        self.assertEqual(tag, pin["source"]["tag"])

    def test_every_nvda_module_the_add_on_imports_is_listed_with_its_names(self):
        _, names, imported = add_on_names()
        listed = {path[:-3].replace("/", ".") for path in names} | {path.split("/")[0].removesuffix(".py") for path in names}
        used = {module for module in imported if module not in STANDARD}
        self.assertEqual(used - listed, set(), "an NVDA module is imported but not in NVDA_NAMES")

    @unittest.skipUnless(os.environ.get("NVDA_SOURCE_CHECK") == "1", "needs the network: set NVDA_SOURCE_CHECK=1")
    def test_every_name_is_defined_in_nvdas_source_at_the_tested_tag(self):
        tag, names, _ = add_on_names()
        for path, wanted in names.items():
            url = f"https://raw.githubusercontent.com/nvaccess/nvda/{tag}/source/{path}"
            with urllib.request.urlopen(url, timeout=30) as response:
                source = response.read().decode("utf-8")
            for name in wanted:
                with self.subTest(path=path, name=name):
                    self.assertRegex(source, rf"(^|\n)\s*(def |class )?{re.escape(name)}\b", f"{name} not found in {path} at {tag}")


if __name__ == "__main__":
    unittest.main()
