#!/usr/bin/env python3
"""Compile functions of the tracker firmware on the host and run tracker_sim.cpp and radio_off_sim.c against them.

ZephCore's main_tracker.cpp is one large Zephyr program. This script cuts single definitions out of the
real source (a line `//@ <file>: <start of the definition's first line>` in a simulation is replaced by
the definition up to its closing brace in column 0), builds them with small stand-ins for Zephyr and runs
the result. A definition that was renamed stops the script with an error. The ZephCore checkout is not in
this repository; without it (tools/zephcore.sh makes it) the test is skipped.

usage: tracker_sim.py [--src DIR]   DIR: ZephCore's src directory
"""
import argparse
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
CORE = HERE.parent


def definition(lines, name, start):
    """The definition whose first line begins with `start`; a prototype (ends with ;) does not count."""
    for i, line in enumerate(lines):
        if not line.startswith(start) or line.rstrip().endswith(";"):
            continue
        for j in range(i, len(lines)):
            if lines[j].startswith("}") or (j == i and line.rstrip().endswith("}")):
                return f'#line {i + 1} "{name}"\n' + "\n".join(lines[i:j + 1]) + "\n"
    sys.exit(f"tracker_sim: no definition starts with '{start}' in {name}"
             " (a fresh checkout needs one firmware build first: it patches the Zephyr tree)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=pathlib.Path, default=CORE.parent / "zephcore/zephcore/src")
    src = ap.parse_args().src
    if not (src / "main_tracker.cpp").exists():
        print(f"tracker_sim: skipped, no {src}/main_tracker.cpp")
        return 0
    # all of them, also after a failure
    return max([simulate(src, sim) for sim in ("tracker_sim.cpp", "radio_off_sim.c")])


def simulate(src, sim):
    files, out = {}, []
    for n, line in enumerate((HERE / sim).read_text().splitlines(), 1):
        if line.startswith("//@ "):
            name, start = line[4:].split(": ", 1)
            if name not in files:
                files[name] = (src / name).read_text().splitlines()
            out.append(definition(files[name], name, start) + f'#line {n + 1} "{sim}"')
        else:
            out.append(line)
    ssl = os.environ.get("OPENSSL") or subprocess.run(
        ["brew", "--prefix", "openssl@3"], capture_output=True, text=True).stdout.strip() or "/usr"
    with tempfile.TemporaryDirectory() as d:
        t = pathlib.Path(d)
        (t / sim).write_text("\n".join(out) + "\n")
        inc = [f"-I{CORE}", f"-I{ssl}/include"]
        cc = os.environ.get("CC", "cc")
        for c in (CORE / "lt_core.c", HERE / "openssl_hooks.c"):
            subprocess.run([cc, "-std=c11", "-O1", *inc, "-c", c, "-o", t / (c.stem + ".o")], check=True)
        comp = [cc, "-std=gnu11"] if sim.endswith(".c") else [os.environ.get("CXX", "c++"), "-std=c++17"]
        r = subprocess.run([*comp, "-O1", "-Wall", "-Wno-unused",
                        "-Wno-missing-field-initializers", *inc, t / sim, t / "lt_core.o",
                        t / "openssl_hooks.o", "-o", t / "sim", f"-L{ssl}/lib", "-lcrypto"])
        if r.returncode:
            return r.returncode
        return subprocess.run([t / "sim"]).returncode


if __name__ == "__main__":
    sys.exit(main())
