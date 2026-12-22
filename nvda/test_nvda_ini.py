"""Every key in nvda.ini that differs from guidepup's bundled file, and why. The configuration is evidence (A11-814).

`guidepup-nvda.ini` is `userConfig/nvda.ini` from guidepup's `guidepup-nvda-0.2.1-2026.3.2.zip`, the NVDA that worker
0.26.0 drives. The fleet's settings are that file, plus what the worker and control write over it.
"""

import hashlib
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
# Of `userConfig/nvda.ini` in the zip whose sha256 is 870e6db7d4b81996907f8f84ca6e546c52a72796bbc2273c7c2ed541d4cdc00d.
GUIDEPUP_INI_SHA256 = "87dc407589463095d56b4d5c56202a8a7852f825fefe72fe68ebe1b0f8ab13c8"
ABSENT = None

RELAY = "NVDA Remote is off: our driver is the add-on, not guidepup's relay"
WORKER = "the worker writes it at boot (CAPTURE_SETTINGS, screenreader-worker 0.26.0), so the fleet captures under it"
VIEWER = "control's worker role turns the Speech Viewer off: its focus event is announced into the evidence"
TRUSTED = "e7958b5df4e96eb7e9971e5fc4f66b62e66382741dd94e3b0a226bb8259f2254"

# (section path, key): (guidepup's value, ours, why)
DIFFERENCES = {
    ("remote", "enabled"): ("True", "False", RELAY),
    ("remote.connections", "lastConnected"): ("127.0.0.1:6837,", ABSENT, RELAY),
    ("remote.controlServer", "autoconnect"): ("True", ABSENT, RELAY),
    ("remote.controlServer", "selfHosted"): ("True", ABSENT, RELAY),
    ("remote.controlServer", "connectionMode"): ("0", ABSENT, RELAY),
    ("remote.controlServer", "port"): ("6837", ABSENT, RELAY),
    ("remote.controlServer", "key"): ("guidepup", ABSENT, RELAY),
    ("remote.trustedCertificates", "localhost"): (TRUSTED, ABSENT, RELAY),
    ("remote.trustedCertificates", "127.0.0.1"): (TRUSTED, ABSENT, RELAY),
    ("remote.ui", "confirmDisconnectAsFollower"): ("False", ABSENT, RELAY),
    ("remote.ui", "muteOnLocalControl"): ("False", ABSENT, RELAY),
    ("speech", "reportLanguage"): (ABSENT, "True", WORKER),
    ("speech", "autoLanguageSwitching"): (ABSENT, "True", WORKER),
    ("speech", "reportNotSupportedLanguage"): (ABSENT, "speech", WORKER),
    ("speechViewer", "showSpeechViewerAtStartup"): ("True", "False", VIEWER),
}


def parse(path):
    """NVDA's nested ini as {(dotted section path, key): value}. Refuses a repeated key and a line it cannot read."""
    values, sections = {}, []
    with open(path, encoding="utf-8") as handle:
        for number, line in enumerate(handle.read().splitlines(), 1):
            text = line.strip()
            header = re.fullmatch(r"(\[+)([^\[\]]+)(\]+)", text)
            if header:
                sections = sections[: len(header.group(1)) - 1] + [header.group(2)]
            elif text:
                key, separator, value = text.partition("=")
                where = (".".join(sections), key.strip())
                if not separator or where in values:
                    raise ValueError(f"{path}:{number}: {line!r}")
                values[where] = value.strip()
    return values


class NvdaIni(unittest.TestCase):
    def setUp(self):
        self.ours = parse(os.path.join(HERE, "nvda.ini"))
        self.theirs = parse(os.path.join(HERE, "guidepup-nvda.ini"))

    def test_the_reference_is_guidepups_file_unchanged(self):
        with open(os.path.join(HERE, "guidepup-nvda.ini"), "rb") as handle:
            self.assertEqual(hashlib.sha256(handle.read()).hexdigest(), GUIDEPUP_INI_SHA256)

    def test_every_difference_from_guidepup_is_named_with_its_reason(self):
        differing = {
            where: (self.theirs.get(where), self.ours.get(where))
            for where in set(self.ours) | set(self.theirs)
            if self.ours.get(where) != self.theirs.get(where)
        }
        self.assertEqual(differing, {where: (theirs, ours) for where, (theirs, ours, _) in DIFFERENCES.items()})
        self.assertTrue(all(why for _, _, why in DIFFERENCES.values()))

    def test_remote_holds_nothing_but_off(self):
        remote = {where: value for where, value in self.ours.items() if where[0].split(".")[0] == "remote"}
        self.assertEqual(remote, {("remote", "enabled"): "False"})


if __name__ == "__main__":
    unittest.main()
