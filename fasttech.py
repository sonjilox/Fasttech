#!/usr/bin/env python3
"""Show Linux system information alongside a rotating terminal logo."""

import argparse
import math
import os
from pathlib import Path
import platform
import shutil
import sys
import time

LOGOS = {
    "arch": ("    #", "   ###", "   ###", "  #####", "  ## ##", " ##   ##", "##     ##"),
    "ubuntu": ("    ##", " ## ##  ##", "##     ###", "##", "##     ###", " ## ##  ##", "    ##"),
    "debian": ("  #####", " ##   ##", "##     ##", "##  #####", "##  #", " ##  ###", "  ###", "    ###"),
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
    shell = Path(os.environ.get("SHELL") or "—").name
    info = [
        "FASTTECH",
        distro.get("PRETTY_NAME", platform.system()),
        f"Kernel   {platform.release()}",
        f"Arch     {platform.machine()}",
        f"Shell    {shell}",
    ]
    terminal = sys.stdout.isatty() and os.environ.get("TERM") not in (None, "dumb")

    def frame(angle):
        columns = shutil.get_terminal_size().columns
        logo = logo_frame(LOGOS[logo_name], angle)
        white = "\033[1;97m" if terminal else ""
        reset = "\033[0m" if terminal else ""
        if columns < 48:
            return "\n".join([*(white + row.rstrip() + reset for row in logo), *info])
        return "\n".join(
            white + row + reset + ("  " + info[i][:columns - 27] if i < len(info) else "")
            for i, row in enumerate(logo)
        )

    if args.static or not terminal:
        print(frame(0))
        return

    start = time.monotonic()
    try:
        print("\033[?1049h\033[?25l", end="", flush=True)
        while True:
            angle = (time.monotonic() - start) * math.tau / 4
            print("\033[H\033[J" + frame(angle), end="", flush=True)
            time.sleep(1 / 24)
    except KeyboardInterrupt:
        pass
    finally:
        print("\033[0m\033[?25h\033[?1049l", end="", flush=True)


if __name__ == "__main__":
    main()
