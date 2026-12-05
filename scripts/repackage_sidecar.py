#!/usr/bin/env python3
"""Remap an AFFiNE no-play debug APK to app.affine.pro.debug for side-by-side install.

Binary AXML string-pool remap (apktool full rebuild fails on Material state_dragged attrs).
Signing password only via AFFINE_SIGNING_PASSWORD env. Never print it.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import pathlib
import shutil
import struct
import subprocess
import zipfile


EXPECTED_CERT_DEFAULT = (
    "2dd720533b6b4830d36b0a5aeafef09ff0aede36a8b0aa585cfdd5456998716f"
)


def encode_utf16_string(s: str) -> bytes:
    data = s.encode("utf-16le")
    n = len(s)
    if n > 0x7FFF:
        raise ValueError("string too long")
    return struct.pack("<H", n) + data + b"\0\0"


def parse_chunks(raw: bytes):
    assert raw[:2] == b"\x03\x00"  # RES_XML_TYPE
    pos = 8
    chunks = []
    while pos < len(raw):
        t, h, size = struct.unpack_from("<HHI", raw, pos)
        assert size >= h and pos + size <= len(raw)
        chunks.append((t, h, bytearray(raw[pos : pos + size])))
        pos += size
    assert pos == len(raw)
    return chunks


def read_pool_strings(pool: bytearray):
    _, ph, psz, count, styles, flags, start, styles_start = struct.unpack_from(
        "<HHIIIIII", pool
    )
    assert styles == 0 and styles_start == 0
    utf8 = bool(flags & 0x100)
    assert not utf8, "expected UTF-16 pool"

    def getlen(data, p):
        n = struct.unpack_from("<H", data, p)[0]
        p += 2
        if n & 0x8000:
            n = ((n & 0x7FFF) << 16) | struct.unpack_from("<H", data, p)[0]
            p += 2
        return n, p

    strings = []
    for i in range(count):
        pos = start + struct.unpack_from("<I", pool, ph + 4 * i)[0]
        n, pos = getlen(pool, pos)
        s = bytes(pool[pos : pos + n * 2]).decode("utf-16le")
        strings.append(s)
    return strings, flags, ph, start


def rebuild_pool(strings: list[str], flags: int) -> bytearray:
    flags = flags & ~1 & ~0x100
    count = len(strings)
    header_size = 28
    offsets = []
    data = bytearray()
    for s in strings:
        offsets.append(len(data))
        data += encode_utf16_string(s)
    while len(data) % 4:
        data += b"\0"
    strings_start = header_size + 4 * count
    body = bytearray()
    body += struct.pack("<HH", 0x0001, header_size)
    body += struct.pack("<I", 0)
    body += struct.pack("<II", count, 0)
    body += struct.pack("<I", flags)
    body += struct.pack("<II", strings_start, 0)
    for off in offsets:
        body += struct.pack("<I", off)
    body += data
    struct.pack_into("<I", body, 4, len(body))
    return body


def patch_manifest(
    raw: bytes,
    *,
    version_name: str,
    package: str,
    scheme: str,
    label: str,
) -> tuple[bytes, dict]:
    chunks = parse_chunks(raw)
    pool = next(c for t, h, c in chunks if t == 1)
    strings, flags, ph, start = read_pool_strings(pool)

    # Required strings from same-package AFFiNE debug APKs
    idx_ver = strings.index("0.27.4") if "0.27.4" in strings else None
    # Prefer exact known version; else find first version-like string that looks like 0.27.x
    if idx_ver is None:
        for i, s in enumerate(strings):
            if s.startswith("0.27.") and "debug" not in s and len(s) < 24:
                idx_ver = i
                break
    if idx_ver is None:
        raise SystemExit("could not find versionName string in manifest pool")

    idx_scheme = strings.index("affine")
    idx_pkg = strings.index("app.affine.pro")
    idx_perm = strings.index(
        "app.affine.pro.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION"
    )
    idx_startup = strings.index("app.affine.pro.androidx-startup")
    idx_fp = strings.index("app.affine.pro.fileprovider")
    idx_fb = strings.index("app.affine.pro.firebaseinitprovider")
    assert "app.affine.pro.MainActivity" in strings
    assert "app.affine.pro.AFFiNEApp" in strings
    assert "debuggable" in strings

    strings[idx_ver] = version_name
    strings[idx_scheme] = scheme
    strings[idx_pkg] = package
    strings[idx_perm] = f"{package}.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION"
    strings[idx_startup] = f"{package}.androidx-startup"
    strings[idx_fp] = f"{package}.fileprovider"
    strings[idx_fb] = f"{package}.firebaseinitprovider"

    idx_label = len(strings)
    strings.append(label)

    newpool = rebuild_pool(strings, flags)

    modified = []
    label_patches = 0
    for t, h, c in chunks:
        if t == 1:
            c = newpool
        elif t == 0x102:  # start element
            ns, name, astart, asz, acount = struct.unpack_from("<IIHHH", c, 16)
            el = strings[name] if name < len(strings) else None
            if el in ("application", "activity") and asz == 20:
                for i in range(acount):
                    off = 16 + astart + i * asz
                    ans, aname, rawval, size, res0, dtype, ddata = struct.unpack_from(
                        "<IIIHBBI", c, off
                    )
                    if aname < len(strings) and strings[aname] == "label" and dtype == 1:
                        struct.pack_into(
                            "<IIIHBBI",
                            c,
                            off,
                            ans,
                            aname,
                            idx_label,
                            8,
                            0,
                            0x03,
                            idx_label,
                        )
                        label_patches += 1
        modified.append(bytes(c))

    assert label_patches >= 1, f"expected to patch labels, got {label_patches}"
    manifest = bytearray(raw[:8] + b"".join(modified))
    struct.pack_into("<I", manifest, 4, len(manifest))
    return bytes(manifest), {
        "label_patches": label_patches,
        "package": strings[idx_pkg],
        "versionName": strings[idx_ver],
        "scheme": strings[idx_scheme],
        "label": strings[idx_label],
        "perm": strings[idx_perm],
        "authorities": [strings[idx_fp], strings[idx_fb], strings[idx_startup]],
    }


def find_tool(name: str, sdk_root: pathlib.Path | None) -> str:
    which = shutil.which(name)
    if which:
        return which
    if sdk_root:
        bt = sdk_root / "build-tools"
        if bt.is_dir():
            versions = sorted(
                [p for p in bt.iterdir() if p.is_dir()],
                key=lambda p: p.name,
                reverse=True,
            )
            for v in versions:
                cand = v / name
                if cand.exists():
                    return str(cand)
    raise SystemExit(f"tool not found: {name}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source-apk", required=True, type=pathlib.Path)
    ap.add_argument("--out-apk", required=True, type=pathlib.Path)
    ap.add_argument("--keystore", required=True, type=pathlib.Path)
    ap.add_argument("--key-alias", default="k")
    ap.add_argument("--package", default="app.affine.pro.debug")
    ap.add_argument("--label", default="AFFiNE Debug")
    ap.add_argument("--scheme", default="affine-debug")
    ap.add_argument("--version-name", default="0.27.4-debug")
    ap.add_argument("--work-dir", type=pathlib.Path, default=None)
    ap.add_argument("--android-sdk", type=pathlib.Path, default=None)
    ap.add_argument(
        "--expected-cert-sha256",
        default=EXPECTED_CERT_DEFAULT,
        help="If set, verify signed APK cert matches (empty to skip)",
    )
    args = ap.parse_args()

    if not args.source_apk.exists():
        raise SystemExit(f"source APK missing: {args.source_apk}")
    if not args.keystore.exists():
        raise SystemExit(f"keystore missing: {args.keystore}")
    if not os.environ.get("AFFINE_SIGNING_PASSWORD"):
        raise SystemExit("AFFINE_SIGNING_PASSWORD required")
    if args.out_apk.exists():
        raise SystemExit(f"refusing to overwrite existing out APK: {args.out_apk}")

    work = args.work_dir or (args.out_apk.parent / "sidecar-work")
    work.mkdir(parents=True, exist_ok=True)
    unsigned = work / "unsigned.apk"
    aligned = work / "aligned-unsigned.apk"
    for p in (unsigned, aligned):
        if p.exists():
            p.unlink()

    zipalign = find_tool("zipalign", args.android_sdk)
    apksigner = find_tool("apksigner", args.android_sdk)

    raw = zipfile.ZipFile(args.source_apk).read("AndroidManifest.xml")
    (work / "AndroidManifest.source.axml").write_bytes(raw)
    new_manifest, meta = patch_manifest(
        raw,
        version_name=args.version_name,
        package=args.package,
        scheme=args.scheme,
        label=args.label,
    )
    (work / "AndroidManifest.sidecar.axml").write_bytes(new_manifest)
    (work / "manifest-patch-meta.json").write_text(json.dumps(meta, indent=2) + "\n")

    with zipfile.ZipFile(args.source_apk) as src, zipfile.ZipFile(
        unsigned, "x", allowZip64=True
    ) as dst:
        for info in src.infolist():
            name = info.filename
            if name.startswith("META-INF/") and (
                name.endswith(".SF")
                or name.endswith(".RSA")
                or name.endswith(".DSA")
                or name.endswith(".EC")
                or name == "META-INF/MANIFEST.MF"
            ):
                continue
            if name == "AndroidManifest.xml":
                data = new_manifest
            elif name == "assets/capacitor.config.json":
                cfg = json.loads(src.read(name))
                cfg["appId"] = args.package
                cfg["appName"] = args.label
                data = (json.dumps(cfg, indent="\t", ensure_ascii=False) + "\n").encode()
            else:
                data = src.read(name)
            new_info = copy.copy(info)
            if name in ("AndroidManifest.xml", "assets/capacitor.config.json"):
                new_info.file_size = len(data)
                new_info.CRC = zipfile.crc32(data) & 0xFFFFFFFF
                dst.writestr(new_info, data)
            else:
                dst.writestr(new_info, data)

    # Prefer 16KiB page alignment when build-tools support -P
    align_cmd = [zipalign, "-f", "-P", "16", "4", str(unsigned), str(aligned)]
    r = subprocess.run(align_cmd, capture_output=True, text=True)
    if r.returncode != 0:
        align_cmd = [zipalign, "-f", "-p", "4", str(unsigned), str(aligned)]
        subprocess.run(align_cmd, check=True)
    else:
        # already succeeded
        pass

    subprocess.run(
        [
            apksigner,
            "sign",
            "--ks",
            str(args.keystore),
            "--ks-key-alias",
            args.key_alias,
            "--ks-pass",
            "env:AFFINE_SIGNING_PASSWORD",
            "--key-pass",
            "env:AFFINE_SIGNING_PASSWORD",
            "--v1-signing-enabled",
            "true",
            "--v2-signing-enabled",
            "true",
            "--v3-signing-enabled",
            "true",
            "--v4-signing-enabled",
            "false",
            "--out",
            str(args.out_apk),
            str(aligned),
        ],
        check=True,
    )

    if args.expected_cert_sha256:
        ver = subprocess.run(
            [apksigner, "verify", "--print-certs", str(args.out_apk)],
            capture_output=True,
            text=True,
            check=True,
        )
        blob = (ver.stdout + ver.stderr).lower().replace(":", "")
        want = args.expected_cert_sha256.lower().replace(":", "")
        if want not in blob:
            raise SystemExit("signed APK certificate SHA-256 mismatch")

    print(args.out_apk)
    print(json.dumps(meta))


if __name__ == "__main__":
    main()
