"""Build a separate sampler for simulation-based calibration (SBC)."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess

# Match a whole statement exactly. Stop if the upstream kernel changes.
SCALE = "sj[j] * s0[c] / sqrt(bt * tau[c])"
INTERVAL = f"tn_int(st, mu[c], {SCALE}, 0.0, dl[c])"
ORIGINAL = f"if (code[c] == 1 || code[c] == 2) xt[c] = {INTERVAL};"
SBC = (
    "// SBC simulator records X < DL, including X < 0. Reflect DL-X at zero.",
    f"if (code[c] == 1) xt[c] = dl[c] - tnp(st, dl[c] - mu[c], {SCALE});",
    f"else if (code[c] == 2) xt[c] = {INTERVAL};",
)


def render(source):
    lines = source.splitlines(keepends=True)
    hits = [i for i, line in enumerate(lines) if line.strip() == ORIGINAL]
    if len(hits) != 1:
        raise ValueError(f"expected exactly one interval update, found {len(hits)}")
    i = hits[0]
    line = lines[i]
    indent = line[:line.index(ORIGINAL)]
    lines[i] = line.replace(ORIGINAL, ("\n" + indent).join(SBC))
    return "".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="local standalone C++ sampler")
    parser.add_argument("output", type=Path, help="new private directory outside the checkout")
    args = parser.parse_args()
    try:
        if any((parent / ".git").exists() for parent in args.output.resolve().parents):
            raise ValueError("choose an output directory outside a Git checkout")
        code = render(args.source.read_bytes().decode())
        # Never reuse an existing directory, even if a previous build failed.
        args.output.mkdir(mode=0o700)
        with (args.output / "left.cpp").open("x", encoding="utf-8") as out:
            out.write(code)
        compiler = os.environ.get("CXX", "g++")
        exe = shutil.which(compiler)
        if not exe:
            raise ValueError(f"compiler not found: {compiler}")
        flags = [os.path.abspath(exe), "-std=c++23", "-O3", "-pthread", "-fopenmp"]
        # A textual match inside a block comment or disabled branch is inert.
        active = subprocess.run(
            [*flags, "-E", "-P", "left.cpp"], cwd=args.output,
            stdout=subprocess.PIPE, check=True,
        ).stdout.split()
        if b" ".join(active).count(SBC[1].encode()) != 1:
            raise ValueError("expected one active SBC update after preprocessing")
        subprocess.run([*flags, "left.cpp", "-o", "left"], cwd=args.output, check=True)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
