#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""
build_apk.py - Zero-SDK APK v2 and IPK builder for luci-app-adguardhome.

  - OpenWrt 25.12+ APK v2 (--format apk)
  - OpenWrt opkg IPK     (--format ipk / --format both)
  - Pure Python 3 standard library (+ optional openssl for signing);
    no OpenWrt SDK required.
  - Normalizes CRLF -> LF for text files when built from a Windows checkout.
  - Compiles po/zh_Hans and po/zh_Hant into LuCI .lmo via build_lmo.py.
"""
import argparse
import gzip
import hashlib
import io
import os
import shutil
import struct
import subprocess
import sys
import tarfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_lmo import entries_to_lmo, parse_po_text  # noqa: E402

TEXT_EXTENSIONS = {".sh", ".js", ".json", ".po", ".lua", ".txt", ".md", ".uc"}
TEXT_BASENAMES = {"AdGuardHome"}
DEFAULT_SIGN_KEY = os.path.join("dev", "adguardhome-apk.rsa")
EXTRA_DEPS = ["curl", "libc", "luci-compat", "luci-lua-runtime"]

PRE_INSTALL = """#!/bin/sh
[ -n "${IPKG_INSTROOT}" ] && exit 0
uci -q batch <<-EOF >/dev/null 2>&1
\tdelete ucitrack.@AdGuardHome[-1]
\tadd ucitrack AdGuardHome
\tset ucitrack.@AdGuardHome[-1].init=AdGuardHome
\tcommit ucitrack
EOF
rm -f /tmp/luci-indexcache
exit 0
"""

POST_INSTALL = """#!/bin/sh
[ -n "${IPKG_INSTROOT}" ] && exit 0
/etc/init.d/AdGuardHome enable >/dev/null 2>&1
work_mode=$(uci -q get AdGuardHome.AdGuardHome.work_mode 2>/dev/null)
if [ -z "$work_mode" ]; then
\tif [ "$(uci -q get AdGuardHome.AdGuardHome.enabled 2>/dev/null)" = "1" ]; then
\t\twork_mode="on"
\telse
\t\twork_mode="off"
\tfi
fi
if [ "$work_mode" != "off" ]; then
\t/etc/init.d/AdGuardHome reload >/dev/null 2>&1
fi
rm -f /tmp/luci-indexcache
rm -rf /tmp/luci-modulecache/*
exit 0
"""

PRE_DEINSTALL = """#!/bin/sh
[ -n "${IPKG_INSTROOT}" ] && exit 0
uci -q batch <<-EOF >/dev/null 2>&1
\tdelete ucitrack.@AdGuardHome[-1]
\tcommit ucitrack
EOF
rm -rf /tmp/luci-modulecache/*
exit 0
"""


def parse_makefile(path):
    meta = {}
    if not os.path.isfile(path):
        return meta
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if ":=" in line:
                k, v = line.split(":=", 1)
                meta[k.strip()] = v.strip()
            elif "=" in line:
                k, v = line.split("=", 1)
                meta[k.strip()] = v.strip()
    return meta


def read_normalized(disk_path):
    with open(disk_path, "rb") as fh:
        data = fh.read()
    ext = os.path.splitext(disk_path)[1].lower()
    base = os.path.basename(disk_path)
    if ext in TEXT_EXTENSIONS or base in TEXT_BASENAMES:
        data = data.replace(b"\r\n", b"\n")
    return data


def git_exec_modes(src_root):
    modes = {}
    try:
        out = subprocess.run(
            ["git", "-C", src_root, "ls-files", "-s"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False,
        ).stdout.decode("utf-8", errors="replace")
    except Exception:
        return modes
    for line in out.splitlines():
        parts = line.split(None, 3)
        if len(parts) == 4 and parts[0] in ("100755", "100644"):
            modes[parts[3]] = 0o755 if parts[0] == "100755" else 0o644
    return modes


def collect_package_inputs(src_root):
    meta = parse_makefile(os.path.join(src_root, "Makefile"))
    pkg_name = meta.get("PKG_NAME", "luci-app-adguardhome")
    pkg_desc = meta.get("LUCI_DESCRIPTION", meta.get("LUCI_TITLE", "LuCI app for AdGuard Home"))
    pkg_license = meta.get("PKG_LICENSE", "Apache-2.0")

    deps = []
    for token in meta.get("LUCI_DEPENDS", "").split():
        token = token.lstrip("+").strip()
        if not token or token == "\\" or ":" in token or token.startswith("!"):
            continue
        if token not in deps:
            deps.append(token)
    for dep in EXTRA_DEPS:
        if dep not in deps:
            deps.append(dep)

    exec_modes = git_exec_modes(src_root)

    def mode_for(repo_rel, arcname):
        if repo_rel in exec_modes:
            return exec_modes[repo_rel]
        if arcname == "etc/init.d/AdGuardHome":
            return 0o755
        if arcname.startswith("usr/share/AdGuardHome/") and arcname.endswith(".sh"):
            return 0o755
        return 0o644

    entries = []
    for top, arc_prefix in (("root", ""), ("luasrc", "usr/lib/lua/luci/"), ("htdocs", "www/")):
        base = os.path.join(src_root, top)
        if not os.path.isdir(base):
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames.sort()
            for name in sorted(filenames):
                disk_path = os.path.join(dirpath, name)
                rel = os.path.relpath(disk_path, base).replace(os.sep, "/")
                arcname = arc_prefix + rel
                repo_rel = f"{top}/{rel}"
                entries.append((arcname, read_normalized(disk_path), mode_for(repo_rel, arcname)))

    for po_rel, arc_names in (
        ("po/zh_Hans/AdGuardHome.po", ["AdGuardHome.zh-cn.lmo", "AdGuardHome.zh_Hans.lmo"]),
        ("po/zh_Hant/AdGuardHome.po", ["AdGuardHome.zh-tw.lmo", "AdGuardHome.zh_Hant.lmo"]),
    ):
        po_path = os.path.join(src_root, po_rel)
        if os.path.isfile(po_path):
            lmo_bytes, _ = entries_to_lmo(parse_po_text(read_normalized(po_path).decode("utf-8")))
            for arc_name in arc_names:
                entries.append((f"usr/lib/lua/luci/i18n/{arc_name}", lmo_bytes, 0o644))

    entries.sort(key=lambda e: e[0])
    post_install = POST_INSTALL.encode("utf-8")
    pre_install = PRE_INSTALL.encode("utf-8")
    pre_deinstall = PRE_DEINSTALL.encode("utf-8")
    return pkg_name, pkg_desc, pkg_license, deps, entries, pre_install, post_install, pre_deinstall


def add_bytes_to_tar(tf, arcname, content, mode=0o644, mtime=0, with_apk_sha1=False):
    info = tarfile.TarInfo(name=arcname)
    info.size = len(content)
    info.mode = mode
    info.mtime = mtime
    info.type = tarfile.REGTYPE
    info.uid = 0
    info.gid = 0
    info.uname = "root"
    info.gname = "root"
    if with_apk_sha1:
        sha1_hex = hashlib.sha1(content).hexdigest()
        info.pax_headers = {
            "APK-TOOLS.checksum.SHA1": sha1_hex,
            "xattr.APK-TOOLS.checksum.SHA1": sha1_hex,
        }
    tf.addfile(info, io.BytesIO(content))


def make_data_gz(entries, mtime=0):
    raw_buf = io.BytesIO()
    with tarfile.open(fileobj=raw_buf, mode="w", format=tarfile.PAX_FORMAT) as tf:
        seen_dirs = set()

        def ensure_dir(arc_dir):
            parts = arc_dir.strip("/.").split("/")
            for i in range(len(parts)):
                d = "/".join(parts[: i + 1])
                if d and d not in seen_dirs:
                    di = tarfile.TarInfo(name=d)
                    di.type = tarfile.DIRTYPE
                    di.mode = 0o755
                    di.mtime = mtime
                    di.uid = di.gid = 0
                    di.uname = di.gname = "root"
                    tf.addfile(di)
                    seen_dirs.add(d)

        for arcname, content, mode in entries:
            ensure_dir(os.path.dirname(arcname))
            add_bytes_to_tar(tf, arcname, content, mode=mode, mtime=mtime, with_apk_sha1=True)

    gz_buf = io.BytesIO()
    with gzip.GzipFile(fileobj=gz_buf, mode="wb", mtime=0, compresslevel=9) as gz:
        gz.write(raw_buf.getvalue())
    return gz_buf.getvalue()


def make_control_gz(control_files, mtime=0):
    raw_buf = io.BytesIO()
    with tarfile.open(fileobj=raw_buf, mode="w") as tf:
        for arcname, content, mode in control_files:
            add_bytes_to_tar(tf, arcname, content, mode=mode, mtime=mtime, with_apk_sha1=False)

    raw_bytes = raw_buf.getvalue()
    end = len(raw_bytes)
    while end >= 512 and raw_bytes[end - 512:end] == b"\x00" * 512:
        end -= 512
    raw_bytes = raw_bytes[:end]

    gz_buf = io.BytesIO()
    with gzip.GzipFile(fileobj=gz_buf, mode="wb", mtime=0, compresslevel=9) as gz:
        gz.write(raw_bytes)
    return gz_buf.getvalue()


def resolve_sign_key(src_root, sign_key_arg, no_sign):
    if no_sign:
        return ""
    cand = sign_key_arg.strip() if sign_key_arg else os.path.join(src_root, DEFAULT_SIGN_KEY)
    if cand and os.path.isfile(cand):
        return cand
    return ""


def make_apk_signature_gz(ctrl_gz, key_path):
    openssl_bin = shutil.which("openssl")
    if not openssl_bin:
        raise RuntimeError("Signing key found but 'openssl' executable is not on PATH")
    key_base = os.path.basename(key_path)
    pub_name = key_base if key_base.endswith(".pub") else (key_base + ".pub")
    sig_member = f".SIGN.RSA256.{pub_name}"

    proc = subprocess.run(
        [openssl_bin, "dgst", "-sha256", "-sign", key_path],
        input=ctrl_gz,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"openssl signing failed: {err}")

    sig_gz = make_control_gz([(sig_member, proc.stdout, 0o644)], mtime=0)
    return sig_gz, pub_name


def build_apk(src_root, version, release, out_dir, build_date, sign_key=""):
    pkg_name, pkg_desc, pkg_license, deps, entries, pre_install, post_install, pre_deinstall = \
        collect_package_inputs(src_root)
    pkg_ver = f"{version}-r{release}"
    installed_size = sum(len(c) for _, c, _ in entries)
    data_gz = make_data_gz(entries, mtime=0)
    data_sha256 = hashlib.sha256(data_gz).hexdigest()

    pkginfo_lines = [
        "# Generated by build_apk.py",
        f"pkgname = {pkg_name}",
        f"pkgver = {pkg_ver}",
        "arch = noarch",
        f"size = {installed_size}",
        f"pkgdesc = {pkg_desc}",
        f"license = {pkg_license}",
        f"builddate = {build_date}",
        f"datahash = {data_sha256}",
        f"provides = {pkg_name}-any",
    ] + [f"depend = {d}" for d in deps]
    pkginfo = ("\n".join(pkginfo_lines) + "\n").encode("utf-8")

    ctrl_gz = make_control_gz(
        [
            (".PKGINFO", pkginfo, 0o644),
            (".pre-install", pre_install, 0o755),
            (".post-install", post_install, 0o755),
            (".pre-deinstall", pre_deinstall, 0o755),
        ],
        mtime=0,
    )

    sig_gz = b""
    pub_name = ""
    if sign_key:
        sig_gz, pub_name = make_apk_signature_gz(ctrl_gz, sign_key)

    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, f"{pkg_name}_{version}_noarch.apk")
    payload = sig_gz + ctrl_gz + data_gz
    with open(out_path, "wb") as fh:
        fh.write(payload)

    if sig_gz:
        gzip.decompress(sig_gz)
    gzip.decompress(ctrl_gz)
    gzip.decompress(data_gz)
    apk_sha256 = hashlib.sha256(payload).hexdigest()

    print(f"[OK] Built {out_path}")
    print(f"     Signed  : {'YES (RSA256: ' + pub_name + ')' if sig_gz else 'NO (unsigned / unauth)'}")
    print(f"     Files   : {len(entries)} (installed {installed_size} bytes)")
    print(f"     DataSHA : {data_sha256}")
    print(f"     APK SHA : {apk_sha256}")
    return out_path


def _make_standard_tar_gz(files, mtime=0):
    raw_buf = io.BytesIO()
    with tarfile.open(fileobj=raw_buf, mode="w", format=tarfile.GNU_FORMAT) as tf:
        for arcname, content, mode in files:
            add_bytes_to_tar(tf, arcname, content, mode=mode, mtime=mtime, with_apk_sha1=False)
    gz_buf = io.BytesIO()
    with gzip.GzipFile(fileobj=gz_buf, mode="wb", mtime=0, compresslevel=9) as gz:
        gz.write(raw_buf.getvalue())
    return gz_buf.getvalue()


def build_ipk(src_root, version, release, out_dir):
    pkg_name, pkg_desc, pkg_license, deps, entries, pre_install, post_install, pre_deinstall = \
        collect_package_inputs(src_root)
    pkg_ver = f"{version}-{release}"
    installed_size = sum(len(c) for _, c, _ in entries)

    data_entries = [(f"./{arc}", content, mode) for arc, content, mode in entries]
    data_gz = _make_standard_tar_gz(data_entries, mtime=0)

    control_text = (
        f"Package: {pkg_name}\n"
        f"Version: {pkg_ver}\n"
        f"Depends: {', '.join(deps)}\n"
        "Section: luci\n"
        "Category: LuCI\n"
        "Architecture: all\n"
        f"Installed-Size: {installed_size}\n"
        f"License: {pkg_license}\n"
        f"Provides: {pkg_name}-any\n"
        f"Description: {pkg_desc}\n"
    ).encode("utf-8")

    conffiles = b"/etc/config/AdGuardHome\n"
    ctrl_gz = _make_standard_tar_gz(
        [
            ("./control", control_text, 0o644),
            ("./conffiles", conffiles, 0o644),
            ("./preinst", pre_install, 0o755),
            ("./postinst", post_install, 0o755),
            ("./prerm", pre_deinstall, 0o755),
        ],
        mtime=0,
    )

    ipk_bytes = _make_standard_tar_gz(
        [
            ("./debian-binary", b"2.0\n", 0o644),
            ("./data.tar.gz", data_gz, 0o644),
            ("./control.tar.gz", ctrl_gz, 0o644),
        ],
        mtime=0,
    )

    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, f"{pkg_name}_{pkg_ver}_all.ipk")
    with open(out_path, "wb") as fh:
        fh.write(ipk_bytes)

    ipk_sha256 = hashlib.sha256(ipk_bytes).hexdigest()
    print(f"[OK] Built {out_path}")
    print(f"     Files   : {len(entries)} (installed {installed_size} bytes)")
    print(f"     IPK SHA : {ipk_sha256}")
    return out_path


def main():
    src_root = os.path.dirname(os.path.abspath(__file__))
    src_root = os.path.dirname(src_root) if os.path.basename(src_root) == "scripts" else src_root
    meta = parse_makefile(os.path.join(src_root, "Makefile"))

    parser = argparse.ArgumentParser(description="Build OpenWrt APK v2 / IPK package for luci-app-adguardhome")
    parser.add_argument("--version", default=meta.get("PKG_VERSION", "1.0.0"))
    parser.add_argument("--release", default=meta.get("PKG_RELEASE", "1"))
    parser.add_argument("--format", default="apk", choices=["apk", "ipk", "both"], help="Package format (default: apk)")
    parser.add_argument("--output", default="dist")
    parser.add_argument("--sign-key", default="", help="RSA private key PEM for APK signing (auto-detects dev/adguardhome-apk.rsa)")
    parser.add_argument("--no-sign", action="store_true", help="Force building unsigned APK even if dev/adguardhome-apk.rsa exists")
    args = parser.parse_args()

    build_date = int(os.environ.get("SOURCE_DATE_EPOCH", str(int(time.time()))))
    out_dir = os.path.join(src_root, args.output)
    sign_key = resolve_sign_key(src_root, args.sign_key, args.no_sign)

    if args.format in ("apk", "both"):
        build_apk(src_root, args.version, args.release, out_dir, build_date, sign_key=sign_key)
    if args.format in ("ipk", "both"):
        build_ipk(src_root, args.version, args.release, out_dir)


if __name__ == "__main__":
    main()
