#!/usr/bin/env bash
# Print the patch path that matches an AFFiNE tag. Exit 1 if unknown.
set -euo pipefail
TAG="${1:?usage: select_patch.sh <tag>}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
case "$TAG" in
  v0.27.4)
    echo "$ROOT/patches/no-play-v0.27.4.patch"
    ;;
  v0.27.5-beta.4)
    echo "$ROOT/patches/no-play-v0.27.5-beta.4.patch"
    ;;
  *)
    # Heuristic: betas use beta.4-line patch; stables near 0.27.4 use that patch.
    if [[ "$TAG" == v0.27.5-beta.* ]]; then
      echo "$ROOT/patches/no-play-v0.27.5-beta.4.patch"
      echo "warning: using no-play-v0.27.5-beta.4.patch for $TAG; run git apply --check" >&2
    elif [[ "$TAG" == v0.27.4* ]]; then
      echo "$ROOT/patches/no-play-v0.27.4.patch"
      echo "warning: using no-play-v0.27.4.patch for $TAG; run git apply --check" >&2
    else
      echo "no known no-play patch for tag $TAG" >&2
      exit 1
    fi
    ;;
esac
