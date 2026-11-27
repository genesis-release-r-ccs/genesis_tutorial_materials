#!/usr/bin/env python3
"""
Create target energy files (targetfile) for mbar_analysis from gREST energy files.

Background
----------
In a gREST simulation with "analysis_grest = YES", spdyn writes, for every
snapshot, the potential energy of the current coordinates evaluated with every
solute-temperature parameter. After remd_convert sorts the trajectories by
parameter, each file param{i}.ene has the format

    STEP   E_1(x)   E_2(x)   ...   E_N(x)

where column k+1 is the energy with parameter k (in the order of parameters1),
and N is the number of replicas.

mbar_analysis (input_type = REST) needs, for every frame of every file, the
energy of the target state, i.e. the state whose ensemble you want to
reweight to. This must be the SAME parameter for all files (for example the
lowest solute temperature, parameter 1). This script extracts that column
from each param{i}.ene and writes target{i}.ene:

    STEP   E_target(x)

Usage
-----
    python3 make_targetfile.py              # target = parameter 1 (default)
    python3 make_targetfile.py 2            # target = parameter 2
    python3 make_targetfile.py 1 -i ../3_sort/param{}.ene --output-dir .
    python3 make_targetfile.py 1 -i ../3_sort/param1.ene ../3_sort/param2.ene \
                                    ../3_sort/param3.ene ../3_sort/param4.ene
    python3 make_targetfile.py 1 -i ../3_sort/param3.ene   # only target3.ene

The energy files are given with -i/--input in one of two ways:
  - one path pattern in which "{}" is replaced by the file number 1, 2, ..., N
    (the same notation as cvfile in mbar_analysis.inp). All files 1 to N must
    exist, or
  - one or more individual files. The number in each file name (e.g. 3 in
    param3.ene) is used as the file number, so the order does not matter and
    any subset of the files can be converted.
The number of replicas N is taken from the number of energy columns in the
files. Each file number must be from 1 to N and must not be given twice. The
output target{i}.ene gets the same number i as the input file.

Then set the following in mbar_analysis.inp:

    [INPUT]
    cvfile     = ../3_sort/param{}.ene
    targetfile = target{}.ene

The target parameter must be an integer from 1 to the number of replicas.
Zero, negative numbers, decimals (e.g. 1.5 or 1.0) and non-numeric values are
rejected with an error.
"""

import argparse
import re
import sys
from pathlib import Path


def positive_int(text):
    """Accept only a plain positive integer such as '1' or '12'."""
    if not re.fullmatch(r"[0-9]+", text.strip()):
        raise argparse.ArgumentTypeError(
            f"invalid target parameter '{text}': give a positive integer "
            "(decimals, signs and non-numeric values are not allowed)")
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError(
            f"invalid target parameter '{text}': must be 1 or larger")
    return value


def find_ene_files(pattern):
    """Return the files matching pattern ('{}' = 1, 2, ...) as a list."""
    if pattern.count("{}") != 1:
        sys.exit(f"Error: input pattern '{pattern}' must contain '{{}}' "
                 "exactly once (e.g. ../3_sort/param{}.ene)")
    path = Path(pattern)
    if "{}" in str(path.parent):
        sys.exit(f"Error: '{{}}' must be in the file name, not in the "
                 f"directory: '{pattern}'")
    directory = path.parent
    if not directory.is_dir():
        sys.exit(f"Error: directory {directory} does not exist")
    head, tail = path.name.split("{}")
    regex = re.compile(re.escape(head) + r"(\d+)" + re.escape(tail))
    found = {}
    for p in directory.iterdir():
        m = regex.fullmatch(p.name)
        if m:
            found[int(m.group(1))] = p
    if not found:
        sys.exit(f"Error: no files matching '{pattern}'")
    nfile = max(found)
    missing = [i for i in range(1, nfile + 1) if i not in found]
    if missing:
        sys.exit("Error: missing files: "
                 + ", ".join(pattern.replace("{}", str(i)) for i in missing))
    return [found[i] for i in range(1, nfile + 1)]


def number_in_name(path):
    """Return the last integer in the file name (e.g. 3 for param3.ene)."""
    nums = re.findall(r"\d+", Path(path).name)
    if not nums:
        sys.exit(f"Error: no file number found in the file name '{path}'")
    return int(nums[-1])


def collect_files(inputs):
    """Return {file number: path} from a '{}' pattern or individual files."""
    if any("{}" in p for p in inputs):
        if len(inputs) != 1:
            sys.exit("Error: give either one pattern with '{}' or individual "
                     "files, not both")
        return dict(enumerate(find_ene_files(inputs[0]), 1))
    found = {}
    for p in inputs:
        path = Path(p)
        if not path.is_file():
            sys.exit(f"Error: file {p} does not exist")
        num = number_in_name(path)
        if num in found:
            sys.exit(f"Error: file number {num} is given twice: "
                     f"{found[num]} and {p}")
        found[num] = path
    return found


def read_ene(path):
    """Read data lines (lines starting with '#' or '@' are skipped)."""
    rows = []
    with path.open() as f:
        for lineno, line in enumerate(f, 1):
            s = line.strip()
            if not s or s[0] in "#@":
                continue
            cols = s.split()
            rows.append((lineno, cols))
    if not rows:
        sys.exit(f"Error: {path} contains no data")
    return rows


def main():
    script_dir = Path(__file__).resolve().parent

    ap = argparse.ArgumentParser(
        description="Create targetfile (target{i}.ene) for mbar_analysis "
                    "from gREST energy files (param{i}.ene).")
    ap.add_argument("target", nargs="?", default=1, type=positive_int,
                    help="target parameter number (1 to the number of "
                         "replicas) [default: 1]")
    ap.add_argument("-i", "--input", nargs="+",
                    default=[str(script_dir / ".." / "3_sort" / "param{}.ene")],
                    help="energy files: one path pattern where '{}' is "
                         "replaced by 1, 2, ..., or the individual files "
                         "(the number in each file name is used) "
                         "[default: ../3_sort/param{}.ene next to this script]")
    ap.add_argument("--output-dir", default=str(script_dir),
                    help="directory for target{i}.ene "
                         "[default: the directory of this script]")
    args = ap.parse_args()

    output_dir = Path(args.output_dir)
    pattern_mode = any("{}" in p for p in args.input)
    files = collect_files(args.input)

    # read and check all files before writing anything
    data = {}
    nreplica = None
    for i, path in sorted(files.items()):
        rows = read_ene(path)
        ncol = len(rows[0][1]) - 1
        if ncol < 1:
            sys.exit(f"Error: {path} has no energy columns")
        for lineno, cols in rows:
            if len(cols) != ncol + 1:
                sys.exit(f"Error: {path} line {lineno}: expected "
                         f"{ncol + 1} columns, found {len(cols)}")
        if nreplica is None:
            nreplica, first = ncol, path
        elif ncol != nreplica:
            sys.exit(f"Error: {path} has {ncol} energy columns, but "
                     f"{first} has {nreplica}")
        data[i] = rows

    if pattern_mode and len(files) != nreplica:
        sys.exit(f"Error: {len(files)} files match '{args.input[0]}', but "
                 f"the files have {nreplica} energy columns (replicas)")
    for i, path in files.items():
        if i > nreplica:
            sys.exit(f"Error: file number {i} ({path}) is larger than the "
                     f"number of replicas ({nreplica})")
    if args.target > nreplica:
        sys.exit(f"Error: target parameter {args.target} is larger than the "
                 f"number of replicas ({nreplica})")

    output_dir.mkdir(parents=True, exist_ok=True)
    for i, path in sorted(files.items()):
        out = output_dir / f"target{i}.ene"
        with out.open("w") as f:
            for lineno, cols in data[i]:
                f.write(f"{cols[0]:>16s} {cols[args.target]:>17s}\n")
        print(f"{path} -> {out} ({len(data[i])} frames)")

    print(f"\nTarget parameter: {args.target} (of {nreplica})")
    print("Set 'targetfile = target{}.ene' in [INPUT] of mbar_analysis.inp")


if __name__ == "__main__":
    main()
