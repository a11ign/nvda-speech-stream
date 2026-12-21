"""Count the guidepup calls in the worker's source at one commit (A11-800, angle 1).

    python3 -I measure/architecture/inventory.py --repo PATH --ref SHA [--write FILE]

Reads the source with `git show`, never the working tree, so the answer belongs to the commit named. Only counts and file
names are printed: no source line leaves this module.
"""

import argparse
import json
import re
import subprocess
import sys

CALL = re.compile(r"\bnvda\.([A-Za-z]+)\(")
COMMAND = re.compile(r"\bkeyboardCommands\.([A-Za-z]+)")
IMPORT = re.compile(r"""(?:from\s+|import\s*\(\s*)["']@guidepup/guidepup["']""")
COMMENT = re.compile(r"^\s*(//|\*|/\*)")


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True, text=True).stdout


def is_test(path):
    return ".test." in path or path.endswith(".spec.ts")


def code_lines(text):
    """Lines that are not comment-only: a call named in a comment is not a call."""
    return [line for line in text.split("\n") if not COMMENT.match(line)]


def inventory(repo, ref):
    sha = git(repo, "rev-parse", ref).strip()
    files = [f for f in git(repo, "ls-tree", "-r", "--name-only", sha, "src").split("\n") if f.endswith(".ts") and not is_test(f)]
    mentions, importers, calls, commands, per_file = [], [], {}, {}, {}
    for path in files:
        text = git(repo, "show", f"{sha}:{path}")
        if re.search("guidepup", text, re.IGNORECASE):
            mentions.append(path)
        if IMPORT.search(text):
            importers.append(path)
        for line in code_lines(text):
            for name in CALL.findall(line):
                calls[name] = calls.get(name, 0) + 1
                per_file[path] = per_file.get(path, 0) + 1
            for name in COMMAND.findall(line):
                commands[name] = commands.get(name, 0) + 1
    return {
        "sha": sha,
        "nonTestTsFiles": len(files),
        "filesNamingGuidepup": len(mentions),
        "filesImportingGuidepup": sorted(importers),
        "nvdaCallTotal": sum(calls.values()),
        "nvdaCallsByMethod": dict(sorted(calls.items(), key=lambda kv: (-kv[1], kv[0]))),
        "nvdaCallsByFile": dict(sorted(per_file.items(), key=lambda kv: (-kv[1], kv[0]))),
        "keyboardCommandsUsed": dict(sorted(commands.items(), key=lambda kv: (-kv[1], kv[0]))),
    }


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--ref", required=True)
    parser.add_argument("--write")
    args = parser.parse_args(argv)
    result = inventory(args.repo, args.ref)
    text = json.dumps(result, indent=2) + "\n"
    if args.write:
        with open(args.write, "w", encoding="utf-8") as handle:
            handle.write(text)
    sys.stdout.write(text)


if __name__ == "__main__":
    main(sys.argv[1:])
