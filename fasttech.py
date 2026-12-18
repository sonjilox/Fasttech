#!/usr/bin/env python3
"""Show Linux system information alongside a rotating terminal logo."""

import argparse
import math
import os
from itertools import zip_longest
from pathlib import Path
import platform
import shutil
import sys
import time

LOGOS = {
    "arch": ("    #", "   ###", "   ###", "  #####", "  ## ##", " ##   ##", "##     ##"),
    "ubuntu": ("    ##", " ## ##  ##", "##     ###", "##", "##     ###", " ## ##  ##", "    ##"),
    "debian": ("  #####", " ##   ##", "##     ##", "##  #####", "##  #", " ##  ###", "  ###", "    ###"),
    "gentoo": ("  ####", " #######", "##    ###", "########", "##", " ##   ###", "  ######", "   ####"),
    "linux": ("   ####", "  ## ##", "  #####", " ##   ##", "###   ###", "###   ###", " #######", "###   ###"),
}


def logo_frame(logo, angle):
    width = 24
    center = (max(map(len, logo)) - 1) / 2
    cosine = math.cos(angle)
    sine = math.sin(angle)
    rows = []
    for line in logo:
        pixels = {}
        for x, cell in enumerate(line):
            if cell != "#":
                continue
            for thickness in (-0.25, 0.25):
                offset = x - center
                depth = offset * sine + thickness * cosine
                scale = 18 / (18 - depth)
                column = round(width / 2 + 2 * scale * (offset * cosine - thickness * sine))
                if 0 <= column < width:
                    pixels[column] = max(depth, pixels.get(column, -math.inf))
        rows.append("".join(
            ("█" if pixels[i] >= 0 else "▓") if i in pixels else " "
            for i in range(width)
        ))
    return rows


def proc_fields(name):
    try:
        lines = Path("/proc", name).read_text().splitlines()
    except OSError:
        return {}
    fields = {}
    for line in lines:
        key, separator, value = line.partition(":")
        if separator:
            fields.setdefault(key.strip(), value.strip())
    return fields


def gibibytes(size):
    return f"{size / (1024 ** 3):.1f} GiB"


def system_info(distro):
    cpu = proc_fields("cpuinfo")
    model = cpu.get("model name") or cpu.get("Hardware") or platform.machine()
    threads = os.cpu_count()
    if threads:
        model += f" ({threads} logical CPUs)"

    info = [
        "FASTTECH",
        f"OS        {distro.get('PRETTY_NAME', platform.system())}",
        f"Kernel    {platform.release()}",
        f"Arch      {platform.machine()}",
        f"CPU       {model}",
    ]
    memory = proc_fields("meminfo")
    try:
        total = int(memory["MemTotal"].split()[0]) * 1024
        available = int(memory["MemAvailable"].split()[0]) * 1024
        info.append(f"RAM       {gibibytes(total - available)} / {gibibytes(total)}")
    except (KeyError, IndexError, ValueError):
        pass

    try:
        disk = shutil.disk_usage("/")
        info.append(f"Disk /    {gibibytes(disk.used)} / {gibibytes(disk.total)}")
    except OSError:
        pass

    try:
        seconds = int(float(Path("/proc/uptime").read_text().split()[0]))
        hours, minutes = divmod(seconds // 60, 60)
        days, hours = divmod(hours, 24)
        info.append(f"Uptime    {days}d {hours}h {minutes}m")
    except (OSError, IndexError, ValueError):
        pass

    shell = Path(os.environ.get("SHELL") or "—").name
    info.append(f"Shell     {shell}")
    return info


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--static", action="store_true", help="print one frame")
    parser.add_argument("--logo", choices=LOGOS, help="choose a logo manually")
    args = parser.parse_args()

    try:
        distro = platform.freedesktop_os_release()
    except OSError:
        distro = {}
    identifiers = [distro.get("ID", ""), *distro.get("ID_LIKE", "").split()]
    logo_name = args.logo or next((key for key in identifiers if key in LOGOS), "linux")
    info = system_info(distro)
    terminal = sys.stdout.isatty() and os.environ.get("TERM") not in (None, "dumb")

    def frame(angle):
        columns = shutil.get_terminal_size().columns
        logo = logo_frame(LOGOS[logo_name], angle)
        white = "\033[1;97m" if terminal else ""
        reset = "\033[0m" if terminal else ""
        if columns < 76:
            return "\n".join([*(white + row.rstrip() + reset for row in logo), *info])
        return "\n".join(
            white + row.ljust(24) + reset + "  " + line
            for row, line in zip_longest(logo, info, fillvalue="")
        )

    if args.static or not terminal:
        print(frame(0))
        return

    start = time.monotonic()
    try:
        print("\033[?1049h\033[?25l", end="", flush=True)
        elapsed = time.monotonic() - start
        while elapsed < 1.0:
            angle = elapsed * math.tau
            print("\033[H\033[J" + frame(angle), end="", flush=True)
            time.sleep(1 / 24)
            elapsed = time.monotonic() - start
    except KeyboardInterrupt:
        return
    finally:
        print("\033[0m\033[?25h\033[?1049l", end="", flush=True)
    print(frame(0))


if __name__ == "__main__":
    main()
