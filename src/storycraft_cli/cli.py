"""
cli — Command-line interface for storycraft-cli.

Usage:
    storycraft <file>... [options]
    git log | storycraft [options]
    cat data.csv | storycraft --format brief [options]
"""

import sys
import argparse

from storycraft_cli import __version__
from storycraft_cli.core import generate_story


def build_parser() -> argparse.ArgumentParser:
    """Build and return the argument parser."""
    parser = argparse.ArgumentParser(
        prog="storycraft",
        description="Transform any input (git logs, diffs, CSV, JSON, text) into narrative stories.",
        epilog=(
            "Examples:\n"
            "  storycraft --git-log\n"
            "  git log | storycraft\n"
            "  cat data.csv | storycraft --format brief\n"
            "  storycraft data.json --title \"Our Journey\"\n"
            "  storycraft changes.diff --format poetic\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "files",
        nargs="*",
        help="Files to read (CSV, JSON, diff, or text). If empty, reads from stdin.",
    )

    parser.add_argument(
        "--format",
        "-f",
        choices=["brief", "detailed", "poetic"],
        default="detailed",
        help="Output style (default: detailed)",
    )

    parser.add_argument(
        "--title",
        "-t",
        default=None,
        help="Override the story title",
    )

    parser.add_argument(
        "--git-log",
        action="store_true",
        help="Run `git log` in the current directory and narrate it",
    )

    parser.add_argument(
        "--git-diff",
        action="store_true",
        help="Run `git diff` in the current directory and narrate it",
    )

    parser.add_argument(
        "--version",
        "-V",
        action="version",
        version=f"storycraft-cli v{__version__}",
    )

    return parser


def main() -> None:
    """Main entry point for the storycraft CLI."""
    parser = build_parser()
    args = parser.parse_args()

    # ── Collect input ──
    input_text = ""
    input_filename = ""

    if args.git_log:
        from storycraft_cli.readers import read_git_log_from_repo
        result = read_git_log_from_repo(".")
        if result:
            input_text = result
            input_filename = "git.log"
        else:
            print("Error: No git log available in the current directory.", file=sys.stderr)
            sys.exit(1)

    elif args.git_diff:
        from storycraft_cli.readers import read_git_diff_from_repo
        result = read_git_diff_from_repo(".")
        if result:
            input_text = result
            input_filename = "git.diff"
        else:
            print("Error: No git diff available in the current directory.", file=sys.stderr)
            sys.exit(1)

    elif args.files:
        # Read from files
        all_texts = []
        for fpath in args.files:
            try:
                with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                    content = f.read()
                    all_texts.append(content)
            except FileNotFoundError:
                print(f"Error: File not found: {fpath}", file=sys.stderr)
                sys.exit(1)
            except Exception as e:
                print(f"Error reading {fpath}: {e}", file=sys.stderr)
                sys.exit(1)
        input_text = "\n\n---\n\n".join(all_texts)
        input_filename = args.files[0] if args.files else ""

    else:
        # Read from stdin pipe
        if not sys.stdin.isatty():
            input_text = sys.stdin.read()
        else:
            parser.print_help()
            print("\nError: No input provided. Pipe data or specify files.", file=sys.stderr)
            sys.exit(1)

    if not input_text.strip():
        print("Error: Empty input.", file=sys.stderr)
        sys.exit(1)

    # ── Generate story ──
    try:
        story = generate_story(
            text=input_text,
            filename=input_filename,
            fmt=args.format,
            title=args.title,
        )
        print(story)
    except Exception as e:
        print(f"Error generating story: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
