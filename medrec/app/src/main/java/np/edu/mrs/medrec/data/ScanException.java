package np.edu.mrs.medrec.data;

/**
 * A scan that did not produce a result. The message is a few words for the
 * person holding the phone, never what the HTTP layer called it.
 */
public final class ScanException extends Exception {
    public ScanException(String message) {
        super(message);
    }
}
