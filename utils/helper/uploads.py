"""
Deciding what an upload is, and what to call it once it is stored.

This module exists because the request path used to answer both questions with
the client's filename, and it was wrong about both.

**The stored name never comes from the request.** A name chosen by the caller
reaches three things that all mishandle it. ``Path`` does not confine a join,
so ``Path("MRS/media") / "../x.png"`` resolves outside the directory and, when
the right-hand side is absolute, ``pathlib`` discards the left entirely.
``cv2.imwrite`` picks its encoder from the extension, so a valid PNG called
``blob`` had no encoder and came back to the user as "Invalid image format".
And ``cv2.imwrite`` takes a narrow-character path, so a name outside the system
code page was written under a mojibake spelling — ``café.png`` landing on disk
as ``cafÃ©.png`` — while reporting success.

That last one was the expensive one. The caller then looked for the name it had
asked for, did not find it, and the digest helper answered the resulting
``FileNotFoundError`` with an empty string. The empty digest became the OCR
cache key, so *every* upload whose filename was not ASCII shared one cache
entry, and the second such upload was answered with the first one's reading —
a different medicine's purpose and warnings, with nothing logged as an error.

**The format comes from the bytes.** ``sniff_image_type`` reads the signature,
so what a file is called cannot decide whether it is accepted, only OpenCV's
decoder can. Anything decodable that this module does not recognise is stored
as PNG rather than refused, so adding a format OpenCV supports does not need a
change here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

# Largest upload accepted, in bytes. Django's FILE_UPLOAD_MAX_MEMORY_SIZE only
# decides memory versus disk and DATA_UPLOAD_MAX_MEMORY_SIZE excludes file
# fields, so without this there is no cap on an uploaded photograph at all.
MAX_UPLOAD_BYTES = 10 * 1024 * 1024

# Extension -> the leading bytes a genuine file of that type begins with.
# WebP needs two checks: bytes 0-3 are "RIFF", 4-7 are the length, 8-11 "WEBP".
_SIGNATURES: dict[str, tuple[tuple[int, bytes], ...]] = {
    "png": ((0, b"\x89PNG\r\n\x1a\n"),),
    "jpg": ((0, b"\xff\xd8\xff"),),
    "webp": ((0, b"RIFF"), (8, b"WEBP")),
    "bmp": ((0, b"BM"),),
    "tif": ((0, b"II*\x00"),),
    "tiff": ((0, b"MM\x00*"),),
}

# What an image of unrecognised signature is stored as. PNG is lossless and
# OpenCV always has a writer for it, which is the property that matters: the
# storage extension has to be one cv2.imwrite can honour.
FALLBACK_EXTENSION = "png"


@dataclass(frozen=True)
class UploadVerdict:
    """The outcome of checking one upload, before it is decoded."""

    ok: bool
    error: str = ""
    status: int = 0


def sniff_image_type(data: bytes) -> str:
    """
    Identify image bytes by their signature, returning an extension or "".

    Used instead of a MIME library so the answer does not depend on which
    optional packages happen to be installed on the host, and never on the
    name the request supplied.
    """
    for extension, checks in _SIGNATURES.items():
        if all(data[offset:offset + len(magic)] == magic for offset, magic in checks):
            return extension

    return ""


def storage_extension(data: bytes) -> str:
    """
    The extension an image should be stored under, chosen from its bytes.

    Falls back to PNG rather than failing, because the decision about whether
    the upload is an image at all belongs to ``cv2.imdecode`` further along.
    Refusing here would reject the formats OpenCV can read and this module has
    no signature for.
    """
    return sniff_image_type(data) or FALLBACK_EXTENSION


def validate_upload(data: bytes, max_bytes: int = MAX_UPLOAD_BYTES) -> UploadVerdict:
    """
    Decide whether an upload may be decoded, by size alone.

    Whether the bytes are a readable image is OpenCV's question, not this
    one's; the two are kept apart so that "too large" and "not an image" stay
    distinguishable to the caller and to the person looking at the response.
    """
    if not data:
        return UploadVerdict(False, "The uploaded file is empty.", 415)

    if len(data) > max_bytes:
        return UploadVerdict(
            False,
            f"The image is larger than the {max_bytes // (1024 * 1024)} MB limit.",
            413,
        )

    return UploadVerdict(True)


def content_name(digest: str, extension: str) -> str:
    """
    A storage name derived from the image's own digest.

    Two uploads of the same picture land on the same name, which is what lets
    the media directory de-duplicate instead of accumulating one copy per
    request — and what makes a cache hit mean "this picture again" rather than
    "this filename again".

    The digest is reduced to hex characters rather than trusted, because a name
    built from a value that turned out to be empty is how the defect this
    module was written for reached the filesystem.
    """
    safe_digest = re.sub(r"[^0-9a-f]", "", digest.lower())[:64]

    if not safe_digest:
        raise ValueError("refusing to build a storage name from an empty digest")

    safe_extension = re.sub(r"[^a-z0-9]", "", extension.lower())[:8] or FALLBACK_EXTENSION

    return f"{safe_digest}.{safe_extension}"


def is_contained(base: Path, candidate: Path) -> bool:
    """
    Whether ``candidate`` resolves to something inside ``base``.

    Both are resolved first, so symlinks and ``..`` are accounted for rather
    than compared as text.
    """
    try:
        resolved_base = base.resolve()
        resolved_candidate = candidate.resolve()
    except OSError:
        return False

    return (resolved_candidate == resolved_base
            or resolved_base in resolved_candidate.parents)


def safe_join(base: Path, name: str) -> Path:
    """
    Join a single filename onto a directory, refusing anything else.

    ``name`` must be one plain path component. This is the last line of
    defence: every caller is expected to be passing a name ``content_name``
    produced, and a failure here means one of them is not.
    """
    if not name or name in {".", ".."} or "/" in name or "\\" in name:
        raise ValueError(f"unsafe upload filename: {name!r}")

    candidate = base / name

    if not is_contained(base, candidate.parent):
        raise ValueError(f"upload path escapes its directory: {name!r}")

    return candidate
