"""Temporary idle-sleep request during a bounded local test; no power-plan changes."""
import ctypes
from pathlib import Path
import sys
import time

stop=Path(sys.argv[1])
deadline=time.monotonic()+1800
kernel=ctypes.windll.kernel32
if not kernel.SetThreadExecutionState(0x80000001):raise OSError('Cannot request ES_SYSTEM_REQUIRED')
try:
    while time.monotonic()<deadline and not stop.exists():time.sleep(1)
finally:kernel.SetThreadExecutionState(0x80000000)
