#!/usr/bin/env python3
"""Show Linux system information alongside a rotating terminal logo."""

import argparse
import math
import os
from itertools import zip_longest
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import textwrap
import time

LOGOS = {
    "arch": ("    #", "   ###", "   ###", "  #####", "  ## ##", " ##   ##", "##     ##"),
    "ubuntu": ("    ##", " ## ##  ##", "##     ###", "##", "##     ###", " ## ##  ##", "    ##"),
    "debian": ("  #####", " ##   ##", "##     ##", "##  #####", "##  #", " ##  ###", "  ###", "    ###"),
    "gentoo": ("  ####", " #######", "##    ###", "########", "##", " ##   ###", "  ######", "   ####"),
    "linux": ("   ####", "  ## ##", "  #####", " ##   ##", "###   ###", "###   ###", " #######", "###   ###"),
}


PALETTES = {
    "arch": (117, 38),
    "ubuntu": (223, 202),
    "debian": (218, 161),
    "gentoo": (183, 141),
    "linux": (229, 214),
}
LOGO_WIDTH = 24
SIDE_BY_SIDE_COLUMNS = 76


def foreground(color):
    return f"\033[38;5;{color}m"


def logo_frame(logo, angle, size, palette, columns):
    width = LOGO_WIDTH * size
    center = (max(map(len, logo)) - 1) / 2
    cosine = math.cos(angle)
    sine = math.sin(angle)
    pixel_width = max(size, round(2 * size * abs(cosine)))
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
                column = round(width / 2 + size * 2 * scale * (offset * cosine - thickness * sine))
                for position in range(max(0, column), min(width, column + pixel_width)):
                    pixels[position] = max(depth, pixels.get(position, -math.inf))
        cells = []
        for column in range(min(width, columns)):
            if column not in pixels:
                cells.append(" ")
                continue
            lit = pixels[column] >= 0
            if palette:
                color = palette[0] if lit else palette[1]
                cells.append(f"{foreground(color)}█\033[0m")
            else:
                cells.append("█" if lit else "▓")
        rows.extend(["".join(cells)] * size)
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


def open_dashboard(logo):
    tmux = shutil.which("tmux")
    if not tmux:
        raise SystemExit("Fasttech: install tmux to use --live.")
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise SystemExit("Fasttech: --live needs an interactive terminal.")

    columns, rows = shutil.get_terminal_size()
    compact_rows = 11 if columns >= SIDE_BY_SIDE_COLUMNS else 19
    expanded_rows = 17 if columns >= SIDE_BY_SIDE_COLUMNS else 27
    dashboard_rows = min(expanded_rows, rows - 5)
    if dashboard_rows < compact_rows:
        raise SystemExit("Fasttech: enlarge the terminal to fit the dashboard and shell.")

    dashboard = [
        "split-window", "-v", "-b", "-d", "-l", str(dashboard_rows),
        sys.executable, str(Path(__file__).resolve()), "--loop", "--logo", logo,
    ]
    if os.environ.get("TMUX"):
        command = dashboard
    else:
        name = f"fasttech-{os.getpid()}"
        command = ["new-session", "-s", name, "-c", os.getcwd(), ";", *dashboard]
    return subprocess.call([tmux, *command])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--static", action="store_true", help="print one frame")
    mode.add_argument("--loop", action="store_true", help="rotate until Ctrl+C")
    mode.add_argument("--live", action="store_true", help="rotate above an interactive shell with tmux")
    parser.add_argument("--logo", choices=LOGOS, help="choose a logo manually")
    args = parser.parse_args()

    try:
        distro = platform.freedesktop_os_release()
    except OSError:
        distro = {}
    identifiers = [distro.get("ID", ""), *distro.get("ID_LIKE", "").split()]
    logo_name = args.logo or next((key for key in identifiers if key in LOGOS), "linux")
    if args.live:
        raise SystemExit(open_dashboard(logo_name))

    info = system_info(distro)
    terminal = sys.stdout.isatty() and os.environ.get("TERM") not in (None, "dumb")

    def frame(angle):
        columns, rows = shutil.get_terminal_size()
        side_by_side = columns >= SIDE_BY_SIDE_COLUMNS
        palette = PALETTES[logo_name] if terminal and "NO_COLOR" not in os.environ else None
        base_logo = LOGOS[logo_name]
        size = 2

        def layout(scale):
            logo_width = LOGO_WIDTH * scale
            info_width = columns - logo_width - 2 if side_by_side else columns
            lines = []
            for index, line in enumerate(info):
                wrapped = textwrap.wrap(line, max(1, info_width), subsequent_indent="  " if info_width > 2 else "")
                if palette and wrapped:
                    label_width = len(line) if index == 0 else 10
                    label = wrapped[0][:label_width]
                    wrapped[0] = f"{foreground(palette[0])}{label}\033[0m{wrapped[0][label_width:]}"
                lines.extend(wrapped)
            height = len(base_logo) * scale
            needed_rows = max(height, len(lines)) if side_by_side else height + len(lines)
            return lines, needed_rows

        lines, height = layout(size)
        if columns < LOGO_WIDTH * size or height >= rows:
            size = 1
            lines, _ = layout(size)
        logo = logo_frame(base_logo, angle, size, palette, columns)
        if not side_by_side:
            return "\n".join([*(row.rstrip() for row in logo), *lines])
        return "\n".join(
            (row or " " * (LOGO_WIDTH * size)) + "  " + line
            for row, line in zip_longest(logo, lines, fillvalue="")
        )

    if args.static or not terminal:
        print(frame(0))
        return

    start = time.monotonic()
    try:
        print("\033[?1049h\033[?25l", end="", flush=True)
        elapsed = time.monotonic() - start
        while args.loop or elapsed < 1.0:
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
