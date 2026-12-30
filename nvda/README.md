# Our NVDA (A11-814)

NVDA built by us from NV Access's source, as a portable copy with our configuration and our add-on. It is not published:
`.github/workflows/build-nvda.yml` keeps it as a workflow artifact, and `control` fetches it and pins it by hash.
This project is not affiliated with NV Access.

| file | what it holds |
|---|---|
| `pin.json` | the tag and the commit that are built, the Python and uv versions, and NV Access's installer and its sha256 for the cross-check |
| `nvda.ini` | the configuration the copy runs with. **Reviewed, because the configuration is evidence** |
| `guidepup-nvda.ini` | guidepup's bundled file, unchanged, for `test_nvda_ini.py`, which names every key `nvda.ini` differs on and why |
| `assemble.py` | `dist` to portable copy, archive, and the sha256 of every file and of the archive |
| `compare.py` | what differs from NV Access's release; a differing Python module fails the build |
| `generated_modules.py` | how the COM modules generated during the build are compared: by what they define (below) |

## When it is built

A pull request that changes `nvda/` or `build-nvda.yml` builds it from `ci.yml`, and `gate` requires the build to pass.
A change to the add-on, the client or the smoke test's files builds it too, without holding the merge. The merge queue
does not build again.

### A trial build

A push to a `trial/` branch builds it, so nobody has to start a run by hand.

1. Cut the branch from a `main` that holds this trigger, or merge `main` into it: GitHub reads the workflow from the
   pushed commit, so an older branch starts nothing.
2. Push `trial/<ticket>-<what>`. The push starts one `build-nvda` run:
   `gh run list --workflow build-nvda.yml --branch <branch> --event push --commit <sha>`.
3. Wait on the run (a ticket worker declares it as a `ciRun` wait), and take the artifact from that run once it has
   passed: a run that failed its cross-check or smoke test keeps one too.
4. A second push to the same branch, or a run started by hand on it, cancels the run in flight and starts another.
5. Never merge the branch, and never open a pull request from it. Delete it at the end. Deleting it does not stop a run
   in flight.

## The artifact

`nvda-<version>-a11ign.zip`, `.zip.sha256`, `.files.sha256` and `compared-with-nvaccess.json`.

- The binaries are unsigned, so there is no `nvda_uiAccess.exe` with UI access.
- **The hash names one build, not the source.** The compiler writes times into the binaries, so building the same commit
  again gives another sha256. Fetch and pin the artifact of one run.
- **The artifact expires after 90 days**, so it has to be fetched before then.

## The generated COM modules

The `comInterfaces` modules are written by comtypes 1.4.16 during the build, from the type libraries on the build machine.
In the first run, 20 of them differed from NV Access's (both copies, x64 and the 32-bit synth driver host). From their
bytes:

- **Order of the definitions, all 20.** comtypes generates from Python sets (`codegenerator.py`: `items = set(tdescs)`,
  `self.names`, `symbols`), so the order of classes, constants, imported names and `__all__` changes from run to run.
- **Type library file times**, in the modules made from Windows' own libraries (`oleacc.dll`, `sapi.dll`,
  `UIAutomationCore.dll`, ...): the runner image's files are dated differently from NV Access's machine's.
  `stdole2.tlb` had the same time.
- **Paths**, for the three libraries built from source (`ia2.tlb`, `ISimpleDOMNode.tlb`, `AcrobatAccess.tlb`): the
  checkout folder.
- **Versions: no difference.** comtypes is 1.4.16 in both, and the definitions, which hold each type library's version,
  are equal.

So these modules are not excused: each is compared as the set of its top-level statements, with two things left out:
the time in `_check_version(version, time)` and the folder in `typelib_path = ...`. Any other number or path must match. A changed, added
or missing definition, or a method in another order, fails the build.

## Source and licence

NVDA is GPL-2.0 (its `copying.txt` is in the build); the source is `nvaccess/nvda` at the commit in `pin.json`.
`guidepup-nvda.ini` is from `guidepup/nvda` release `0.2.1-2026.3.2`.
