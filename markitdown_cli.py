#!/usr/bin/env python3
"""
MarkItDown command line - same engine as MarkItDown Studio, no window.

Commands
  markitdown_cli.py markdown "<path>"         convert a file to Markdown (+ images)
  markitdown_cli.py shrink   "<path>"         shrink a PDF toward a target size
  markitdown_cli.py shrink   "<path>" --lossless   repack only, nothing removed
  markitdown_cli.py find                      list all PDFs on this computer

Results are saved next to the original file. Existing files are never overwritten.
"""

import argparse
import datetime as dt
import sys
from pathlib import Path

import studio_core as core


def ask_install(missing):
    print("Some libraries are missing:", ", ".join(missing))
    answer = input("Install them now? [y/N] ").strip().lower()
    if answer != "y":
        sys.exit("Cannot continue without these libraries.")
    ok, log = core.install_packages(missing)
    if not ok:
        print(log)
        sys.exit("Installation failed.")


def check_libraries():
    missing = core.missing_packages()
    if missing:
        ask_install(missing)


def cmd_markdown(args):
    src = Path(args.path).expanduser().resolve()
    if not src.is_file():
        sys.exit(f"File not found: {src}")
    check_libraries()

    stem = src.stem
    if src.suffix.lower() == ".pdf":
        out_dir = core.unique_path(src.parent / stem)
        md_path, images = core.convert_pdf(src, out_dir, stem, progress=_progress)
        print(f"\nMarkdown: {md_path}")
        print(f"Images:   {images} saved in {out_dir / 'images'}")
    else:
        md_path, _ = core.convert_other(src, src.parent, stem, progress=_progress)
        print(f"\nMarkdown: {md_path}")


def cmd_shrink(args):
    src = Path(args.path).expanduser().resolve()
    if not src.is_file() or src.suffix.lower() != ".pdf":
        sys.exit(f"Not a PDF file: {src}")
    check_libraries()

    mode = "lossless" if args.lossless else "target"
    dst = core.unique_path(src.parent / f"{src.stem}_compressed.pdf")
    reached = core.compress_pdf(src, dst, mode, args.target, progress=_progress)
    print(f"\n{core.size_text(src)} -> {core.size_text(dst)}")
    print(f"Saved: {dst}")
    if mode == "target" and not reached:
        print(f"Warning: the target of {args.target:g} MB was not reached.")


def cmd_find(args):
    roots = core.scan_roots()
    paths = core.scan_documents(roots)
    if not paths:
        print("No PDF files found.")
        return

    rows = []
    for path in paths:
        try:
            modified = dt.datetime.fromtimestamp(path.stat().st_mtime)
        except OSError:
            continue
        rows.append((path.name, modified, str(path)))
    rows.sort(key=lambda r: r[1], reverse=True)   # newest first

    if args.csv:
        import csv
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(["Name", "Date of last modification", "Path"])
        for name, modified, path in rows:
            writer.writerow([name, modified.strftime("%Y-%m-%d %H:%M"), path])
        return

    headers = ["Name", "Date of last modification", "Path"]
    table = [[name, modified.strftime("%Y-%m-%d %H:%M"), path]
             for name, modified, path in rows]
    widths = [max(len(str(r[i])) for r in [headers] + table) for i in range(3)]
    line = "+" + "+".join("-" * (w + 2) for w in widths) + "+"

    def fmt(row):
        return "| " + " | ".join(str(c).ljust(w) for c, w in zip(row, widths)) + " |"

    print(line)
    print(fmt(headers))
    print(line)
    for row in table:
        print(fmt(row))
    print(line)
    print(f"{len(table)} PDF file(s) found. Scan limit: {core.SCAN_LIMIT}.")


def _progress(percent):
    filled = int(30 * percent / 100)
    sys.stdout.write(f"\r[{'#' * filled}{'-' * (30 - filled)}] {percent:3d}%")
    sys.stdout.flush()
    if percent >= 100:
        sys.stdout.write("\n")


def build_parser():
    parser = argparse.ArgumentParser(
        prog="markitdown",
        description="Convert, shrink and find documents (MarkItDown Studio engine).")
    sub = parser.add_subparsers(dest="command", required=True)

    p_md = sub.add_parser("markdown", help="convert a file to Markdown")
    p_md.add_argument("path", help="path of the file to convert")
    p_md.set_defaults(func=cmd_markdown)

    p_shrink = sub.add_parser("shrink", help="shrink a PDF")
    p_shrink.add_argument("path", help="path of the PDF to shrink")
    p_shrink.add_argument("--target", type=float, default=100,
                          help="target size in MB (default 100)")
    p_shrink.add_argument("--lossless", action="store_true",
                          help="only repack the PDF, nothing is removed")
    p_shrink.set_defaults(func=cmd_shrink)

    p_find = sub.add_parser("find", help="list all PDF files on this computer")
    p_find.add_argument("what", nargs="?", default="pdf", choices=["pdf"],
                        help="what to find (only pdf for now)")
    p_find.add_argument("--csv", action="store_true", help="print as CSV instead of a table")
    p_find.set_defaults(func=cmd_find)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nCancelled.")
