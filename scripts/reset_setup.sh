#!/usr/bin/env bash
# Puts this checkout back to "new computer" so farm-web's setup page runs
# from the start: deletes every example farm's generated records and the
# answers farm-ingest (or the setup page) saved for them.
#
#     scripts/reset_setup.sh            # asks first
#     scripts/reset_setup.sh -y         # doesn't ask
#     scripts/reset_setup.sh --audit    # also deletes the question log
#     scripts/reset_setup.sh --tools    # also deletes the installed tools
#
# Leaves Ollama and the gemma3:4b model alone (re-downloading is 3.3 GB);
# quit Ollama yourself to see the "Start Ollama" step. Stop farm-web first,
# then start it again afterwards: it remembers setup progress while running.
set -euo pipefail

cd "$(dirname "$0")/.."

yes=false
audit=false
tools=false
for arg in "$@"; do
  case "$arg" in
    -y|--yes) yes=true ;;
    --audit) audit=true ;;
    --tools) tools=true ;;
    -h|--help) sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $arg (try --help)" >&2; exit 2 ;;
  esac
done

targets=(
  data/synthetic-clean
  data/confirmed_mappings.json
  data/confirmed_mappings_clean.json
  data/confirmed_mappings_johnson.json
)
# Farm 1B's and Farm 2's folders keep their tracked README.md; everything
# else in them goes.
while IFS= read -r f; do targets+=("$f"); done < <(
  find data/synthetic data/johnson -mindepth 1 -maxdepth 1 ! -name README.md 2>/dev/null
)
$audit && targets+=(data/audit.jsonl)
# The setup page's "Install the tools" step: the generator's and each
# server's add-ons (not the web app's: it's running this page).
if $tools; then
  for d in generator/.venv servers/*/.venv; do targets+=("$d"); done
fi

existing=()
for t in "${targets[@]}"; do [ -e "$t" ] && existing+=("$t"); done

if [ ${#existing[@]} -eq 0 ]; then
  echo "Already reset: nothing to delete."
else
  echo "Will delete:"
  printf '  %s\n' "${existing[@]}"
  if ! $yes; then
    read -r -p "Go ahead? [y/N] " answer
    [[ "$answer" =~ ^[Yy]$ ]] || { echo "Nothing deleted."; exit 1; }
  fi
  rm -rf "${existing[@]}"
  echo "Reset."
fi

if pgrep -f "farm_web|farm-web" >/dev/null 2>&1; then
  echo "farm-web is still running: stop it (Ctrl+C) and start it again to see setup."
fi
echo "Next: uv run --project web farm-web"
