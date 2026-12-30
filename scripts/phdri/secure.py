"""Encryption of research files with a passphrase. Uses Fernet (AES-128-CBC with HMAC-SHA256) and scrypt from the 'cryptography' package."""
from __future__ import annotations

import base64
import io
import json
import os
import struct
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

from .common import PhdriError, check_path, need

MAGIC = b"PHDRI-ENC1\n"
LIMIT = 500 * 1024 * 1024
LOST = "Nobody can recover the content without the passphrase. Keep it in a password manager."


def passphrase(confirm=False) -> str:
    """From PHDRI_PASSPHRASE, or typed. Never from the command line, where other programs could read it."""
    p = os.environ.get("PHDRI_PASSPHRASE")
    if p is None:
        if not sys.stdin or not sys.stdin.isatty():
            raise PhdriError("passphrase_required", "No passphrase was given.", "Run the command in your own terminal and type it, or set PHDRI_PASSPHRASE there. Do not paste it into a chat.")
        import getpass

        p = getpass.getpass("Passphrase: ")
        if confirm and p != getpass.getpass("Again: "):
            raise PhdriError("invalid_input", "The two passphrases differ.")
    if len(p) < 12:
        raise PhdriError("weak_passphrase", "The passphrase must have at least 12 characters.", "Several unrelated words work well.")
    return p


def _key(p: str, salt: bytes):
    need("cryptography")
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

    return Fernet(base64.urlsafe_b64encode(Scrypt(salt=salt, length=32, n=2 ** 16, r=8, p=1).derive(p.encode("utf-8"))))


def seal(content: bytes, name: str, p: str) -> bytes:
    if len(content) > LIMIT:
        raise PhdriError("too_large", "Files above 500 MB are not encrypted here.", "Use an encrypted disk or VeraCrypt.")
    salt, head = os.urandom(16), json.dumps({"name": name}).encode("utf-8")
    return MAGIC + salt + _key(p, salt).encrypt(struct.pack(">I", len(head)) + head + content)


def unseal(blob: bytes, p: str) -> tuple[str, bytes]:
    if not blob.startswith(MAGIC):
        raise PhdriError("bad_format", "This file was not encrypted by this tool.")
    need("cryptography")
    from cryptography.fernet import InvalidToken

    k = len(MAGIC)
    try:
        raw = _key(p, blob[k:k + 16]).decrypt(blob[k + 16:])
    except InvalidToken as exc:
        raise PhdriError("wrong_passphrase", "The passphrase is wrong, or the file was changed.") from exc
    n = struct.unpack(">I", raw[:4])[0]
    return json.loads(raw[4:4 + n])["name"], raw[4 + n:]


def new_file(path) -> Path:
    q = check_path(path, must_exist=False)
    if q.exists():
        raise PhdriError("would_overwrite", f"'{q.name}' already exists.", "Choose a new file name.")
    return q


def _write(q: Path, data: bytes) -> None:
    q.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=q.parent, prefix=".phdri-")  # readable by its owner only
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, q)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def write_encrypted(q: Path, content: bytes, name: str) -> None:
    p = passphrase(confirm=True)
    _write(q, seal(content, name, p))
    if unseal(q.read_bytes(), p) != (name, content):
        raise PhdriError("write_failed", "The encrypted file could not be read back.", "Check the disk. The original was not touched.")


def encrypt(file, out=None) -> dict:
    f = check_path(file)
    if not f.is_file():
        raise PhdriError("invalid_input", "Give one file. For a project record use secure lock.")
    q = new_file(out or f.with_name(f.name + ".enc"))
    write_encrypted(q, f.read_bytes(), f.name)
    return {"file": str(q), "original": str(f), "note": f"The original is still there; delete it yourself if you want only the encrypted copy. {LOST}"}


def decrypt(file, out) -> dict:
    q = new_file(out)
    name, content = unseal(check_path(file).read_bytes(), passphrase())
    _write(q, content)
    return {"file": str(q), "original_name": name, "bytes": len(content)}


def _record(folder) -> tuple[Path, Path]:
    d = check_path(folder)
    return d / ".phd-research", d / "phd-research.locked"


def lock(folder) -> dict:
    """Pack the project record into one encrypted file, check it, then remove the readable copy."""
    base, box = _record(folder)
    if not base.is_dir():
        raise PhdriError("no_project", f"No research record in '{folder}'.")
    if box.exists():
        raise PhdriError("would_overwrite", f"'{box.name}' already exists beside a readable record.", "Decide which one is current, and move the other away.")
    if any(f.is_symlink() for f in base.rglob("*")):
        raise PhdriError("invalid_input", "The record contains links to other places, which would not be locked.", "Replace them with real files.")
    files = sorted(f for f in base.rglob("*") if f.is_file())
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.writestr(f.relative_to(base).as_posix(), f.read_bytes())
    write_encrypted(box, buf.getvalue(), "record.zip")
    for f in files:
        f.unlink()
    for d in sorted((d for d in base.rglob("*") if d.is_dir()), key=lambda d: -len(d.parts)):
        d.rmdir()
    base.rmdir()
    return {"file": str(box), "files": len(files), "note": f"{LOST} Deleted files can sometimes be recovered from a disk, and older copies may remain in backups or cloud sync. Papers, transcripts and data outside .phd-research are not locked."}


def unlock(folder) -> dict:
    base, box = _record(folder)
    if not box.is_file():
        raise PhdriError("file_not_found", "There is no locked record here.")
    if base.exists():
        raise PhdriError("would_overwrite", "A readable record already exists here.", "Move it away first.")
    _, content = unseal(box.read_bytes(), passphrase())
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        names = z.namelist()
        if any(PurePosixPath(n).is_absolute() or ".." in PurePosixPath(n).parts or "\\" in n or ":" in n for n in names):
            raise PhdriError("bad_format", "The locked file holds unsafe paths.")
        for n in names:
            _write(base / n, z.read(n))
    box.unlink()
    return {"record": str(base), "files": len(names)}
