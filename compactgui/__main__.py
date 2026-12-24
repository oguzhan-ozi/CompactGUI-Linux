"""Entry point. `analyse`, `compress` and `uncompress` work in a terminal; anything else opens the window."""
import argparse
import sys
import time

from . import APP_NAME, VERSION, engine, i18n
from .store import Store

COMMANDS = ("analyse", "compress", "uncompress")


def _mb(n):
    return f"{n / 1e6:,.1f} MB"


def cli(argv):
    parser = argparse.ArgumentParser(prog="compactgui-linux", description=f"{APP_NAME} {VERSION}")
    parser.add_argument("command", choices=COMMANDS)
    parser.add_argument("folder")
    parser.add_argument("--mode", choices=engine.MODES, default=engine.DEFAULT_MODE)
    parser.add_argument("--threads", type=int, default=0)
    parser.add_argument("--skip", nargs="*", default=list(engine.GLOBAL_SKIP), metavar="PATTERN",
                        help="replace the default list of skipped file types")
    parser.add_argument("--include-shared", action="store_true", help="also process files shared with snapshots or copies")
    parser.add_argument("--dedupe", action="store_true", help="store identical files of the folder only once")
    parser.add_argument("--keep-new", action="store_true", help="let btrfs compress files added later")
    args = parser.parse_args(argv)
    try:
        before = engine.analyse(args.folder)
        print(f"{before.folder}: {len(before.files)} files, {_mb(before.total)}, about {_mb(before.disk())} on disk")
        if args.command == "analyse":
            if before.shared:
                print(f"  shared with snapshots or copies: {_mb(before.shared)}")
            if before.duplicates():
                print(f"  probably identical files: {_mb(before.duplicates())}")
            for mode in before.usable_modes():
                print(f"  {engine.MODE_NAMES[mode]:<8} about {_mb(before.disk(mode))}")
            return 0
        mode = args.mode if args.command == "compress" else None
        if mode and mode not in before.usable_modes():
            parser.error(f"this kernel supports only: {', '.join(before.usable_modes())}")
        job = engine.Job(before, mode, engine.SkipMatcher(before.folder, args.skip), not args.include_shared,
                         threads=args.threads, keep_new=args.keep_new or None, dedupe=args.dedupe)
        if not job.has_space():
            print("Not enough free space.", file=sys.stderr)
            return 1
        start = time.monotonic()
        report = job.run()
        after = engine.analyse(args.folder)
    except engine.FolderError as e:
        print({"missing": "The folder does not exist.", "system": "System folders are not supported.",
               "not_btrfs": "The folder is not on btrfs.", "read_only": "No permission to change this folder.",
               "empty": "The folder contains no files."}[e.code], file=sys.stderr)
        return 1
    for path, message in report.failures:
        print(f"  not changed: {path!r}: {message}", file=sys.stderr)
    print(f"{report.processed} files in {time.monotonic() - start:.1f} s, about {_mb(after.disk())} on disk now")
    return 1 if report.failures else 0


def main():
    argv = sys.argv[1:]
    if argv and argv[0] in COMMANDS:
        return cli(argv)
    if "--version" in argv:
        print(VERSION)
        return 0
    if "--help" in argv or "-h" in argv:
        print("Usage: compactgui-linux [FOLDER…] [--background] [--version]\n"
              "       compactgui-linux {analyse,compress,uncompress} --help")
        return 0
    i18n.setup(Store().settings["language"])  # before GTK reads the environment
    from .app import run
    return run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
