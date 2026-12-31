#!/bin/bash
# Make score-to-stand.skill from plugin/skills/score-to-stand, for a release, and the same package as score-to-stand.zip.
#   tools/pack.sh [OUT.skill]
# Write the new date into plugin/skills/score-to-stand/VERSION first.
# Attach both files to the release on GitHub under exactly these names: the download links in the README
# (releases/latest/download/...) go by the name. They find the newest release that is NOT marked "pre-release".
set -e
cd "$(dirname "$0")/.."
# An app refuses a skill whose header is not readable YAML: a colon and a space inside an unquoted value are enough.
python3 - <<'CHECK'
import sys
head = open("plugin/skills/score-to-stand/SKILL.md", encoding="utf-8").read().split("---")[1].strip().splitlines()
bad = [l[:60] for l in head if ": " not in l or ": " in l.split(": ", 1)[1] or " #" in l or "<" in l or ">" in l or len(l) > 1020]
if bad:
    sys.exit("SKILL.md: this line of the header would be refused: %s ..." % bad[0])
CHECK
version="$(cat plugin/skills/score-to-stand/VERSION)"
grep -q "\"version\": \"$version\"" plugin/.claude-plugin/plugin.json || { echo "plugin/.claude-plugin/plugin.json names another version than VERSION ($version)"; exit 1; }
out="$(pwd)/score-to-stand.skill"
[ -n "$1" ] && out="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
cp -r plugin/skills/score-to-stand "$tmp/"
cp LICENSE "$tmp/score-to-stand/"
rm -f "$tmp/score-to-stand/scripts/README.md"
find "$tmp" -name __pycache__ -prune -exec rm -rf {} +
rm -f "$out" "${out%.skill}.zip"
(cd "$tmp" && find score-to-stand -type f | LC_ALL=C sort | zip -X -q "$tmp/package.zip" -@)
cp "$tmp/package.zip" "$out"
cp "$tmp/package.zip" "${out%.skill}.zip"
echo "$out and .zip: version $(cat plugin/skills/score-to-stand/VERSION), $(unzip -Z1 "$out" | wc -l) files"
