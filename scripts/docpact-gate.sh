#!/bin/sh
set -eu

usage() {
  echo "Usage: scripts/docpact-gate.sh [--base <ref> | --base=<ref>] [--head <ref> | --head=<ref>]"
}

repo_root="$(git rev-parse --show-toplevel)"
cd "$repo_root"

docpact_cmd="$repo_root/scripts/docpact"
head_ref="${DOCPACT_HEAD_REF:-HEAD}"
base_ref="${DOCPACT_BASE_REF:-origin/main}"

while [ "$#" -gt 0 ]; do
  case "$1" in
    --base)
      if [ "$#" -lt 2 ]; then
        echo "Missing value for --base." >&2
        usage >&2
        exit 2
      fi
      case "$2" in
        "" | -*)
          echo "Invalid value for --base: $2" >&2
          usage >&2
          exit 2
          ;;
      esac
      base_ref="$2"
      shift 2
      ;;
    --base=*)
      base_ref="${1#--base=}"
      case "$base_ref" in
        "" | -*)
          echo "Invalid value for --base: $base_ref" >&2
          usage >&2
          exit 2
          ;;
      esac
      shift
      ;;
    --head)
      if [ "$#" -lt 2 ]; then
        echo "Missing value for --head." >&2
        usage >&2
        exit 2
      fi
      case "$2" in
        "" | -*)
          echo "Invalid value for --head: $2" >&2
          usage >&2
          exit 2
          ;;
      esac
      head_ref="$2"
      shift 2
      ;;
    --head=*)
      head_ref="${1#--head=}"
      case "$head_ref" in
        "" | -*)
          echo "Invalid value for --head: $head_ref" >&2
          usage >&2
          exit 2
          ;;
      esac
      shift
      ;;
    -h | --help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if ! base_sha="$(git merge-base "$head_ref" "$base_ref" 2>/dev/null)"; then
  echo "Could not resolve merge-base for $head_ref and $base_ref." >&2
  echo "Fetch the base ref or rerun with DOCPACT_BASE_REF=<ref>." >&2
  exit 2
fi

head_sha="$(git rev-parse "$head_ref")"
report_path="${TMPDIR:-/tmp}/docpact-gate-$$.json"
trap 'rm -f "$report_path"' EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

echo "Running docpact config validation."
"$docpact_cmd" validate-config --root "$repo_root" --strict

echo "Running docpact lint: base=$base_sha head=$head_sha."
"$docpact_cmd" lint --root "$repo_root" --base "$base_sha" --head "$head_sha" --mode enforce --output "$report_path"
