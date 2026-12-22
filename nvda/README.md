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

## The artifact

`nvda-<version>-a11ign.zip`, `.zip.sha256`, `.files.sha256` and `compared-with-nvaccess.json`.

- The binaries are unsigned, so there is no `nvda_uiAccess.exe` with UI access.
- **The hash names one build, not the source.** The compiler writes times into the binaries, so building the same commit
  again gives another sha256. Fetch and pin the artifact of one run.
- **The artifact expires after 90 days**, so it has to be fetched before then.

## Source and licence

NVDA is GPL-2.0 (its `copying.txt` is in the build); the source is `nvaccess/nvda` at the commit in `pin.json`.
`guidepup-nvda.ini` is from `guidepup/nvda` release `0.2.1-2026.3.2`.
