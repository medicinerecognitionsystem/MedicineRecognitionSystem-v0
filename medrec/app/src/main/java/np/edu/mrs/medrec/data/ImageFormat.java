package np.edu.mrs.medrec.data;

import java.util.Optional;

/** An image format the backend accepts. */
public enum ImageFormat {
    JPEG("jpg", "image/jpeg"),
    PNG("png", "image/png"),
    WEBP("webp", "image/webp");

    public final String extension;
    public final String mimeType;

    ImageFormat(String extension, String mimeType) {
        this.extension = extension;
        this.mimeType = mimeType;
    }

    /** Identifies image bytes by their signature, not by a file name. */
    public static Optional<ImageFormat> of(byte[] bytes) {
        if (hasAt(bytes, 0, 0xFF, 0xD8, 0xFF)) return Optional.of(JPEG);
        if (hasAt(bytes, 0, 0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A)) {
            return Optional.of(PNG);
        }
        // "RIFF", four length bytes, "WEBP".
        if (hasAt(bytes, 0, 0x52, 0x49, 0x46, 0x46) && hasAt(bytes, 8, 0x57, 0x45, 0x42, 0x50)) {
            return Optional.of(WEBP);
        }
        return Optional.empty();
    }

    private static boolean hasAt(byte[] bytes, int offset, int... expected) {
        if (bytes.length < offset + expected.length) return false;
        for (int i = 0; i < expected.length; i++) {
            if (bytes[offset + i] != (byte) expected[i]) return false;
        }
        return true;
    }
}
