#!/usr/bin/env bash
# Publish this Book Shelf project to a new public GitHub repo using the gh CLI.
# Usage:
#   ./scripts/publish_to_github.sh [repo-name] [public|private]
# Defaults: repo-name = current folder name, visibility = public
#
# Requirements: git, gh (already authenticated via `gh auth login`).

set -euo pipefail

REPO_NAME="${1:-$(basename "$(pwd)")}"
VISIBILITY="${2:-public}"

if [[ "$VISIBILITY" != "public" && "$VISIBILITY" != "private" ]]; then
  echo "Second argument must be 'public' or 'private' (got: $VISIBILITY)" >&2
  exit 1
fi

command -v git >/dev/null 2>&1 || { echo "git is not installed." >&2; exit 1; }
command -v gh  >/dev/null 2>&1 || { echo "gh (GitHub CLI) is not installed. See https://cli.github.com" >&2; exit 1; }

if ! gh auth status >/dev/null 2>&1; then
  echo "You're not logged in to gh. Run 'gh auth login' first." >&2
  exit 1
fi

# Make sure we're at the project root (the folder containing this scripts/ dir).
cd "$(dirname "${BASH_SOURCE[0]}")/.."

if [ ! -f ".gitignore" ]; then
  cat > .gitignore << 'GITIGNORE_EOF'
venv/
__pycache__/
*.pyc
instance/
.env
GITIGNORE_EOF
  echo "Created .gitignore"
fi

if [ ! -d ".git" ]; then
  git init -b main
  echo "Initialized a new git repository."
fi

git add -A
if ! git diff --cached --quiet; then
  git commit -m "Book Shelf: ${REPO_NAME}"
else
  echo "Nothing new to commit."
fi

if git remote get-url origin >/dev/null 2>&1; then
  echo "Remote 'origin' already set — pushing to it."
  git push -u origin "$(git branch --show-current)"
else
  echo "Creating GitHub repo '${REPO_NAME}' (${VISIBILITY}) and pushing..."
  gh repo create "${REPO_NAME}" "--${VISIBILITY}" --source=. --remote=origin --push
fi

echo
echo "Done. Repo URL:"
gh repo view --json url -q .url