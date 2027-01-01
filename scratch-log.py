"""SCRATCH (A11-1257): logs the foreground window's class and hung state as the add-on takes the focus."""
import sys
from pathlib import Path

path = Path(sys.argv[1])
source = path.read_text(encoding="utf-8")
anchor = '        obj = self._guard("focus", lambda: api.getDesktopObject().objectWithFocus())\n'
assert source.count(anchor) == 1, "the place to log at was not found"
probe = '''        import winUser
        window = winUser.getForegroundWindow()
        log.info(f"nvdaSpeechStream: scratch: taking the focus, class {winUser.getClassName(window)!r} hung {winUser.isHungAppWindow(window)} ({reason})")
'''
path.write_text(source.replace(anchor, probe + anchor), encoding="utf-8")
