"""Lists what differs between our build and NV Access's release of the same tag (A11-814).

A difference in a Python module fails the run: the source is the same, so only the binaries (ours are unsigned) and the
build's own generated files should differ. A module is compared by its code, not by its bytes, because a `.pyc` also
holds the build folder and the source's time; in the generated COM modules, the type library's path and time are left
out too. Text files are compared without their line endings. Run it with the Python
NVDA is built with, or `.pyc` files cannot be read.
"""

import argparse
import importlib.util
import json
import marshal
import ntpath
import os
import sys
import types
import zipfile

# `_buildVersion` holds the publisher and the build number, which are ours by intent.
EXPECTED_MODULES = ("library.zip/_buildVersion.pyc",)
TEXT_SUFFIXES = (".py", ".ini", ".txt", ".html", ".css", ".dic", ".json", ".md", ".po", ".dis", ".utb", ".ctb", ".cti", ".uti")
PYC_HEADER_BYTES = 16
# comtypes generates these during the build, and writes into each the type library's path and time on the build machine.
GENERATED_MODULES = "library.zip/comInterfaces/"
TYPE_LIBRARY_SUFFIXES = (".tlb", ".dll", ".olb", ".exe")
# A float this large in a generated module is a file time (2001 or later), not an interface's constant.
EARLIEST_FILE_TIME = 1e9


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


def is_python(path):
    return path.endswith((".py", ".pyc"))


def without_build_machine(value):
    """A generated module's constant with the type library's time zeroed and its path cut to the file name."""
    if isinstance(value, types.CodeType):
        # The line table holds columns, which move with the length of the path and the time.
        return value.replace(co_consts=without_build_machine(value.co_consts), co_linetable=b"")
    if isinstance(value, tuple):
        return tuple(without_build_machine(item) for item in value)
    if isinstance(value, float) and value >= EARLIEST_FILE_TIME:
        return 0.0
    if isinstance(value, str) and ntpath.isabs(value) and value.lower().endswith(TYPE_LIBRARY_SUFFIXES):
        return ntpath.basename(value)
    return value


def code_of(path, data):
    code = marshal.loads(data[PYC_HEADER_BYTES:])
    return without_build_machine(code) if path.startswith(GENERATED_MODULES) else code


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
