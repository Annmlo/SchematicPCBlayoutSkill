"""Verify the exact files of an Annmlo source release with a trusted copy of this tool."""
import argparse
import base64
import hashlib
import json
import os
import stat
import sys
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

PIN = "768086a7f859170b71c378ae5d48be11745f5da9a78fa0de5410708a3873bbcb"
SOURCE = "https://github.com/Annmlo/SchematicPCBlayoutSkill"
LICENSE = "LicenseRef-Annmlo-NoResale-1.0"
MANIFEST = "provenance/manifest.json"
SIGNATURE = "provenance/manifest.sig"
PUBLIC = "provenance/public.pem"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def entries(root):
    """Do not follow symlinks, Windows reparse points or paths from a manifest."""
    found = {}
    work = [root]
    while work:
        folder = work.pop()
        with os.scandir(folder) as it:
            for item in it:
                if folder == root and item.name == ".git":
                    continue
                path = Path(item.path)
                rel = path.relative_to(root).as_posix()
                st = item.stat(follow_symlinks=False)
                flags = getattr(st, "st_file_attributes", 0)
                require(not (flags & stat.FILE_ATTRIBUTE_REPARSE_POINT)
                        and not stat.S_ISLNK(st.st_mode), f"Link rejected {rel!r}")
                if stat.S_ISDIR(st.st_mode):
                    work.append(path)
                else:
                    require(stat.S_ISREG(st.st_mode), f"Not a regular file {rel!r}")
                    found[rel] = path
    return found


def verify(root, version=None):
    paths = entries(root)
    for name in (PUBLIC, MANIFEST, SIGNATURE):
        require(name in paths, f"Missing {name}")
    pem = paths[PUBLIC].read_bytes()
    require(digest(pem) == PIN, "Unexpected public key")
    key = serialization.load_pem_public_key(pem)
    require(isinstance(key, Ed25519PublicKey), "Wrong public key type")
    raw = paths.pop(MANIFEST).read_bytes()
    sig = base64.b64decode(paths.pop(SIGNATURE).read_bytes().strip(), validate=True)
    key.verify(sig, raw)
    data = json.loads(raw)
    require(data["schema"] == 1 and data["licensor"] == "Annmlo"
            and data["repository"] == SOURCE and data["license"] == LICENSE
            and data["publicKeySHA256"] == PIN, "Release metadata mismatch")
    require(not version or data["version"] == version, "Unexpected version")
    files = data["sha256"]
    missing = set(files) - set(paths)
    extra = set(paths) - set(files)
    bad = []
    for rel in sorted(set(files) & set(paths)):
        with paths[rel].open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != files[rel]:
                bad.append(rel)
    for label, names in (("MISSING", missing), ("EXTRA", extra), ("CHANGED", bad)):
        for name in sorted(names)[:20]:
            print(label, repr(name), file=sys.stderr)
    require(not any((missing, extra, bad)), "Source tree differs from the signed release")
    print("OK", data["version"], len(files), "files verified, manifest SHA-256", digest(raw))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?", default=Path(__file__).resolve().parents[1])
    parser.add_argument("--version", help="Require a particular tag such as v1.1.0")
    args = parser.parse_args()
    try:
        verify(args.root.resolve(strict=True), args.version)
    except InvalidSignature:
        sys.exit("FAIL invalid Ed25519 signature")
    except (ValueError, OSError, KeyError, TypeError) as exc:
        sys.exit(f"FAIL {exc}")
