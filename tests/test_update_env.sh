#!/bin/sh
# Behaviour tests for update_env.sh.  Run from the repository root:
#   sh tests/test_update_env.sh
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd)
. "$ROOT/root/usr/share/AdGuardHome/update_env.sh"

fail() {
	echo "FAIL: $1" >&2
	exit 1
}

expect_proxy() {
	got=$(normalize_update_proxy "$1" || true)
	[ "$got" = "$2" ] || fail "proxy [$1]: expected [$2], got [$got]"
}

expect_mirror() {
	got=$(normalize_update_mirror "$1")
	[ "$got" = "$2" ] || fail "mirror [$1]: expected [$2], got [$got]"
}

expect_proxy "http://127.0.0.1:7890" "http://127.0.0.1:7890"
expect_proxy "https://user:pass@host:443" "https://user:pass@host:443"
expect_proxy "socks5://10.0.0.1:1080" "socks5://10.0.0.1:1080"
expect_proxy "socks5h://10.0.0.1:1080" "socks5h://10.0.0.1:1080"
expect_proxy "" ""
expect_proxy "127.0.0.1:7890" ""
expect_proxy "ftp://127.0.0.1:21" ""
expect_proxy "http://" ""
expect_proxy "http://a b:1" ""
expect_proxy "http://host:1'; rm -rf /" ""

expect_mirror "" ""
expect_mirror "ghproxy.com" "ghproxy.com"
expect_mirror "bad/host" ""
expect_mirror "https://ghproxy.com" ""

[ "$(github_base_url ghproxy.com)" = "https://ghproxy.com/https://github.com" ] || fail "github_base_url mirror"
[ "$(github_base_url "")" = "https://github.com" ] || fail "github_base_url direct"
[ "$(github_api_base_url ghproxy.com)" = "https://ghproxy.com/https://api.github.com" ] || fail "github_api_base_url mirror"
[ "$(github_api_base_url "")" = "https://api.github.com" ] || fail "github_api_base_url direct"

echo "all update_env tests passed"
