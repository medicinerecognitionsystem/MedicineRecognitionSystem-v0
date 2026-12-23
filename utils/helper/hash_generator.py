import hashlib


class HashGenerator:
    """
    MD5 digests, used to key the OCR cache and to name stored images.

    This used to hash a *file*, and swallowed any exception by returning an
    empty string. Both halves of that were load-bearing in the worst defect
    this project had: the file was one OpenCV had failed to write under the
    name it was asked for, and the empty string it produced went on to become
    the cache key, so unrelated images shared one cached OCR result.

    It hashes the uploaded bytes instead. There is no file to be missing, no
    encoder to change the bytes between writing and reading, and nothing to
    swallow — so the digest identifies the picture that was actually uploaded,
    which is the only thing it was ever meant to identify.
    """

    @staticmethod
    def generate_md5(data: bytes) -> str:
        """The MD5 of some bytes, as hex.

        MD5 is used as a content address, not as a security primitive: two
        different pictures colliding would serve the wrong cached OCR result,
        which is why it must be over the bytes rather than over anything
        derived from the request.
        """
        if not isinstance(data, (bytes, bytearray, memoryview)):
            raise TypeError(f"expected bytes, got {type(data).__name__}")

        return hashlib.md5(bytes(data)).hexdigest()
