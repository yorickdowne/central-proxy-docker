#!/usr/bin/env python3
# Run with: python3 disk-monitor/app/test_disk_monitor.py (needs prometheus-client installed)
import importlib.util
import pathlib

_spec = importlib.util.spec_from_file_location(
    "disk_monitor", pathlib.Path(__file__).with_name("disk-monitor.py")
)
assert _spec and _spec.loader
dm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dm)

# Real ioping 1.3 output: a fast run in microseconds and k iops
FAST = """--- /dev/sda (block device 722.9 MiB) ioping statistics ---
4 requests completed in 1.27 ms, 16 KiB read, 3.15 k iops, 12.3 MiB/s
generated 5 requests in 800.5 ms, 20 KiB, 6 iops, 25.0 KiB/s
min/avg/max/mdev = 290.1 us / 317.0 us / 342.6 us / 21.5 us
"""
# A slow run: milliseconds mixed with microseconds, and IOPS without a prefix
SLOW = """--- /dev/sdc (block device 1 TiB) ioping statistics ---
2 requests completed in 10.4 ms, 64 MiB read, 192 iops, 6.00 GiB/s
generated 3 requests in 405.2 ms, 96 MiB, 7 iops, 236.9 MiB/s
min/avg/max/mdev = 5.09 ms / 5.21 ms / 5.32 ms / 115.3 us
"""

assert dm.parse_ioping(FAST) == ([290.1, 317.0, 342.6, 21.5], 3150.0)
latencies, iops = dm.parse_ioping(SLOW)
assert [round(v, 1) for v in latencies] == [5090.0, 5210.0, 5320.0, 115.3]
assert iops == 192.0
try:
    dm.parse_ioping("ioping: no destination specified")
    raise AssertionError("expected ValueError")
except ValueError:
    pass
print("ok")
