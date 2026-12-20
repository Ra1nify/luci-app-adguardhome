#!/bin/sh
# Behaviour tests for agh_rewrite_local_ptr in libagh.sh.
# Run from the repository root:  sh tests/test_local_ptr.sh
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd)
. "$ROOT/root/usr/share/AdGuardHome/libagh.sh"

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

fail() {
	echo "FAIL: $1" >&2
	exit 1
}

check() {
	# check <name> <input-file> <expected-entry-count>
	agh_rewrite_local_ptr "$1" "127.0.0.1:5333" "$WORK/out.yaml"
	grep -A1 'local_ptr_upstreams:' "$WORK/out.yaml" | grep -q '127.0.0.1:5333' ||
		fail "$2: entry not present"
	count=$(awk '/local_ptr_upstreams:/{f=1;next} f&&/^    - /{n++} f&&/^  [a-z]/ {f=0} END{print n+0}' "$WORK/out.yaml")
	[ "$count" = "$3" ] || fail "$2: expected $3 entries, got $count"
}

cat > "$WORK/replace.yaml" <<'EOF'
dns:
  port: 53
  local_ptr_upstreams:
    - 192.168.10.1:1745
    - 10.0.0.53
  upstream_dns:
    - 1.1.1.1
EOF
check "$WORK/replace.yaml" "replace" 1

cat > "$WORK/missing.yaml" <<'EOF'
dns:
  port: 53
  upstream_dns:
    - 1.1.1.1
filtering:
  enabled: true
EOF
check "$WORK/missing.yaml" "insert before next section" 1
grep -q 'upstream_dns:' "$WORK/out.yaml" || fail "missing: upstream_dns lost"
grep -q 'filtering:' "$WORK/out.yaml" || fail "missing: following section lost"
grep -A1 'local_ptr_upstreams:' "$WORK/out.yaml" | grep -q '127.0.0.1:5333' ||
	fail "missing: entry not found"

cat > "$WORK/eof.yaml" <<'EOF'
http:
  address: 0.0.0.0:3000
dns:
  port: 53
EOF
check "$WORK/eof.yaml" "insert at eof" 1

echo "all local_ptr tests passed"
