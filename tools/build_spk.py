#!/usr/bin/env python3
"""Build a deterministic-layout DSM 7 SPK without the Synology toolchain.

The official toolkit remains the release path for public distribution. This
script creates a structurally equivalent unsigned SPK for manual installation
and local validation.
"""

import argparse
import gzip
import io
import json
import pathlib
import struct
import tarfile


EPOCH = 1704067200
ICON_SIZES = (16, 24, 32, 48, 64, 72, 128, 256)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
EXECUTABLES = {
    "bin/run-edgebridge",
}


def validate_icon_png(data, size, label):
    """Require a square, 8-bit RGBA PNG at the DSM-requested size."""
    if len(data) < 33 or data[:8] != PNG_SIGNATURE or data[12:16] != b"IHDR":
        raise RuntimeError("{} is not a valid PNG".format(label))
    ihdr_length = struct.unpack(">I", data[8:12])[0]
    if ihdr_length != 13:
        raise RuntimeError("{} has an invalid PNG header".format(label))
    width, height, bit_depth, color_type, compression, filtering, interlace = struct.unpack(
        ">IIBBBBB", data[16:29]
    )
    if (width, height) != (size, size):
        raise RuntimeError(
            "{} must be {}x{}, not {}x{}".format(label, size, size, width, height)
        )
    if (bit_depth, color_type, compression, filtering, interlace) != (8, 6, 0, 0, 0):
        raise RuntimeError("{} must be a non-interlaced 8-bit RGBA PNG".format(label))


def icon_png(root, size):
    path = root / "packaging" / "icons" / "icon-{}.png".format(size)
    if not path.is_file():
        raise RuntimeError("DSM icon source is missing: {}".format(path))
    data = path.read_bytes()
    validate_icon_png(data, size, str(path))
    return data


def normalised_info(name, size, mode):
    info = tarfile.TarInfo(name=name.replace("\\", "/"))
    info.size = size
    info.mode = mode
    info.uid = 0
    info.gid = 0
    info.uname = "root"
    info.gname = "root"
    info.mtime = EPOCH
    return info


def add_bytes(archive, name, data, mode=0o644):
    info = normalised_info(name, len(data), mode)
    archive.addfile(info, io.BytesIO(data))


def add_file(archive, source, name, mode=0o644):
    data = pathlib.Path(source).read_bytes()
    add_bytes(archive, name, data, mode)


def iter_files(root):
    for path in sorted(pathlib.Path(root).rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            yield path


def create_package_tgz(root):
    output = io.BytesIO()
    with gzip.GzipFile(fileobj=output, mode="wb", compresslevel=9, mtime=EPOCH) as compressed:
        with tarfile.open(fileobj=compressed, mode="w", format=tarfile.GNU_FORMAT) as archive:
            source_root = root / "src" / "edgebridge"
            for path in iter_files(source_root):
                relative = path.relative_to(source_root).as_posix()
                if relative == "edgebridge.cfg":
                    add_file(archive, path, "share/edgebridge.cfg")
                else:
                    add_file(archive, path, "app/{}".format(relative))

            package_root = root / "packaging" / "package"
            for path in iter_files(package_root):
                relative = path.relative_to(package_root).as_posix()
                mode = 0o755 if relative in EXECUTABLES else 0o644
                add_file(archive, path, relative, mode)

            for size in ICON_SIZES:
                add_bytes(archive, "ui/images/icon-{}.png".format(size), icon_png(root, size))
            for name in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
                add_file(archive, root / name, name)
    return output.getvalue()


def validate_json_files(root):
    for relative in ("packaging/conf/privilege", "packaging/conf/resource", "packaging/package/ui/config"):
        with (root / relative).open("r", encoding="utf-8") as handle:
            json.load(handle)


def validate_sources(root):
    scripts = root / "packaging" / "scripts"
    required_scripts = {
        "preinst",
        "postinst",
        "preuninst",
        "postuninst",
        "preupgrade",
        "postupgrade",
        "start-stop-status",
    }
    present = {path.name for path in scripts.iterdir() if path.is_file()}
    missing = sorted(required_scripts - present)
    if missing:
        raise RuntimeError("Missing lifecycle scripts: {}".format(", ".join(missing)))
    for path in scripts.iterdir():
        if path.is_file():
            data = path.read_bytes()
            if not data.startswith(b"#!/bin/sh\n"):
                raise RuntimeError("{} must start with an LF shell shebang".format(path))
            if b"\r\n" in data:
                raise RuntimeError("{} contains CRLF line endings".format(path))
    port_file = root / "packaging" / "package" / "port_conf" / "smartthingsedgebridge.sc"
    if not port_file.is_file():
        raise RuntimeError("Port protocol file is missing or misnamed")
    first_line = port_file.read_text(encoding="utf-8").splitlines()[0]
    if first_line != "[smartthings-edge-bridge]":
        raise RuntimeError("Port protocol section name is invalid")
    info_text = (root / "packaging" / "INFO.template").read_text(encoding="utf-8")
    if "start_dep_services=" in info_text:
        raise RuntimeError("systemd targets must not be declared as package service dependencies")
    unit_text = (
        root
        / "packaging"
        / "conf"
        / "systemd"
        / "pkguser-smartthingsedgebridge.service"
    ).read_text(encoding="utf-8")
    if "network-online.target" in unit_text:
        raise RuntimeError("package user units cannot depend on normal systemd targets")
    for size in ICON_SIZES:
        icon_png(root, size)
    web_icon = root / "src" / "edgebridge" / "static" / "icon.png"
    if not web_icon.is_file():
        raise RuntimeError("Web dashboard icon is missing")
    validate_icon_png(web_icon.read_bytes(), 256, str(web_icon))


def validate_spk(path):
    required = {
        "INFO",
        "package.tgz",
        "PACKAGE_ICON.PNG",
        "PACKAGE_ICON_256.PNG",
        "conf/privilege",
        "conf/resource",
        "conf/systemd/pkguser-smartthingsedgebridge.service",
    }
    required.update("scripts/{}".format(name) for name in {
        "preinst",
        "postinst",
        "preuninst",
        "postuninst",
        "preupgrade",
        "postupgrade",
        "start-stop-status",
    })
    with tarfile.open(path, "r") as archive:
        members_by_name = {member.name: member for member in archive.getmembers()}
        names = set(members_by_name)
        missing = sorted(required - names)
        if missing:
            raise RuntimeError("SPK is missing: {}".format(", ".join(missing)))
        package_data = archive.extractfile("package.tgz").read()
        validate_icon_png(archive.extractfile("PACKAGE_ICON.PNG").read(), 64, "PACKAGE_ICON.PNG")
        validate_icon_png(
            archive.extractfile("PACKAGE_ICON_256.PNG").read(), 256, "PACKAGE_ICON_256.PNG"
        )
        for script in (name for name in names if name.startswith("scripts/")):
            if members_by_name[script].mode & 0o111 == 0:
                raise RuntimeError("{} is not executable".format(script))
    with tarfile.open(fileobj=io.BytesIO(package_data), mode="r:gz") as package:
        package_members = {member.name: member for member in package.getmembers()}
        members = set(package_members)
        for required_member in (
            "app/server.py",
            "app/static/index.html",
            "app/static/icon.png",
            "bin/run-edgebridge",
            "port_conf/smartthingsedgebridge.sc",
            "share/edgebridge.cfg",
            "ui/config",
        ):
            if required_member not in members:
                raise RuntimeError("package.tgz is missing {}".format(required_member))
        if package_members["bin/run-edgebridge"].mode & 0o111 == 0:
            raise RuntimeError("bin/run-edgebridge is not executable")
        for size in ICON_SIZES:
            icon_name = "ui/images/icon-{}.png".format(size)
            if icon_name not in members:
                raise RuntimeError("DSM UI icon size {} is missing".format(size))
            validate_icon_png(package.extractfile(icon_name).read(), size, icon_name)
        if any("__pycache__" in name or name.endswith((".pyc", ".pyo")) for name in members):
            raise RuntimeError("Python cache files must not be packaged")


def build(root, version):
    root = pathlib.Path(root).resolve()
    validate_json_files(root)
    validate_sources(root)
    output_dir = root / "dist"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "smartthingsedgebridge-{}-noarch.spk".format(version)
    info_text = (root / "packaging" / "INFO.template").read_text(encoding="utf-8").replace("@VERSION@", version)
    package_tgz = create_package_tgz(root)

    with tarfile.open(output_path, mode="w", format=tarfile.GNU_FORMAT) as archive:
        add_bytes(archive, "INFO", info_text.encode("utf-8"))
        add_bytes(archive, "package.tgz", package_tgz)
        add_bytes(archive, "PACKAGE_ICON.PNG", icon_png(root, 64))
        add_bytes(archive, "PACKAGE_ICON_256.PNG", icon_png(root, 256))
        add_file(archive, root / "LICENSE", "LICENSE")
        for path in iter_files(root / "packaging" / "scripts"):
            add_file(archive, path, "scripts/{}".format(path.name), 0o755)
        for path in iter_files(root / "packaging" / "conf"):
            relative = path.relative_to(root / "packaging" / "conf").as_posix()
            add_file(archive, path, "conf/{}".format(relative))

    validate_spk(output_path)
    return output_path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--version", default="1.1.0-105")
    args = parser.parse_args()
    output = build(args.root, args.version)
    print("Built {} ({} bytes)".format(output, output.stat().st_size))


if __name__ == "__main__":
    main()
