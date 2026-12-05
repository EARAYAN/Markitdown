#!/usr/bin/env bash
# MarkItDown commands for macOS and Linux.
#
#   ./markitdown.sh markdown "/Users/me/Desktop/report.pdf"
#   ./markitdown.sh shrink   "/Users/me/Desktop/report.pdf"
#   ./markitdown.sh shrink   "/Users/me/Desktop/report.pdf" --target 50
#   ./markitdown.sh shrink   "/Users/me/Desktop/report.pdf" --lossless
#   ./markitdown.sh find pdf
#   ./markitdown.sh find pdf --csv
#
# Make it runnable once:  chmod +x markitdown.sh
# Add a shortcut to your shell (~/.zshrc or ~/.bashrc):
#   alias markitdown='/path/to/markitdown.sh'
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLI="$DIR/markitdown_cli.py"

if command -v python3 >/dev/null 2>&1; then
    PY=python3
elif command -v python >/dev/null 2>&1; then
    PY=python
else
    echo "Python 3 was not found. Install it (macOS: brew install python, Linux: sudo apt install python3)." >&2
    exit 1
fi

command_name="$(printf '%s' "${1:-}" | tr '[:upper:]' '[:lower:]')"
shift || true

case "$command_name" in
    markdown) exec "$PY" "$CLI" markdown "$@" ;;
    shrink)   exec "$PY" "$CLI" shrink "$@" ;;
    find)     exec "$PY" "$CLI" find "$@" ;;
    *)
        echo "Usage:" >&2
        echo "  markitdown.sh markdown \"path\"" >&2
        echo "  markitdown.sh shrink \"path\" [--target MB] [--lossless]" >&2
        echo "  markitdown.sh find pdf [--csv]" >&2
        exit 1
        ;;
esac
