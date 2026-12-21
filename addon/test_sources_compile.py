"""Every Python file in this repository compiles.

The add-on's own tests arrive with the add-on (A11-794, step 2). Until then this is the one check the Python job in
`ci.yml` runs, and it keeps working after: a file with a syntax error fails here before it reaches NVDA.
"""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIPPED = {"node_modules", ".git", "__pycache__"}


def python_sources(root: Path):
    return sorted(p for p in root.rglob("*.py") if not SKIPPED.intersection(p.relative_to(root).parts))


class SourcesCompile(unittest.TestCase):
    def test_every_python_file_compiles(self):
        sources = python_sources(ROOT)
        self.assertIn(Path(__file__).resolve(), sources)
        for source in sources:
            with self.subTest(source=str(source.relative_to(ROOT))):
                compile(source.read_text(encoding="utf-8"), str(source), "exec")


if __name__ == "__main__":
    unittest.main()
