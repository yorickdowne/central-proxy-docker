#!/usr/bin/env python3

import argparse
import logging
import os
import re
import stat
import subprocess
import time

from prometheus_client import Gauge, start_http_server

logging.basicConfig(
    level=logging.INFO, format="[%(asctime)s] %(levelname)s: %(message)s"
)
logger = logging.getLogger("disk-monitor")

# Define Prometheus metrics with 'device' label
latency_min = Gauge(
    "ioping_latency_min_us", "Minimum latency in microseconds", ["device"]
)
latency_avg = Gauge(
    "ioping_latency_avg_us", "Average latency in microseconds", ["device"]
)
latency_max = Gauge(
    "ioping_latency_max_us", "Maximum latency in microseconds", ["device"]
)
latency_mdev = Gauge(
    "ioping_latency_mdev_us", "Latency standard deviation in microseconds", ["device"]
)

iops_active = Gauge("ioping_iops_active", "Active IOPS during measurement", ["device"])

exporter_status = Gauge(
    "ioping_exporter_status", "Status of the ioping exporter", ["device"]
)

# ioping picks the unit per value, e.g. "290.1 us" or "5.09 ms"
TIME_TO_US = {"ns": 0.001, "us": 1, "ms": 1000, "s": 1_000_000, "min": 60_000_000}
IOPS_PREFIX = {None: 1, "k": 1000, "M": 1_000_000, "G": 1_000_000_000}

# The host's root filesystem, mounted read-only by disk-monitor.yml
HOST_ROOT = "/rootfs"


def resolve_device(target: str) -> str:
    """Block device to probe: target itself if it is one, else the device that holds
    the host path target, found via its major:minor in /sys/dev/block."""
    if target.startswith("/dev/"):
        if not stat.S_ISBLK(os.stat(target).st_mode):
            raise ValueError(f"{target} is not a block device")
        return target
    st_dev = os.stat(HOST_ROOT + target).st_dev
    major, minor = os.major(st_dev), os.minor(st_dev)
    try:
        with open(f"/sys/dev/block/{major}:{minor}/uevent") as f:
            name = re.search(r"^DEVNAME=(.+)$", f.read(), re.MULTILINE)
    except FileNotFoundError:
        name = None
    if not name:
        # e.g. btrfs, ZFS or overlay, which report a device number without a block device
        raise ValueError(
            f"No block device for {target} ({major}:{minor}). Set DISK_MONITOR_PATH to a /dev/ device"
        )
    return "/dev/" + name.group(1)


def parse_ioping(output: str) -> tuple[list[float], float]:
    """Return ([min, avg, max, mdev] latency in microseconds, IOPS) from ioping's summary."""
    match_latency = re.search(r"^min/avg/max/mdev = (.+)$", output, re.MULTILINE)
    if not match_latency:
        raise ValueError("No latency summary in ioping output")
    latencies = []
    for value in match_latency.group(1).split(" / "):
        number, unit = value.split()
        latencies.append(float(number) * TIME_TO_US[unit])

    match_iops = re.search(
        r"requests completed in [^,]+, [^,]+, ([\d.]+) (?:([kMG]) )?iops", output
    )
    if not match_iops:
        raise ValueError("No IOPS in ioping output")
    iops = float(match_iops.group(1)) * IOPS_PREFIX[match_iops.group(2)]
    return latencies, iops


def run_ioping(device: str, count: int) -> None:
    try:
        logger.info(f"Running ioping on {device} with {count} requests")
        exporter_status.labels(device=device).set(1)  # running

        cmd = ["ioping", "-D", "-c", str(count), device]
        output = subprocess.check_output(cmd, stderr=subprocess.STDOUT).decode("utf-8")
        logger.debug(f"Raw ioping output:\n{output}")

        latencies, iops = parse_ioping(output)
        for gauge, value in zip(
            (latency_min, latency_avg, latency_max, latency_mdev), latencies
        ):
            gauge.labels(device=device).set(value)
        iops_active.labels(device=device).set(iops)
        logger.info(
            "Latency (us): min=%.1f avg=%.1f max=%.1f mdev=%.1f, IOPS: %.0f",
            *latencies,
            iops,
        )

        exporter_status.labels(device=device).set(2)  # success

    except subprocess.CalledProcessError as e:
        logger.error(f"ioping failed on {device}: {e.output.decode().strip()}")
        exporter_status.labels(device=device).set(3)
    except Exception:
        logger.exception(f"Unexpected error while running ioping on {device}")
        exporter_status.labels(device=device).set(3)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ioping Prometheus exporter")
    parser.add_argument(
        "--interval-seconds",
        type=int,
        default=60,
        help="Interval between ioping runs in seconds",
    )
    parser.add_argument(
        "--count", type=int, default=30, help="Number of ioping requests per run"
    )
    args = parser.parse_args()

    target = os.getenv("DISK_MONITOR_PATH") or "/var/lib/docker"
    device = resolve_device(target)
    logger.info(
        f"Starting ioping exporter on {device} (for {target}), interval {args.interval_seconds}s"
    )

    start_http_server(8000)

    while True:
        run_ioping(device, args.count)
        time.sleep(args.interval_seconds)
        exporter_status.labels(device=device).set(0)
