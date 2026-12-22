"""Lists what differs between our build and NV Access's release of the same tag (A11-814).

A difference in a Python module fails the run: the source is the same, so only the binaries (ours are unsigned) and the
build's own generated files should differ. A module is compared by its code, not by its bytes, because a `.pyc` also
holds the build folder and the source's time; a generated COM module is compared by what it defines. Text files are compared without their line endings. Run it with the Python
NVDA is built with, or `.pyc` files cannot be read.
"""

import argparse
import importlib.util
import json
import marshal
import os
import sys
import zipfile

# The build runs this with `-I`, which leaves the script's own folder off the path.
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import generated_modules  # noqa: E402

# `_buildVersion` holds the publisher and the build number, which are ours by intent.
EXPECTED_MODULES = ("library.zip/_buildVersion.pyc",)
TEXT_SUFFIXES = (".py", ".ini", ".txt", ".html", ".css", ".dic", ".json", ".md", ".po", ".dis", ".utb", ".ctb", ".cti", ".uti")
PYC_HEADER_BYTES = 16
# comtypes generates these during the build (`generated_modules.py`); NVDA's 32-bit synth driver host has its own copy.
GENERATED_MODULES = "comInterfaces/"


def read_tree(root):
    """{relative path: bytes}, with each `library.zip` opened into its entries."""
    files = {}
    for folder, _, names in os.walk(root):
        for name in names:
            path = os.path.join(folder, name)
            relative = os.path.relpath(path, root).replace(os.sep, "/")
            if name == "library.zip":
                with zipfile.ZipFile(path) as packed:
                    files.update({f"{relative}/{entry}": packed.read(entry) for entry in packed.namelist()})
            else:
                with open(path, "rb") as handle:
                    files[relative] = handle.read()
    return files


def path_in_archive(path):
    return path.split("library.zip/", 1)[-1]


def is_python(path):
    return path.endswith((".py", ".pyc"))


def code_of(path, data):
    code = marshal.loads(data[PYC_HEADER_BYTES:])
    return generated_modules.definitions(code) if path_in_archive(path).startswith(GENERATED_MODULES) else code


def same(path, ours, theirs):
    if ours == theirs:
        return True
    if path.endswith(".pyc") and ours[:4] == theirs[:4] == importlib.util.MAGIC_NUMBER:
        # Code equality ignores `co_filename`; the header, with the source's time and size, is left out.
        return code_of(path, ours) == code_of(path, theirs)
    if path.lower().endswith(TEXT_SUFFIXES):
        return ours.replace(b"\r\n", b"\n") == theirs.replace(b"\r\n", b"\n")
    return False


def compare(ours, theirs):
    shared = set(ours) & set(theirs)
    return {
        "compared": len(shared),
        "differ": sorted(path for path in shared if not same(path, ours[path], theirs[path])),
        "onlyOurs": sorted(set(ours) - set(theirs)),
        "onlyTheirs": sorted(set(theirs) - set(ours)),
    }


def unexplained_modules(report):
    paths = report["differ"] + report["onlyOurs"] + report["onlyTheirs"]
    # Our add-on is not NV Access's to have.
    return sorted(p for p in paths if is_python(p) and p not in EXPECTED_MODULES and not p.startswith("userConfig/"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("ours")
    parser.add_argument("theirs")
    parser.add_argument("--report", required=True)
    args = parser.parse_args(argv)
    ours, theirs = read_tree(args.ours), read_tree(args.theirs)
    report = compare(ours, theirs)
    report["unexplainedModules"] = unexplained_modules(report)
    with open(args.report, "w", encoding="utf-8", newline="\n") as out:
        json.dump(report, out, indent=2)
    print(json.dumps(report, indent=2))
    if not report["compared"] or report["unexplainedModules"]:
        sys.exit(f"{report['compared']} files compared; unexplained Python modules: {report['unexplainedModules']}")


if __name__ == "__main__":
    main()
