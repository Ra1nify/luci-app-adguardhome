-- Behaviour tests for yaml_edit.lua.  Run from the repository root:
--   lua tests/test_yaml_edit.lua
local yaml_edit = assert(loadfile("luasrc/yaml_edit.lua"))()

local y = "dns:\n  port: 53\n  bootstrap_dns:\n    - 1.1.1.1\n    - 8.8.8.8\n  upstream_mode: parallel\n"

-- Read helpers.
assert(yaml_edit.read_dns_option(y, "port") == "53", "read scalar")
assert(yaml_edit.read_dns_option(y, "upstream_mode") == "parallel", "read scalar 2")
assert(yaml_edit.read_dns_option(y, "missing") == nil, "read missing scalar")
assert(yaml_edit.read_dns_list(y, "bootstrap_dns") == "1.1.1.1\n8.8.8.8", "read list")
assert(yaml_edit.read_dns_list(y, "missing") == "", "read missing list")
assert(yaml_edit.read_dns_option("dns:\n  bind_hosts: [1.2.3.4, 5.6.7.8]\n", "bind_hosts") == "[1.2.3.4, 5.6.7.8]", "read inline list as scalar")
assert(yaml_edit.read_dns_option("dns:\n  upstream_dns_file: ''\n", "upstream_dns_file") == "", "read quoted empty value")
assert(yaml_edit.trim("  a b  ") == "a b", "trim")

-- with_loopback_ptr / ensure_loopback_client (device-name visibility setup).
local with_ptr = yaml_edit.with_loopback_ptr(
	"dns:\n  local_ptr_upstreams:\n    - 192.168.10.1:5333\n    - 10.0.0.53\n  port: 53\n",
	"127.0.0.1:5333", "192.168.10.1")
assert(yaml_edit.read_dns_list(with_ptr, "local_ptr_upstreams") == "10.0.0.53\n127.0.0.1:5333",
	"with_loopback_ptr replaces stale lan entry, keeps others")

local with_ptr2 = yaml_edit.with_loopback_ptr("dns:\n  port: 53\n", "127.0.0.1:5353", "192.168.10.1")
assert(yaml_edit.read_dns_list(with_ptr2, "local_ptr_upstreams") == "127.0.0.1:5353",
	"with_loopback_ptr inserts when missing")

local clients_yaml = "clients:\n  persistent: []\n  runtime_sources:\n    rdns: true\n"
local with_client = yaml_edit.ensure_loopback_client(clients_yaml, "router.lan")
assert(with_client:find("name: router%.lan"), "ensure_loopback_client inserts into empty list")
assert(with_client:find("127%.0%.0%.1"), "ensure_loopback_client adds loopback id")
assert(yaml_edit.ensure_loopback_client(with_client, "other.lan") == with_client,
	"ensure_loopback_client is idempotent when loopback client exists")

local existing = "clients:\n  persistent:\n    - name: router.lan\n      ids:\n        - 127.0.0.1\n        - \"::1\"\n"
assert(yaml_edit.ensure_loopback_client(existing, "relic.lan") == existing,
	"ensure_loopback_client keeps existing loopback client name")

print("all yaml_edit tests passed")
