# LuCI App AdGuard Home

[![Build & Release](https://img.shields.io/github/actions/workflow/status/Ra1nify/luci-app-adguardhome/build.yml?style=for-the-badge&logo=GitHub)](https://github.com/Ra1nify/luci-app-adguardhome/actions/workflows/build.yml)
[![Lint](https://img.shields.io/github/actions/workflow/status/Ra1nify/luci-app-adguardhome/lint.yml?style=for-the-badge&logo=GitHub)](https://github.com/Ra1nify/luci-app-adguardhome/actions/workflows/lint.yml)

A LuCI interface for managing AdGuard Home - a DNS-based ad and tracker blocker that protects all devices on your network.

This is a personal fork maintained as a **watchdog around the AdGuard Home core**: service lifecycle, core updates, work modes, backup/restore, and a few router-side conveniences. Anything the core's own web UI already does well (users, filters, DNS settings, query log) stays in the core UI and is not duplicated here.

[中文 README](README.CN.md)

Download `.ipk` and `.apk` from [Releases](https://github.com/Ra1nify/luci-app-adguardhome/releases), or build them locally (see [Build](#build)).

## Features

- JS service pages: **Service / Core / Paths / Backup / Raw Config / Log**, with a status header (version, running state, work mode, web UI entry)
- Work modes: `off`, `standalone` (core only), `redirect` (port 53 redirected to AdGuard Home), `upstream` (AdGuard Home as dnsmasq upstream), `exchange` (AdGuard Home takes port 53)
- Core manager: download/update the core from GitHub releases, optional GitHub mirror/proxy with latency and speed tests, SHA-256 verified against the release metadata, optional UPX compression
- **Device name visibility** one-click setup: makes LAN clients show their DHCP hostnames in AdGuard Home (also for link-local IPv6 clients) without disabling IPv6; the router itself shows as `router.lan`
- IPv6 hosts sync (`sync_hosts6`): maps link-local IPv6 neighbors to DHCP hostnames in `/etc/hosts`, sticky across neighbor expiry
- Raw YAML editor with validation: edits go through the core binary check before being written
- Backup/restore: export/import workdir files with a preview and automatic migration of legacy archives
- Runtime log viewer (forward/reverse, download, clear), auto-updates with the local timezone
- Configurable paths: binary, config file, work directory, log file; waits for network on boot; workdir backup on shutdown
- Legacy config migration runs automatically at service start/stop

## Dependencies

- `lua`, `ca-bundle`, `luci-compat`, `luci-lua-runtime`, `curl` (or `wget`)
- `upx` and `xz` (optional, for core compression)

The plugin installs missing dependencies with `apk` or `opkg` automatically when a package source is available; otherwise include them in the firmware build.

## Build

Zero-SDK build (pure Python 3 standard library, no OpenWrt SDK needed):

```sh
python3 scripts/build_apk.py --format both   # dist/*.apk (OpenWrt 25.12+) and dist/*.ipk (opkg)
```

It packages `root/`, `luasrc/`, `htdocs/`, compiles the zh_Hans/zh_Hant `.po` files to `.lmo`, normalizes CRLF to LF, and preserves executable bits from git. If `dev/adguardhome-apk.rsa` exists (gitignored), the APK is signed with it; `--no-sign` forces an unsigned build.

CI (`.github/workflows/build.yml`, same shape as luci-app-leigod) lints shell/JS/Lua, runs the tests under `tests/`, builds both formats, and publishes a GitHub Release on `v*` tags. Set the `APK_SIGN_KEY` secret to the PEM private key to get signed APKs.

For firmware builds, clone into the package feed and select the package as `y` or `m` as usual.

## Known Issues

- The database doesn't support filesystems without `mmap` (such as `jffs2` and `data-stk-oo`). Change the work directory in that case; if `jffs2` is detected, the app links the databases to `/tmp`, but the DNS database will be lost after reboot
- If you find many localhost queries from `127.0.0.1`, the DDNS plugin might be the cause. If you don't use DDNS, please remove or comment out `/etc/hotplug.d/iface/95-ddns`

## Usage

- Install the release `.apk`/`.ipk`, or build from source as above
- Users, filtering rules, and DNS settings are managed in the AdGuard Home core web UI (see the status header for its address)

## About Compression

Compressing the core binary with `upx` is useful on devices with limited storage. Note that if the filesystem already supports compression (like `jffs2`), using `upx` may not save much space. Also, compression trades RAM for ROM space, which consumes more memory during runtime.

## OpenClash Combination Methods

OpenClash and other proxy plugins often include DNS redirection features. When used with AdGuard Home, careful configuration is needed to avoid conflicts:

1. Disable DNS redirection in the proxy plugin to avoid modifying `dnsmasq` settings or firewall rules that may conflict.
2. Record the DNS server address and port provided by the proxy plugin, e.g., OpenClash's default port is 7874.
3. Set AdGuard Home's upstream DNS to the proxy plugin's DNS server address and port, e.g., `127.0.0.1:7874`.
4. Enable DNS redirection in AdGuard Home (work mode `redirect` or `exchange`).

## Screenshots

Example in zh-cn:
![Basic Settings - LuCI](screenshots/1.png)
![Core Settings - LuCI](screenshots/2.png)
![Manual Config - LuCI](screenshots/3.png)
![Log - LuCI](screenshots/4.png)
