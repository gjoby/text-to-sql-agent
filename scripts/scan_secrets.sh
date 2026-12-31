#!/usr/bin/env bash
# Usage: ./scan_secrets.sh /path/to/repo
# Scans the working tree AND every commit for things that must not go public.
# Prints matches; exit code 1 if anything is found.
set -u
repo="${1:?give the repo path}"
cd "$repo" || exit 2
pat='(sk-ant-[A-Za-z0-9_-]{10,}|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{20,}|tvly-[A-Za-z0-9]{10,}|BEGIN (RSA|OPENSSH|EC) PRIVATE|(PASSWORD|SECRET|API_KEY|TOKEN)[A-Z_]*\s*[=:]\s*["'"'"']?[A-Za-z0-9/+_.-]{8,}|clickhouse\.cloud|\b([0-9]{1,3}\.){3}[0-9]{1,3}\b|@gmail\.com)'
found=0
echo "== working tree"
grep -rnIE "$pat" --exclude-dir=.git --exclude-dir=.venv --exclude=.env.example --exclude=scan_secrets.sh . && found=1
if [ -d .git ]; then
  echo "== files ever committed that look like secrets"
  git log --all --name-only --format= | sort -u | grep -iE '(^|/)\.env$|\.pem$|id_rsa|credentials|secrets?\.' && found=1
  echo "== every commit"
  for c in $(git rev-list --all); do
    git grep -nIE "$pat" "$c" -- . ':!.env.example' ':!scan_secrets.sh' && found=1
  done
fi
[ $found -eq 0 ] && echo "clean" || { echo "REVIEW THE MATCHES ABOVE"; exit 1; }
