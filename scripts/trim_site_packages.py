"""Prune long-path offenders from site-packages and enforce a path-length budget.

setuptools / pkg_resources ship test suites and sample .egg data (e.g.
pkg_resources/tests/data/my-test-package_unpacked-egg/my_test_package-1.0-py3.7.egg/EGG-INFO/...)
that push relative paths past 130 characters. Once a downstream project unpacks
the distribution under a deep directory on Windows, these exceed MAX_PATH (260).

Usage: trim_site_packages.py <python_install_dir> [--max-len N]

1. Removes `tests` / `test` directories and *.egg entries under the
   setuptools and pkg_resources packages (and their _vendor / _distutils trees).
2. Walks the whole install dir and exits non-zero if any path (relative to the
   install dir) is longer than --max-len, so new offenders fail the build
   instead of silently shipping.
"""
import argparse
import os
import shutil
import sys

PRUNE_ROOTS = ("setuptools", "pkg_resources")
DEFAULT_MAX_LEN = 100  # leaves ~160 chars of prefix headroom under MAX_PATH


def prune(site_packages):
    removed = 0
    for root_name in PRUNE_ROOTS:
        root = os.path.join(site_packages, root_name)
        if not os.path.isdir(root):
            continue
        for dirpath, dirnames, filenames in os.walk(root, topdown=True):
            for d in list(dirnames):
                if d in ("tests", "test") or d.endswith(".egg") or d.endswith(".egg-info"):
                    shutil.rmtree(os.path.join(dirpath, d))
                    dirnames.remove(d)
                    removed += 1
            for f in filenames:
                if f.endswith(".egg"):
                    os.remove(os.path.join(dirpath, f))
                    removed += 1
    return removed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("install_dir")
    ap.add_argument("--max-len", type=int, default=DEFAULT_MAX_LEN)
    args = ap.parse_args()

    install_dir = os.path.abspath(args.install_dir)
    n = 0
    for dirpath, dirnames, _ in os.walk(install_dir):
        if os.path.basename(dirpath) == "site-packages":
            n += prune(dirpath)
            dirnames[:] = []  # already handled; no need to descend further here
    print(f"trim_site_packages: removed {n} test/egg entries")

    too_long = []
    for dirpath, dirnames, filenames in os.walk(install_dir):
        for name in dirnames + filenames:
            rel = os.path.relpath(os.path.join(dirpath, name), install_dir).replace(os.sep, "/")
            if len(rel) > args.max_len:
                too_long.append(rel)
    if too_long:
        too_long.sort(key=len, reverse=True)
        print(f"ERROR: {len(too_long)} path(s) exceed {args.max_len} chars "
              "(Windows MAX_PATH risk for downstream users):", file=sys.stderr)
        for p in too_long[:20]:
            print(f"  {len(p)} {p}", file=sys.stderr)
        sys.exit(1)
    print(f"trim_site_packages: all paths <= {args.max_len} chars")


if __name__ == "__main__":
    main()
