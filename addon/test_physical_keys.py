"""The scan codes and flags NVDA's `send` hands to `keybd_event` for a key the add-on presses (A11-1130).

`keyboardHandler.py` and `vkCodes.py` are NVDA's own, copied byte for byte from the tag we build into
`test/fixtures/nvda-<tag>/`; with NVDA_SOURCE_CHECK=1 the copies are compared with the pinned commit. The rest of NVDA
and Windows' answers are stand-ins: the scan codes below are this test's input, not evidence about Windows, which is
`test/physical-keys.mjs`.
"""

import builtins
import enum
import importlib
import json
import os
import sys
import types
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch

from test_nvda_names import add_on_names
from test_plugin import PluginCase

ROOT = Path(__file__).resolve().parent.parent
TAG = add_on_names()[0]
NVDA_SOURCE = ROOT / "test" / "fixtures" / ("nvda-" + TAG)
NVDA_FILES = ("keyboardHandler.py", "vkCodes.py")

SHIFT, CONTROL, INSERT = 0x10, 0x11, 0x2D
# A US layout's answers: virtual key to scan code.
SCAN_CODES = {
    0x09: 15, 0x0D: 28, 0x1B: 1, 0x20: 57, 0x23: 79, 0x24: 71, 0x25: 75, 0x26: 72, 0x27: 77, 0x28: 80, 0x31: 2, 0x41: 30,
    SHIFT: 42, CONTROL: 29, INSERT: 82,
}
CHARACTERS = {"a": (0, 0x41), "1": (0, 0x31)}  # `VkKeyScanEx`: the modifiers a character needs, and its virtual key
LAYOUT = 0x04090409
EXTENDED, UP = 1, 2

# Each key, and what goes down: virtual key, scan code, extended flag. The same go up, in the reverse order.
KEYS = {
    "tab": [(0x09, 15, 0)],
    "shift+tab": [(SHIFT, 42, 0), (0x09, 15, 0)],
    "enter": [(0x0D, 28, 0)],
    "escape": [(0x1B, 1, 0)],
    "space": [(0x20, 57, 0)],
    "upArrow": [(0x26, 72, EXTENDED)],
    "downArrow": [(0x28, 80, EXTENDED)],
    "leftArrow": [(0x25, 75, EXTENDED)],
    "rightArrow": [(0x27, 77, EXTENDED)],
    "home": [(0x24, 71, EXTENDED)],
    "end": [(0x23, 79, EXTENDED)],
    "control+home": [(CONTROL, 29, 0), (0x24, 71, EXTENDED)],
    "a": [(0x41, 30, 0)],
    "1": [(0x31, 2, 0)],
    "NVDA+tab": [(INSERT, 82, EXTENDED), (0x09, 15, 0)],
}


def down_and_up(keys):
    return keys + [(vk, scan, flags | UP) for vk, scan, flags in reversed(keys)]


class AutoPropertyObject:
    """The part of NVDA's `baseObject.AutoPropertyObject` a gesture uses: `_get_x` is read as `x`."""

    def __getattr__(self, name):
        if name.startswith("_get_"):
            raise AttributeError(name)
        return getattr(self, "_get_" + name)()


class InputGesture(AutoPropertyObject):
    def executeScript(self, script):
        script(self)


class NVDAKey(enum.IntFlag):
    CAPS_LOCK = 1
    NUMPAD_INSERT = 2
    EXTENDED_INSERT = 4


def windows_modules(nvda, sent, held):
    """What NVDA's `keyboardHandler` imports, added to the stand-ins: `sent` gets each `keybd_event`, `held` the keys down."""
    module = lambda name, **attrs: types.SimpleNamespace(__name__=name, **attrs)  # noqa: E731
    constants = dict(
        VK_SHIFT=SHIFT, VK_LSHIFT=0xA0, VK_RSHIFT=0xA1, VK_CONTROL=CONTROL, VK_LCONTROL=0xA2, VK_RCONTROL=0xA3,
        VK_MENU=0x12, VK_LMENU=0xA4, VK_RMENU=0xA5, VK_LWIN=0x5B, VK_RWIN=0x5C, VK_CAPITAL=0x14, VK_NUMLOCK=0x90,
        VK_SCROLL=0x91, VK_INSERT=INSERT, VK_DIVIDE=0x6F, VK_MULTIPLY=0x6A, VK_SUBTRACT=0x6D, VK_ADD=0x6B,
    )
    win_user = nvda.modules["winUser"]
    win_user.__dict__.update(
        constants,
        keybd_event=lambda vk, scan, flags, extra: sent.append((vk, scan, int(flags))),
        getKeyState=lambda vk: 32768 if vk in held else 0,
        VkKeyScanEx=lambda char, layout: CHARACTERS[char],
    )
    user32 = nvda.modules["winBindings.user32"]
    user32.MapVirtualKeyEx = lambda vk, kind, layout: SCAN_CODES.get(vk, 0) if (kind, layout) == (0, LAYOUT) else 99
    user32.GetKeyboardLayout = lambda thread: LAYOUT
    win_bindings = nvda.modules["winBindings"]
    win_bindings.kernel32 = module("winBindings.kernel32")
    config_flags = module("config.configFlags", NVDAKey=NVDAKey)
    config = nvda.modules["config"]
    config.configFlags = config_flags
    config.conf["keyboard"] = {"keyboardLayout": "desktop", "NVDAModifierKeys": NVDAKey.EXTENDED_INSERT, "handleInjectedKeys": True}
    nvda.modules["api"].getFocusObject = lambda: types.SimpleNamespace(windowThreadID=1)
    nvda.modules["inputCore"].__dict__.update(InputGesture=InputGesture, registerGestureSource=lambda source, cls: None)
    nvda.modules["inputCore"].manager.isInputHelpActive = False
    names = ("winVersion", "ui", "winInputHook", "tones", "core", "NVDAState")
    return {
        **{name: module(name) for name in names},
        "winBindings.kernel32": win_bindings.kernel32, "config.configFlags": config_flags,
        "keyLabels": module("keyLabels", localizedKeyLabels={}),
        "winKernel": module("winKernel", createEvent=lambda: 1, waitForSingleObject=lambda event, ms: 0),
    }


class PhysicalKeys(PluginCase):
    def setUp(self):
        super().setUp()
        self.sent, self.held = [], set()
        stand_ins = windows_modules(self.nvda, self.sent, self.held)
        self.nvda.modules.update(stand_ins)
        # NVDA installs its translation function as a builtin.
        self._until_the_test_ends(patch.object(builtins, "_", lambda text: text, create=True))
        # Restores `sys.modules` as it was: the stand-ins and NVDA's own modules leave it again.
        self._until_the_test_ends(patch.dict(sys.modules, stand_ins))
        self.keyboard = self._nvdas_keyboard_handler()
        self.win_user = self.nvda.modules["winUser"]
        # What NVDA does with a key it has no script for.
        self.nvda.on_emulate = lambda gesture: gesture.send()

    def _until_the_test_ends(self, patcher):
        patcher.start()
        self.addCleanup(patcher.stop)

    def _nvdas_keyboard_handler(self):
        """NVDA's own, in the place of the stand-in the add-on would else import."""
        for name in ("keyboardHandler", "vkCodes"):
            sys.modules.pop(name, None)
        self._until_the_test_ends(patch.object(sys, "path", [str(NVDA_SOURCE), *sys.path]))
        return importlib.import_module("keyboardHandler")

    def test_each_key_goes_out_with_its_scan_code_and_flags(self):
        for command_id, (key, down) in enumerate(KEYS.items()):
            with self.subTest(key):
                self.sent.clear()
                self.press(key, command_id)
                self.nvda.run_queue()
                self.assertEqual(self.sent, down_and_up(down))
        self.assertEqual(self.queued("error"), [])

    def test_the_gesture_holds_its_scan_code_before_it_is_emulated(self):
        seen = []  # what a script, or a decider, reads of the gesture
        self.nvda.on_emulate = lambda gesture: seen.append(gesture.scanCode)
        self.press("shift+tab", 1)
        self.nvda.run_queue()
        self.assertEqual(seen, [15])

    def test_a_script_that_passes_its_key_on_sends_the_scan_codes_too(self):
        self.nvda.on_emulate = lambda gesture: gesture.executeScript(lambda pressed: pressed.send())
        self.press("shift+tab", 1)
        self.nvda.run_queue()
        self.assertEqual(self.sent, down_and_up(KEYS["shift+tab"]))
        self.assertEqual(self.queued("error"), [])

    def test_a_key_already_held_is_released_with_its_scan_code(self):
        self.held.add(0x09)
        self.press("tab", 1)
        self.nvda.run_queue()
        self.assertEqual(self.sent, [(0x09, 15, UP), *down_and_up(KEYS["tab"])])

    def test_nvdas_keybd_event_is_back_after_send(self):
        original = self.win_user.keybd_event
        self.press("shift+tab", 1)
        self.nvda.run_queue()
        self.assertIs(self.win_user.keybd_event, original)

    def test_nvdas_keybd_event_is_back_after_a_send_that_raises(self):
        def fail(*args):
            raise OSError("no keyboard")

        self.win_user.keybd_event = fail
        self.press("tab", 1)
        self.nvda.run_queue()
        self.assertIs(self.win_user.keybd_event, fail)
        self.assertEqual([(e["where"], e["commandId"]) for e in self.queued("error")], [("command", 1)])

    def test_a_scan_code_already_given_is_left_alone(self):
        gesture = self.keyboard.KeyboardInputGesture({(SHIFT, False)}, 0x09, 7, False)
        self.module.with_physical_keys(gesture).send()
        self.assertEqual(self.sent, down_and_up([(SHIFT, 42, 0), (0x09, 7, 0)]))

    def test_a_key_windows_does_not_know_keeps_scan_code_0(self):
        self.press("f13", 1)
        self.nvda.run_queue()
        self.assertEqual(self.sent, down_and_up([(0x7C, 0, 0)]))

    def test_a_gesture_the_add_on_did_not_press_goes_out_as_nvda_makes_it(self):
        self.keyboard.KeyboardInputGesture.fromName("shift+tab").send()
        self.assertEqual(self.sent, down_and_up([(SHIFT, 0, 0), (0x09, 0, 0)]))

    def test_the_key_keeps_the_names_nvda_finds_its_script_by(self):
        for key in KEYS:
            with self.subTest(key):
                plain = self.keyboard.KeyboardInputGesture.fromName(key)
                physical = self.module.with_physical_keys(self.keyboard.KeyboardInputGesture.fromName(key))
                self.assertEqual(physical.identifiers, plain.identifiers)


class Copies(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("NVDA_SOURCE_CHECK") == "1", "needs the network: set NVDA_SOURCE_CHECK=1")
    def test_the_copies_are_nvdas_own_at_the_pinned_commit(self):
        commit = json.loads((ROOT / "nvda" / "pin.json").read_text(encoding="utf-8"))["source"]["commit"]
        for name in NVDA_FILES:
            with self.subTest(name), urllib.request.urlopen(f"https://raw.githubusercontent.com/nvaccess/nvda/{commit}/source/{name}", timeout=30) as response:
                self.assertEqual((NVDA_SOURCE / name).read_bytes(), response.read())


if __name__ == "__main__":
    unittest.main()
