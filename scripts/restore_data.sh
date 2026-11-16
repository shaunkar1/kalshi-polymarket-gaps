#!/usr/bin/env bash
# Download the data that is too large for git (data lake, recorded order books, large result CSVs,
# pull checkpoints and logs) from this repository's GitHub release and unpack it in place.
#
#   scripts/restore_data.sh [tag]          # default tag: data-2026-11-16
#
# Needs the GitHub CLI (`gh auth login` once) and zstd (`brew install zstd`). About 4.9 GB to download, 7.7 GB unpacked.
set -euo pipefail
cd "$(dirname "$0")/.."
TAG="${1:-data-2026-11-16}"
DL="${KPGAP_DOWNLOAD_DIR:-$PWD/data/release-download}"
mkdir -p "$DL"

gh release download "$TAG" --dir "$DL" --skip-existing
(cd "$DL" && shasum -a 256 -c SHA256SUMS)

for archive in "$DL"/kpgap-orderbooks-*.tar.zst "$DL"/kpgap-results-state-*.tar.zst; do
  zstd -dc < "$archive" | tar -xf -
done
cat "$DL"/kpgap-lake-*.tar.zst.part-* | zstd -dc | tar -xf -

echo "restored: $(du -sh data/lake | cut -f1) lake, $(du -sh data/orderbooks | cut -f1) order books"
echo "you can delete $DL now"
