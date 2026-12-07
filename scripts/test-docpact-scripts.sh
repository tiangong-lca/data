#!/usr/bin/env bash
set -euo pipefail

# Zero-dependency regression tests for Docpact wrapper, cache builder,
# docpact-gate.sh argument handling, pre-push hook, and install-git-hooks.sh.

unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR

repo_root="$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd -P)"
tmp_base="${TMPDIR:-/tmp}"
tmp_base="${tmp_base%/}"
tmp_dir="$(mktemp -d "$tmp_base/data-docpact-tests.XXXXXX")"
tmp_dir="$(CDPATH='' cd -- "$tmp_dir" && pwd -P)"
trap 'rm -rf "$tmp_dir"' EXIT

fail() {
  echo "FAIL: $*" >&2
  exit 1
}

assert_eq() {
  local expected="$1"
  local actual="$2"
  local label="$3"
  if [ "$expected" != "$actual" ]; then
    fail "$label: expected '$expected', got '$actual'"
  fi
}

assert_contains() {
  local haystack="$1"
  local needle="$2"
  local label="$3"
  case "$haystack" in
    *"$needle"*) ;;
    *) fail "$label: expected output to contain '$needle', got: $haystack" ;;
  esac
}

assert_not_contains() {
  local haystack="$1"
  local needle="$2"
  local label="$3"
  case "$haystack" in
    *"$needle"*) fail "$label: expected output NOT to contain '$needle', got: $haystack" ;;
    *) ;;
  esac
}

make_fake_docpact() {
  local target="$1"
  local log_file="${2:-}"
  mkdir -p "$(dirname -- "$target")"
  cat > "$target" <<EOF
#!/bin/sh
set -eu
if [ "\${1:-}" = "--version" ]; then
  echo "docpact 0.1.9"
  exit 0
fi
if [ -n "$log_file" ]; then
  printf '%s\n' "\$*" >> "$log_file"
fi
exit 0
EOF
  chmod +x "$target"
}

# Build a minimal isolated git repo containing copies of the scripts & hooks.
sandbox_repo="$tmp_dir/repo"
mkdir -p "$sandbox_repo/scripts/patches" "$sandbox_repo/.githooks"
cp "$repo_root/scripts/docpact" "$sandbox_repo/scripts/"
cp "$repo_root/scripts/docpact-gate.sh" "$sandbox_repo/scripts/"
cp "$repo_root/scripts/build-docpact-0.1.9.sh" "$sandbox_repo/scripts/"
cp "$repo_root/scripts/install-git-hooks.sh" "$sandbox_repo/scripts/"
cp "$repo_root/scripts/validate-changed-xml.py" "$sandbox_repo/scripts/"
cp "$repo_root/scripts/test-docpact-scripts.sh" "$sandbox_repo/scripts/"
cp "$repo_root/scripts/patches/docpact-0.1.9-rev-list-stdin.patch" "$sandbox_repo/scripts/patches/"
cp "$repo_root/.githooks/pre-push" "$sandbox_repo/.githooks/"

git -C "$sandbox_repo" init --quiet -b main
git -C "$sandbox_repo" config user.email "test@example.com"
git -C "$sandbox_repo" config user.name "Test User"
git -C "$sandbox_repo" add .
git -C "$sandbox_repo" commit --quiet -m "base"
base_sha="$(git -C "$sandbox_repo" rev-parse HEAD)"
git -C "$sandbox_repo" update-ref refs/remotes/origin/main "$base_sha"
git -C "$sandbox_repo" checkout --quiet -b feature
printf 'change\n' > "$sandbox_repo/note.txt"
git -C "$sandbox_repo" add note.txt
git -C "$sandbox_repo" commit --quiet -m "feature commit"
head_sha="$(git -C "$sandbox_repo" rev-parse HEAD)"

echo "1. Test scripts/install-git-hooks.sh sets hooksPath and executable bits"
chmod -x \
  "$sandbox_repo/.githooks/pre-push" \
  "$sandbox_repo/scripts/docpact" \
  "$sandbox_repo/scripts/docpact-gate.sh" \
  "$sandbox_repo/scripts/build-docpact-0.1.9.sh" \
  "$sandbox_repo/scripts/validate-changed-xml.py" \
  "$sandbox_repo/scripts/test-docpact-scripts.sh"
(cd "$sandbox_repo" && sh scripts/install-git-hooks.sh >/dev/null)
assert_eq ".githooks" "$(git -C "$sandbox_repo" config core.hooksPath)" "core.hooksPath"
for exe in \
  ".githooks/pre-push" \
  "scripts/docpact" \
  "scripts/docpact-gate.sh" \
  "scripts/build-docpact-0.1.9.sh" \
  "scripts/validate-changed-xml.py" \
  "scripts/test-docpact-scripts.sh"; do
  [ -x "$sandbox_repo/$exe" ] || fail "$exe should be executable after install-git-hooks.sh"
done

echo "2. Test scripts/build-docpact-0.1.9.sh deterministic cache path and cache reuse"
xdg_cache="$tmp_dir/xdg-cache"
cache_path="$(XDG_CACHE_HOME="$xdg_cache" "$sandbox_repo/scripts/build-docpact-0.1.9.sh" --print-cache-path)"
assert_contains "$cache_path" "$xdg_cache/tiangong-data-docpact/" "cache path uses XDG_CACHE_HOME"
assert_contains "$cache_path" "d07ba8c500c6a10d90edfd7fb062018d2d3cbf96" "cache path keyed by commit"
assert_contains "$cache_path" "d4a1a3c043c1c99830930986c7bfc6f5f883d21ee945ed140d4749f8a5b017d7" "cache path keyed by patch SHA-256"

make_fake_docpact "$cache_path"
reused_path="$(XDG_CACHE_HOME="$xdg_cache" DOCPACT_SOURCE_URL="file:///nonexistent" "$sandbox_repo/scripts/build-docpact-0.1.9.sh")"
assert_eq "$cache_path" "$reused_path" "build-docpact-0.1.9.sh reuses deterministic cache"

build_parent="$tmp_dir/build-parent"
mkdir -p "$build_parent"
set +e
XDG_CACHE_HOME="$tmp_dir/miss-cache" DOCPACT_BUILD_PARENT="$build_parent" DOCPACT_SOURCE_URL="file:///nonexistent" \
  "$sandbox_repo/scripts/build-docpact-0.1.9.sh" >/dev/null 2>&1
build_fail_rc=$?
set -e
if [ "$build_fail_rc" -eq 0 ]; then
  fail "build-docpact-0.1.9.sh should fail when source URL is unreachable"
fi
leftover="$(find "$build_parent" -mindepth 1)"
assert_eq "" "$leftover" "build-docpact-0.1.9.sh cleans temporary build dirs on failure"

echo "3. Test scripts/docpact lookup order and unpatched stock rejection"
explicit_bin="$tmp_dir/explicit/docpact"
make_fake_docpact "$explicit_bin"
got_explicit="$(XDG_CACHE_HOME="$xdg_cache" DOCPACT_BIN="$explicit_bin" "$sandbox_repo/scripts/docpact" --print-bin)"
assert_eq "$explicit_bin" "$got_explicit" "DOCPACT_BIN takes highest precedence"

got_cached="$(XDG_CACHE_HOME="$xdg_cache" DOCPACT_BIN="" "$sandbox_repo/scripts/docpact" --print-bin)"
assert_eq "$cache_path" "$got_cached" "cached patched binary preferred when DOCPACT_BIN unset"

empty_cache="$tmp_dir/empty-cache"
stock_home="$tmp_dir/fake-home"
stock_bin="$stock_home/.cargo/bin/docpact"
make_fake_docpact "$stock_bin"
set +e
missing_out="$(HOME="$stock_home" CARGO_HOME="" XDG_CACHE_HOME="$empty_cache" DOCPACT_BIN="" "$sandbox_repo/scripts/docpact" --print-bin 2>&1)"
missing_rc=$?
set -e
assert_eq "127" "$missing_rc" "unpatched stock binary must not be used silently"
assert_contains "$missing_out" "scripts/build-docpact-0.1.9.sh" "missing/unpatched hint points to build script"
assert_not_contains "$missing_out" "cargo install docpact" "must not suggest stock cargo install"

echo "4. Test scripts/docpact-gate.sh flag parsing, unknown flag rejection, and missing base"
log_file="$tmp_dir/docpact.log"
logged_bin="$tmp_dir/logged/docpact"
make_fake_docpact "$logged_bin" "$log_file"

(cd "$sandbox_repo" && DOCPACT_BIN="$logged_bin" scripts/docpact-gate.sh --base origin/main --head HEAD >/dev/null)
log_content="$(cat "$log_file")"
assert_contains "$log_content" "validate-config --root $sandbox_repo --strict" "space-separated flags run validate-config"
assert_contains "$log_content" "lint --root $sandbox_repo --base $base_sha --head $head_sha --mode enforce" "space-separated flags run lint"

: > "$log_file"
(cd "$sandbox_repo" && DOCPACT_BIN="$logged_bin" scripts/docpact-gate.sh --base=origin/main --head=HEAD >/dev/null)
log_content="$(cat "$log_file")"
assert_contains "$log_content" "lint --root $sandbox_repo --base $base_sha --head $head_sha --mode enforce" "equals-syntax flags run lint"

for bad_args in \
  "--unknown" \
  "--bas origin/main" \
  "origin https://github.com/tiangong-lca/data.git" \
  "--base" \
  "--head" \
  "--base=" \
  "--head=" \
  "--base --head" \
  "--base refs/heads/does-not-exist"; do
  set +e
  # shellcheck disable=SC2086
  err_out="$(cd "$sandbox_repo" && DOCPACT_BIN="$logged_bin" scripts/docpact-gate.sh $bad_args 2>&1)"
  err_rc=$?
  set -e
  if [ "$err_rc" -ne 2 ]; then
    fail "docpact-gate.sh $bad_args should exit 2, got $err_rc ($err_out)"
  fi
done

echo "5. Test .githooks/pre-push drops raw git hook arguments"
: > "$log_file"
(cd "$sandbox_repo" && DOCPACT_BIN="$logged_bin" .githooks/pre-push origin https://github.com/tiangong-lca/data.git >/dev/null)
log_content="$(cat "$log_file")"
assert_contains "$log_content" "lint --root $sandbox_repo --base $base_sha --head $head_sha --mode enforce" "pre-push invokes docpact-gate.sh cleanly"

echo "All Docpact shell script regression tests passed."
