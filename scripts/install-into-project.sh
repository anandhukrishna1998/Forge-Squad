#!/usr/bin/env bash
# Install BMAD + TEA + Forge Squad into an app repo (plan T3.5, spec §6, §11.1).
#
#   scripts/install-into-project.sh <app-dir> [--ide claude-code] [--bmad <npm-spec>]
#
# 1. BMAD install with --modules bmm,tea --custom-source <this repo> --tools claude-code --yes
#    (re-running this script is also the supported update path, spec §2 item 9a)
# 2. Copy workers/*.md to <app>/.claude/agents/ (generated files, always refreshed)
# 3. Copy project-overrides/_bmad/custom/* to <app>/_bmad/custom/ without overwriting existing files;
#    when an existing file differs, print the diff instead
# 4. Run tools/check_skills.py --project <app>
# --ide antigravity|both is added in T4B.4.
set -euo pipefail

usage() { sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }

FSQ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP=""
IDE="claude-code"
BMAD="bmad-method@6.12.4"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --ide) IDE="${2:-}"; shift 2 ;;
    --bmad) BMAD="${2:-}"; shift 2 ;;
    -h|--help) usage ;;
    -*) echo "unknown option: $1" >&2; usage ;;
    *) [[ -z "$APP" ]] || usage; APP="$1"; shift ;;
  esac
done
[[ -n "$APP" ]] || usage
case "$IDE" in
  claude-code) ;;
  antigravity|both) echo "--ide $IDE is not supported yet (plan T4B.4); use --ide claude-code" >&2; exit 2 ;;
  *) echo "unknown --ide value: $IDE" >&2; exit 2 ;;
esac
[[ -d "$APP" ]] || { echo "app directory does not exist: $APP" >&2; exit 1; }
APP="$(cd "$APP" && pwd)"
[[ "$APP" != "$FSQ" ]] || { echo "refusing to install into the Forge Squad repo itself" >&2; exit 1; }

echo "==> [1/4] BMAD + TEA + Forge Squad ($BMAD) into $APP"
LOG="$(mktemp -t fsq-install.XXXXXX)"
if ! (cd "$APP" && npx -y "$BMAD" install --directory . --modules bmm,tea --custom-source "$FSQ" --tools claude-code --yes) >"$LOG" 2>&1; then
  tail -30 "$LOG" >&2; echo "BMAD install failed (full log: $LOG)" >&2; exit 1
fi
grep -E "Custom module|skills →|installed|update" "$LOG" | sed 's/^/    /' | tail -6 || true

echo "==> [2/4] Workers → .claude/agents/"
mkdir -p "$APP/.claude/agents"
n=0
for f in "$FSQ"/workers/fsq-*.md; do cp "$f" "$APP/.claude/agents/"; n=$((n + 1)); done
echo "    $n workers"

echo "==> [3/4] Project overrides → _bmad/custom/"
mkdir -p "$APP/_bmad/custom"
for f in "$FSQ"/project-overrides/_bmad/custom/*.toml; do
  dst="$APP/_bmad/custom/$(basename "$f")"
  if [[ ! -e "$dst" ]]; then
    cp "$f" "$dst"; echo "    added   $(basename "$f")"
  elif cmp -s "$f" "$dst"; then
    echo "    same    $(basename "$f")"
  else
    echo "    KEPT    $(basename "$f") (yours differs from Forge Squad's; not overwritten). Diff, yours → Forge Squad's:"
    diff -u "$dst" "$f" | sed 's/^/      /' || true
  fi
done

echo "==> [4/4] Skill check"
uv run --quiet --project "$FSQ" "$FSQ/tools/check_skills.py" --project "$APP"

cat <<EOF

Done. To update BMAD or Forge Squad later, re-run this script (bare 'npx bmad-method install --action quick-update'
does not refresh a local-path custom module; spec §2 item 9a).
EOF
