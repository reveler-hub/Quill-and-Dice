"""What the double-click download runs (PyInstaller starts here): the same main() as the `quill` command."""

import sys

# Said at once, before the slow part: the first start can take a while (Windows checks every file of a new program),
# and with no sign of life people double-click again. Not in a tab's own copy of the game (--play), whose output
# goes to the browser, and not in the Mac app, which has no window to print to.
if "--play" not in sys.argv[1:] and sys.stdout:
    print("Starting Quill & Dice... The first start can take a minute while your computer checks the new program.",
          flush=True)

# (after the message, since loading the game is the slow part)
from quill.tui.app import main

main()
