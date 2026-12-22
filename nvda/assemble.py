"""Turns `scons dist` into our portable copy, zips it and writes the sha256 of every file and of the zip (A11-814).

A portable copy is what NVDA's own `installer.createPortableCopy` makes: the dist folder, `nvda.exe` copied from
`nvda_noUIAccess.exe`, and `userConfig`. Ours holds our `nvda.ini` and our add-on in that `userConfig`.
"""

import argparse
import hashlib
import os
import shutil
import zipfile

ADDON_NAME = "nvdaSpeechStream"
# Zip's earliest time: the archive's bytes then depend on the files alone, not on when they were written.
ZIP_EPOCH = (1980, 1, 1, 0, 0, 0)


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def files_under(root):
    """Every file below root, as sorted forward-slash relative paths."""
    return sorted(
        os.path.relpath(os.path.join(folder, name), root).replace(os.sep, "/")
        for folder, _, names in os.walk(root)
        for name in names
    )


def build_portable(dist, ini, addon, portable):
    """Copy dist to portable (which must not exist), then add nvda.exe, our nvda.ini and our add-on."""
    shutil.copytree(dist, portable)
    for name in ("userConfig", "systemConfig"):
        shutil.rmtree(os.path.join(portable, name), ignore_errors=True)
    shutil.copyfile(os.path.join(portable, "nvda_noUIAccess.exe"), os.path.join(portable, "nvda.exe"))
    config = os.path.join(portable, "userConfig")
    installed = os.path.join(config, "addons", ADDON_NAME)
    os.makedirs(installed)
    shutil.copyfile(ini, os.path.join(config, "nvda.ini"))
    shutil.copyfile(os.path.join(addon, "manifest.ini"), os.path.join(installed, "manifest.ini"))
    shutil.copytree(
        os.path.join(addon, "globalPlugins"),
        os.path.join(installed, "globalPlugins"),
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "settings.json", "*.jsonl"),
    )


def write_archive(portable, archive):
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as out:
        for relative in files_under(portable):
            info = zipfile.ZipInfo(relative, ZIP_EPOCH)
            info.compress_type = zipfile.ZIP_DEFLATED
            with open(os.path.join(portable, relative), "rb") as handle:
                out.writestr(info, handle.read())


def write_sums(portable, archive):
    """`<name>.files.sha256` and `<name>.zip.sha256` beside the archive, in `sha256sum -c` form."""
    stem = archive[: -len(".zip")]
    with open(stem + ".files.sha256", "w", encoding="utf-8", newline="\n") as out:
        out.writelines(f"{sha256_of(os.path.join(portable, name))}  {name}\n" for name in files_under(portable))
    with open(archive + ".sha256", "w", encoding="utf-8", newline="\n") as out:
        out.write(f"{sha256_of(archive)}  {os.path.basename(archive)}\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for name in ("dist", "ini", "addon", "portable", "archive"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args(argv)
    build_portable(args.dist, args.ini, args.addon, args.portable)
    write_archive(args.portable, args.archive)
    write_sums(args.portable, args.archive)
    with open(args.archive + ".sha256", encoding="utf-8") as handle:
        print(handle.read(), end="")


if __name__ == "__main__":
    main()
