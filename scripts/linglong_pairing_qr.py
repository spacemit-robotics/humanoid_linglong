#!/usr/bin/env python3
# Copyright (C) 2026 SpacemiT (Hangzhou) Technology Co. Ltd.
# SPDX-License-Identifier: Apache-2.0
"""Provision an installation-local alias. Only its digest is used by the relay."""

import hashlib
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys
import tempfile


def private_value(path, value):
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    except FileExistsError:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        with os.fdopen(fd, encoding="ascii") as stream:
            entry = os.fstat(fd)
            if (
                not stat.S_ISREG(entry.st_mode)
                or entry.st_uid != os.getuid()
                or entry.st_mode & 0o077
                or entry.st_nlink != 1
                or entry.st_size > 128
            ):
                raise ValueError("unsafe QR credential file")
            return stream.read(129)
    with os.fdopen(fd, "w", encoding="ascii") as stream:
        stream.write(value)
    return value


def provision(directory):
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    entry = directory.lstat()
    if not stat.S_ISDIR(entry.st_mode) or entry.st_uid != os.getuid() or entry.st_mode & 0o077:
        raise ValueError("QR credential directory must be owner-only (0700)")
    alias = private_value(directory / "qr.key", secrets.token_urlsafe(32))
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", alias):
        raise ValueError("invalid existing QR key")
    digest = hashlib.sha256(alias.encode()).hexdigest()
    if private_value(directory / "qr.sha256", digest) != digest:
        raise ValueError("QR key and digest do not match")
    return alias


def main(directory, address, output):
    alias = provision(Path(directory))
    # Never put the alias in argv or print it. Publish the PNG only after qrencode succeeds.
    qr = subprocess.run(
        ["qrencode", "-s", "12", "-m", "2", "-o", "-"],
        input=(address + "#pair=" + alias).encode(),
        capture_output=True,
        check=True,
    )
    with tempfile.NamedTemporaryFile(dir=Path(output).parent, delete=False) as image:
        image.write(qr.stdout)
    os.replace(image.name, output)


if __name__ == "__main__":
    main(*sys.argv[1:])
