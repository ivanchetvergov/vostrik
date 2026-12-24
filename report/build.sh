#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build
case "${1:-main}" in
  main|supp) target="${1:-main}" ;;
  *) printf 'Usage: %s [main|supp]\n' "$0" >&2; exit 2 ;;
esac
python3 ../logisim/minimize_transition.py
if [[ "$target" == "main" ]]; then
  python3 generated/estimate_area.py
fi
tectonic --keep-logs --keep-intermediates -o build "$target.tex"
cp "build/$target.pdf" "$target.pdf"
if [[ "$target" == "main" ]]; then
  cp build/main.pdf lab2_clock_report.pdf
fi
