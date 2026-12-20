# LuCI App AdGuard Home

[![Build & Release](https://img.shields.io/github/actions/workflow/status/Ra1nify/luci-app-adguardhome/build.yml?style=for-the-badge&logo=GitHub)](https://github.com/Ra1nify/luci-app-adguardhome/actions/workflows/build.yml)
[![Lint](https://img.shields.io/github/actions/workflow/status/Ra1nify/luci-app-adguardhome/lint.yml?style=for-the-badge&logo=GitHub)](https://github.com/Ra1nify/luci-app-adguardhome/actions/workflows/lint.yml)

A LuCI interface for managing AdGuard Home - a DNS-based ad and tracker blocker that protects all devices on your network.

[中文 README](README.CN.md)

Download `.ipk` and `.apk` from [Releases](https://github.com/Ra1nify/luci-app-adguardhome/releases), or build them locally (see [Build](#build)).

## Features

| Feature | Description |
|---|---|
| Service & work modes | Start/stop/reload the core; five modes (`off` / core only / redirect 53 / dnsmasq upstream / exchange port 53); status header shows version, state, mode and web UI readiness |
| Core manager | Download/update the core from GitHub releases, optional mirror/proxy with latency and speed tests, SHA-256 verification, optional UPX compression |
| Device name visibility | One-click setup: LAN clients (including link-local IPv6) show their DHCP hostnames in AdGuard Home without disabling IPv6; the router shows as `router.lan` |
| Raw config editor | Edit the core YAML in the browser; changes are written only after the core binary validates them |
| Backup & restore | Export/import the work directory with a preview; legacy archives migrate automatically |
| Log viewer | Runtime log in forward/reverse order, with download and clear, in the local timezone |

Filtering rules, users and DNS settings are managed in the AdGuard Home core web UI.

## Dependencies

- `lua`, `ca-bundle`, `luci-compat`, `luci-lua-runtime`, `curl` (or `wget`)
- `upx` and `xz` (optional, for core compression)

Missing dependencies are installed automatically (`apk`/`opkg`) when a package source is available.

## Build

```sh
python3 scripts/build_apk.py --format both   # dist/*.apk (OpenWrt 25.12+) and dist/*.ipk (opkg)
```

`dev/adguardhome-apk.rsa`, if present, signs the APK; `--no-sign` disables signing. CI (`.github/workflows/build.yml`) builds both formats and publishes a release on `v*` tags; set the `APK_SIGN_KEY` secret (PEM private key) for signed APKs.

For firmware builds, clone into the package feed and select the package as `y` or `m` as usual.

## Known Issues

- The database doesn't support filesystems without `mmap` (such as `jffs2` and `data-stk-oo`). Change the work directory in that case; if `jffs2` is detected, the app links the databases to `/tmp`, but the DNS database will be lost after reboot
- If you find many localhost queries from `127.0.0.1`, the DDNS plugin might be the cause. If you don't use DDNS, please remove or comment out `/etc/hotplug.d/iface/95-ddns`

## About Compression

UPX compression reduces on-disk size and increases runtime memory use.

## OpenClash Combination Methods

1. Disable DNS redirection in the proxy plugin.
2. Record the DNS server address and port provided by the proxy plugin, e.g., OpenClash's default port is 7874.
3. Set AdGuard Home's upstream DNS to the proxy plugin's DNS server address and port, e.g., `127.0.0.1:7874`.
4. Enable DNS redirection in AdGuard Home (work mode `redirect` or `exchange`).

## Screenshots

![Service page](screenshots/service.png)
![Core page](screenshots/core.png)
