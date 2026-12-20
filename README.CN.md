# LuCI App AdGuard Home

[![Build & Release](https://img.shields.io/github/actions/workflow/status/Ra1nify/luci-app-adguardhome/build.yml?style=for-the-badge&logo=GitHub)](https://github.com/Ra1nify/luci-app-adguardhome/actions/workflows/build.yml)
[![Lint](https://img.shields.io/github/actions/workflow/status/Ra1nify/luci-app-adguardhome/lint.yml?style=for-the-badge&logo=GitHub)](https://github.com/Ra1nify/luci-app-adguardhome/actions/workflows/lint.yml)

AdGuard Home 的 LuCI 界面 - 基于 DNS 的广告和跟踪阻止程序，保护您网络上的所有设备。

本仓库是个人维护的 fork，定位是 **AdGuard Home 核心之外的看门狗插件**：只管服务生命周期、核心更新、工作模式、备份恢复，以及少量路由器侧的便利功能。核心 Web 界面已经做得很好的部分（用户、过滤规则、DNS 设置、查询日志）保留在核心界面里，不再重复实现。

[English README](README.md)

可从 [Releases](https://github.com/Ra1nify/luci-app-adguardhome/releases) 下载 `.ipk` 和 `.apk`，也可以本地构建（见 [构建](#构建)）。

## 功能特点

- JS 服务页面：**服务 / 核心 / 路径 / 备份 / 原始配置 / 日志**，顶部状态卡显示版本、运行状态、工作模式和核心 Web 入口
- 工作模式：`off`（关闭）、`standalone`（仅核心）、`redirect`（53 端口重定向到 AdGuard Home）、`upstream`（作为 dnsmasq 上游）、`exchange`（AdGuard Home 接管 53 端口）
- 核心管理器：从 GitHub 发布下载/更新核心，可选 GitHub 镜像/代理（含延迟与速度测试），按发布元数据的 SHA-256 校验，可选 UPX 压缩
- **设备名可见性**一键配置：不开 IPv6 也能在 AdGuard Home 中以 DHCP 主机名显示局域网设备（包括链路本地 IPv6 设备），路由器本身显示为 `router.lan`
- IPv6 主机同步（`sync_hosts6`）：把链路本地 IPv6 邻居按 MAC 映射到 DHCP 主机名写入 `/etc/hosts`，邻居过期后映射仍保留
- 原始 YAML 编辑器（带校验）：保存前先用核心二进制做语法校验
- 备份/恢复：导出/导入工作目录文件，导入前有预览，旧格式备份会自动迁移
- 运行日志查看器（正序/倒序、下载、清空），按浏览器本地时区自动更新时间
- 路径可配置：可执行文件、配置文件、工作目录、日志文件；开机等待网络；关机时备份工作目录
- 旧版配置在服务启停时自动迁移

## 依赖

- `lua`、`ca-bundle`、`luci-compat`、`luci-lua-runtime`、`curl`（或 `wget`）
- `upx` 和 `xz`（可选，用于核心压缩）

插件会在有可用软件源时自动用 `apk` 或 `opkg` 安装缺失依赖；否则请在编译固件时包含这些包。

## 构建

零 SDK 构建（纯 Python 3 标准库，不需要 OpenWrt SDK）：

```sh
python3 scripts/build_apk.py --format both   # dist/*.apk（OpenWrt 25.12+）和 dist/*.ipk（opkg）
```

它会打包 `root/`、`luasrc/`、`htdocs/`，把 zh_Hans/zh_Hant 的 `.po` 编译为 `.lmo`，把 CRLF 归一化为 LF，并保留 git 中的可执行位。若存在 `dev/adguardhome-apk.rsa`（已被 gitignore），APK 会用它签名；`--no-sign` 可强制打未签名包。

CI（`.github/workflows/build.yml`，与 luci-app-leigod 同款）会检查 shell/JS/Lua、运行 `tests/` 下的测试、构建两种格式，并在 `v*` 标签时发布 GitHub Release。设置 `APK_SIGN_KEY` secret（PEM 私钥）即可打出签名 APK。

编译固件时，把代码克隆到软件包路径并选为 `y` 或 `m` 即可。

## 已知问题

- `db` 数据库不能放在不支持 `mmap` 的文件系统，如 `jffs2` 和 `data-stk-oo`，请修改工作目录；若检测到 `jffs2`，插件会自动将数据库软链接到 `/tmp`，但重启后将丢失 DNS 数据库
- 如发现大量来自 `127.0.0.1` 的 localhost 查询，问题原因可能是 DDNS 插件。如不使用 DDNS，请移除或注释 `/etc/hotplug.d/iface/95-ddns`

## 使用方法

- 安装发布的 `.apk`/`.ipk`，或按上面从源码构建
- 用户、过滤规则和 DNS 设置请在 AdGuard Home 核心 Web 界面中管理（地址见页面顶部状态卡）

## 关于压缩

使用 `upx` 压缩核心二进制在存储受限的设备上很有用。但如果文件系统本身支持压缩（如 `jffs2`），再用 `upx` 可能节省有限；压缩也是用 RAM 换 ROM，运行时内存占用会增加。

## OpenClash 组合方法

OpenClash 等代理插件通常也包含 DNS 重定向功能，与 AdGuard Home 组合时需要注意避免冲突：

1. 关闭代理插件的 DNS 重定向，避免改动 dnsmasq 设置或与防火墙规则冲突。
2. 记录代理插件提供的 DNS 服务器地址和端口，例如 OpenClash 默认 7874。
3. 把 AdGuard Home 的上游 DNS 设置为代理插件的 DNS 地址端口，例如 `127.0.0.1:7874`。
4. 在 AdGuard Home 插件中启用重定向类工作模式（`redirect` 或 `exchange`）。

## 截图

中文界面示例：
![基础设置 - LuCI](screenshots/1.png)
![核心设置 - LuCI](screenshots/2.png)
![手动设置 - LuCI](screenshots/3.png)
![日志 - LuCI](screenshots/4.png)
