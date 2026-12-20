# LuCI App AdGuard Home

[![Build & Release](https://img.shields.io/github/actions/workflow/status/Ra1nify/luci-app-adguardhome/build.yml?style=for-the-badge&logo=GitHub)](https://github.com/Ra1nify/luci-app-adguardhome/actions/workflows/build.yml)
[![Lint](https://img.shields.io/github/actions/workflow/status/Ra1nify/luci-app-adguardhome/lint.yml?style=for-the-badge&logo=GitHub)](https://github.com/Ra1nify/luci-app-adguardhome/actions/workflows/lint.yml)

AdGuard Home 的 LuCI 界面 - 基于 DNS 的广告和跟踪阻止程序，保护您网络上的所有设备。

[English README](README.md)

可从 [Releases](https://github.com/Ra1nify/luci-app-adguardhome/releases) 下载 `.ipk` 和 `.apk`，也可以本地构建（见 [构建](#构建)）。

## 功能特点

| 功能 | 说明 |
|---|---|
| 服务与工作模式 | 启停/重载核心；五种模式（关闭 / 仅核心 / 重定向 53 / dnsmasq 上游 / 接管 53）；顶部状态卡显示版本、状态、模式与 Web 界面就绪情况 |
| 核心管理器 | 从 GitHub 发布下载/更新核心，可选镜像/代理（含延迟与速度测试）、SHA-256 校验、可选 UPX 压缩 |
| 设备名可见性 | 一键配置：局域网设备（包括链路本地 IPv6 设备）在 AdGuard Home 中以 DHCP 主机名显示，不需要关 IPv6；路由器显示为 `router.lan` |
| 原始配置编辑器 | 在浏览器里编辑核心 YAML，校验通过才写入 |
| 备份与恢复 | 导出/导入工作目录，导入前有预览，旧格式自动迁移 |
| 日志查看器 | 正序/倒序查看、下载、清空运行日志，按本地时区显示 |

过滤规则、用户与 DNS 设置在 AdGuard Home 核心 Web 界面中管理。

## 依赖

- `lua`、`ca-bundle`、`luci-compat`、`luci-lua-runtime`、`curl`（或 `wget`）
- `upx` 和 `xz`（可选，用于核心压缩）

有可用软件源时，缺失依赖自动安装（`apk`/`opkg`）。

## 构建

```sh
python3 scripts/build_apk.py --format both   # dist/*.apk（OpenWrt 25.12+）和 dist/*.ipk（opkg）
```

存在 `dev/adguardhome-apk.rsa` 时 APK 签名；`--no-sign` 打未签名包。CI（`.github/workflows/build.yml`）构建两种格式并在 `v*` 标签时发布；设置 `APK_SIGN_KEY` secret（PEM 私钥）打签名 APK。

编译固件时，把代码克隆到软件包路径并选为 `y` 或 `m` 即可。

## 已知问题

- `db` 数据库不能放在不支持 `mmap` 的文件系统，如 `jffs2` 和 `data-stk-oo`，请修改工作目录；若检测到 `jffs2`，插件会自动将数据库软链接到 `/tmp`，但重启后将丢失 DNS 数据库
- 如发现大量来自 `127.0.0.1` 的 localhost 查询，问题原因可能是 DDNS 插件。如不使用 DDNS，请移除或注释 `/etc/hotplug.d/iface/95-ddns`

## 关于压缩

UPX 压缩减小磁盘占用，增加运行时内存占用。

## OpenClash 组合方法

1. 关闭代理插件的 DNS 重定向。
2. 记录代理插件提供的 DNS 服务器地址和端口，例如 OpenClash 默认 7874。
3. 把 AdGuard Home 的上游 DNS 设置为代理插件的 DNS 地址端口，例如 `127.0.0.1:7874`。
4. 在 AdGuard Home 插件中启用重定向类工作模式（`redirect` 或 `exchange`）。

## 截图

![服务页](screenshots/service.png)
![核心页](screenshots/core.png)
