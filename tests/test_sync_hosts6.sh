#!/bin/sh
# Behaviour tests for sync_hosts6.sh.  Run from the repository root:
#   sh tests/test_sync_hosts6.sh
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd)
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

mkdir -p "$WORK/bin"
for stub in killall uci; do
	printf '#!/bin/sh\nexit 0\n' > "$WORK/bin/$stub"
	chmod +x "$WORK/bin/$stub"
done
export PATH="$WORK/bin:$PATH"

cat > "$WORK/leases" <<'EOF'
1798295698 e2:f5:c3:26:c1:e1 192.168.10.30 OnePlus-Ace-5 01:e2:f5:c3:26:c1:e1
1798269555 04:7c:16:42:d5:49 192.168.10.32 UOB 01:04:7c:16:42:d5:49
1798273339 6e:d7:8a:20:e9:99 192.168.10.11 Ame-no-Tab-S10 01:6e:d7:8a:20:e9:99
EOF
cat > "$WORK/neigh_both" <<'EOF'
fe80::6cd7:8aff:fe20:e999 dev br-lan lladdr 6e:d7:8a:20:e9:99 REACHABLE
fe80::f9fb:12a3:d0e4:91b3 dev br-lan lladdr 04:7c:16:42:d5:49 STALE
fe80::dead:beef dev br-lan FAILED
EOF
cat > "$WORK/neigh_uob_only" <<'EOF'
fe80::f9fb:12a3:d0e4:91b3 dev br-lan lladdr 04:7c:16:42:d5:49 REACHABLE
EOF
printf '127.0.0.1 localhost\n' > "$WORK/hosts"

fail() {
	echo "FAIL: $1" >&2
	exit 1
}

run_sync() {
	AGH_HOSTS_FILE="$WORK/hosts" AGH_LEASES_FILE="$WORK/leases" AGH_NEIGH_FILE="$1" \
		sh "$ROOT/root/usr/share/AdGuardHome/sync_hosts6.sh"
}

run_sync "$WORK/neigh_both"
grep -q 'fe80::f9fb:12a3:d0e4:91b3 UOB.lan' "$WORK/hosts" || fail "UOB entry missing after first run"
grep -q 'fe80::6cd7:8aff:fe20:e999 Ame-no-Tab-S10.lan' "$WORK/hosts" || fail "Ame entry missing after first run"
grep -q 'dead' "$WORK/hosts" && fail "FAILED neighbor must not be mapped"

# Ame drops out of the neighbor table: the learned mapping must stick.
run_sync "$WORK/neigh_uob_only"
grep -q 'fe80::6cd7:8aff:fe20:e999 Ame-no-Tab-S10.lan' "$WORK/hosts" || fail "Ame entry lost after neighbor expiry"
grep -q 'fe80::f9fb:12a3:d0e4:91b3 UOB.lan' "$WORK/hosts" || fail "UOB entry lost"

# Clean removes the whole managed block.
AGH_HOSTS_FILE="$WORK/hosts" sh "$ROOT/root/usr/share/AdGuardHome/sync_hosts6.sh" --clean
grep -q 'agh-hosts6' "$WORK/hosts" && fail "managed block remains after --clean"
grep -q '127.0.0.1 localhost' "$WORK/hosts" || fail "localhost entry lost after clean"

echo "all sync_hosts6 tests passed"
