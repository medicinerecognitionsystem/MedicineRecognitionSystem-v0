package np.edu.mrs.medrec.data;

import android.graphics.Bitmap;
import android.graphics.ImageDecoder;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.util.Optional;

/** Image bytes ready to upload. */
public final class Photo {
    /** The backend's upload limit. */
    static final int MAX_BYTES = 10 * 1024 * 1024;

    private static final int MAX_EDGE = 3000;
    private static final int THUMBNAIL_EDGE = 600;
    private static final int JPEG_QUALITY = 90;

    final byte[] bytes;
    final ImageFormat format;

    Photo(byte[] bytes, ImageFormat format) {
        this.bytes = bytes;
        this.format = format;
    }

    /**
     * Passes through anything the backend accepts, and converts the rest (HEIC,
     * or a file over the limit) to JPEG.
     *
     * @throws IOException if the bytes are not a readable image.
     */
    public static Photo from(byte[] bytes) throws IOException {
        Optional<ImageFormat> format = ImageFormat.of(bytes);
        if (format.isPresent() && bytes.length <= MAX_BYTES) return new Photo(bytes, format.get());
        return new Photo(toJpeg(bytes), ImageFormat.JPEG);
    }

    /** Built from the format, because gallery names are not reliable. */
    String fileName() {
        return "photo." + format.extension;
    }

    /** A small copy to show, or null if the photo cannot be drawn. */
    public Bitmap thumbnail() {
        try {
            return decode(bytes, THUMBNAIL_EDGE);
        } catch (IOException e) {
            return null;
        }
    }

    private static byte[] toJpeg(byte[] bytes) throws IOException {
        Bitmap bitmap = decode(bytes, MAX_EDGE);
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        bitmap.compress(Bitmap.CompressFormat.JPEG, JPEG_QUALITY, output);
        bitmap.recycle();
        return output.toByteArray();
    }

    /** Decodes with the photo's orientation applied, no larger than {@code maxEdge}. */
    private static Bitmap decode(byte[] bytes, int maxEdge) throws IOException {
        ImageDecoder.Source source = ImageDecoder.createSource(ByteBuffer.wrap(bytes));
        return ImageDecoder.decodeBitmap(source, (decoder, info, from) -> {
            decoder.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);
            int width = info.getSize().getWidth();
            int height = info.getSize().getHeight();
            int longest = Math.max(width, height);
            if (longest > maxEdge) {
                double scale = (double) maxEdge / longest;
                decoder.setTargetSize(
                        Math.max(1, (int) (width * scale)), Math.max(1, (int) (height * scale)));
            }
        });
    }
}
