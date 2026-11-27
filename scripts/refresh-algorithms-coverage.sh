#!/usr/bin/env bash
set -euo pipefail

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo_root=$(CDPATH= cd -- "$script_dir/.." && pwd)
audit_dir=$(mktemp -d /tmp/learn-algorithms-coverage.XXXXXX)

cleanup() {
  case "$audit_dir" in
    /tmp/learn-algorithms-coverage.*) rm -rf -- "$audit_dir" ;;
    *) printf 'Refusing to remove unexpected temp path: %s\n' "$audit_dir" >&2 ;;
  esac
}
trap cleanup EXIT

curl -L --fail --silent --show-error \
  "https://r.jina.ai/https://www.coursera.org/learn/algorithms-part1" \
  -o "$audit_dir/part1.md"
curl -L --fail --silent --show-error \
  "https://r.jina.ai/https://www.coursera.org/learn/algorithms-part2" \
  -o "$audit_dir/part2.md"
curl -L --fail --silent --show-error \
  "https://r.jina.ai/https://algs4.cs.princeton.edu/lectures/" \
  -o "$audit_dir/lectures.md"

mkdir -p "$audit_dir/slides"
grep -oE 'https://algs4\.cs\.princeton\.edu/lectures/keynote/[^)]*\.pdf' \
  "$audit_dir/lectures.md" |
  grep -v -- '-2x2' |
  sort -u > "$audit_dir/slide-urls.txt"

printf '%s\n' \
  "https://algs4.cs.princeton.edu/lectures/keynote/00Intro.pdf" \
  "https://algs4.cs.princeton.edu/lectures/keynote/35SearchingApplications.pdf" \
  >> "$audit_dir/slide-urls.txt"
sort -u -o "$audit_dir/slide-urls.txt" "$audit_dir/slide-urls.txt"

while IFS= read -r url; do
  file_name=${url##*/}
  base_name=${file_name%.pdf}
  curl -L --fail --silent --show-error "$url" -o "$audit_dir/slides/$file_name"
  pdftotext -layout "$audit_dir/slides/$file_name" "$audit_dir/$base_name.txt"
done < "$audit_dir/slide-urls.txt"

node "$script_dir/build-algorithms-coverage.mjs" \
  --source-dir "$audit_dir" \
  --repo-root "$repo_root" \
  --captured-on "$(date -u +%F)"

node -e '
const audit = require(process.argv[1]);
const value = audit.validations;
const valid =
  value.modules_registered === 27 &&
  value.coursera_items_registered > 0 &&
  value.slide_pdfs === 26 &&
  value.physical_slide_pages > 0 &&
  value.empty_extracted_slide_pages === 0 &&
  value.all_modules_have_slide_sources;
if (!valid) {
  console.error(JSON.stringify(value, null, 2));
  process.exit(1);
}
console.log("Algorithms coverage audit: PASS");
' "$repo_root/curriculum/algorithms-princeton/source-inventory/AUDIT.json"
