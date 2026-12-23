package np.edu.mrs.medrec.data;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertSame;

import java.nio.charset.StandardCharsets;
import java.util.Optional;
import org.junit.Test;

public class PhotoTest {
    private static final byte[] JPEG = {(byte) 0xFF, (byte) 0xD8, (byte) 0xFF, (byte) 0xE0};
    private static final byte[] PNG = {(byte) 0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A, 0};

    private static byte[] ascii(String text) {
        return text.getBytes(StandardCharsets.US_ASCII);
    }

    @Test
    public void recognisesWhatTheBackendAccepts() {
        assertEquals(Optional.of(ImageFormat.JPEG), ImageFormat.of(JPEG));
        assertEquals(Optional.of(ImageFormat.PNG), ImageFormat.of(PNG));
        assertEquals(Optional.of(ImageFormat.WEBP), ImageFormat.of(ascii("RIFF0000WEBP")));
    }

    @Test
    public void anythingElseIsUnrecognised() {
        assertEquals(Optional.empty(), ImageFormat.of(new byte[0]));
        assertEquals(Optional.empty(), ImageFormat.of(ascii("RIFF0000WAVE")));
        assertEquals(Optional.empty(), ImageFormat.of(ascii("0000ftypheic")));
    }

    @Test
    public void acceptedPhotosAreNotReencodedAndAreNamedByTheirContents() throws Exception {
        Photo photo = Photo.from(PNG);

        assertSame(PNG, photo.bytes);
        assertEquals("photo.png", photo.fileName());
    }
}
