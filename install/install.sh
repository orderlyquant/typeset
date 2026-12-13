#!/bin/sh
# Install typeset: clone/update ~/.typeset, install Python deps, link into skill folders, run doctor.
# Env: TYPESET_HOME (clone location), TYPESET_SKILL_DIRS (colon-separated link parents; for tests),
#      TYPESET_SKIP_PIP=1 (skip pip).
set -eu

REPO_URL="https://github.com/orderlyquant/typeset"
HOME_DIR="${TYPESET_HOME:-$HOME/.typeset}"
SKILL_DIRS="${TYPESET_SKILL_DIRS:-$HOME/.claude/skills:$HOME/.agents/skills}"

# A candidate counts only if it runs (skips stubs that exist on PATH but are not a real Python).
PY=""
for c in "${PYTHON:-}" python3 python; do
  [ -n "$c" ] || continue
  if "$c" --version >/dev/null 2>&1; then PY="$c"; break; fi
done

# 1. Clone or update
if [ -d "$HOME_DIR/.git" ]; then
  if git -C "$HOME_DIR" rev-parse --abbrev-ref '@{u}' >/dev/null 2>&1; then
    git -C "$HOME_DIR" pull --ff-only || echo "warning: git pull failed; continuing with the existing checkout" >&2
  else
    echo "warning: no upstream configured for $HOME_DIR; skipping git pull" >&2
  fi
elif [ -e "$HOME_DIR" ]; then
  echo "$HOME_DIR exists but is not a git clone; using it as is" >&2
else
  git clone "$REPO_URL" "$HOME_DIR"
fi

# 2. Python dependencies (no --user inside a virtualenv)
USER_FLAG="--user"
if [ -n "$PY" ] && "$PY" -c 'import sys; sys.exit(0 if sys.prefix != sys.base_prefix else 1)'; then USER_FLAG=""; fi
if [ -z "$PY" ]; then
  echo "skipping pip: no working Python" >&2
elif [ "${TYPESET_SKIP_PIP:-}" = "1" ]; then
  echo "TYPESET_SKIP_PIP=1: skipping pip"
else
  # shellcheck disable=SC2086
  if ! "$PY" -m pip install $USER_FLAG -r "$HOME_DIR/requirements.txt"; then
    echo "warning: pip install failed; continuing. If Python is externally managed (PEP 668), use a virtualenv," >&2
    echo "         or re-run: $PY -m pip install --user --break-system-packages -r $HOME_DIR/requirements.txt" >&2
  fi
fi

# 3. Link into skill folders
STAMP=$(date +%Y%m%d%H%M%S)
OLDIFS=$IFS; IFS=:
for dir in $SKILL_DIRS; do
  IFS=$OLDIFS
  [ -n "$dir" ] || continue
  mkdir -p "$dir"
  target="$dir/typeset"
  if [ -d "$target" ] && [ ! -L "$target" ]; then
    mv "$target" "$target.bak-$STAMP"
    echo "Existing directory moved to $target.bak-$STAMP"
  fi
  if ! ln -sfn "$HOME_DIR" "$target"; then
    echo "warning: linking failed; copying instead" >&2
    rm -f "$target"
    cp -R "$HOME_DIR" "$target"
  fi
  echo "Linked $target -> $HOME_DIR"
done
IFS=$OLDIFS

# No working Python: the links are in place, but the scripts cannot run yet.
if [ -z "$PY" ]; then
  echo "error: no working Python 3 found (python3 and python were missing or failed '--version')." >&2
  echo "       Install Python 3.9+ for your user only (no admin needed), then re-run this installer." >&2
  echo "       On Windows use the python.org installer and choose \"Install for me only\"." >&2
  exit 1
fi

# 4. Doctor, and offer the pip fallback if no engine is usable
"$PY" "$HOME_DIR/scripts/doctor.py" || true
HAVE_ENGINE=$("$PY" -c '
import sys
sys.path.insert(0, sys.argv[1])
from typeset.engines import find_engines
e = find_engines()
print(1 if e.quarto or (e.pandoc and (e.typst_cli or e.typst_py)) else 0)
' "$HOME_DIR/scripts" 2>/dev/null || echo 0)
if [ "$HAVE_ENGINE" != "1" ]; then
  CMD="$PY -m pip install $USER_FLAG typst pypandoc_binary"
  echo "No rendering engine found. Fallback: $CMD"
  printf 'Install fallback tools now? [y/N] '
  ANSWER=""
  read -r ANSWER || true
  case "$ANSWER" in
    y|Y|yes|YES) $CMD ;;
    *) echo "Skipped." ;;
  esac
fi
