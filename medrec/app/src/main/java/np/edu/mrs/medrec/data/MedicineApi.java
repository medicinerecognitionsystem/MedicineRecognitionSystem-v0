package np.edu.mrs.medrec.data;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.SocketTimeoutException;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Talks to the Medicine Recognition System Django backend.
 *
 * <p>The upload endpoint is CSRF-protected, so the client does what the web page
 * does: load the home page once for its {@code csrftoken} cookie, then send that
 * token with every upload.
 */
public final class MedicineApi {
    private static final String NOTHING_FOUND = "No medicine found. Move closer";
    private static final Pattern CSRF_COOKIE = Pattern.compile("^csrftoken=([^;]+)");
    private static final int CONNECT_TIMEOUT_MILLIS = 10_000;
    // The first scan loads the OCR model, which is slow.
    private static final int READ_TIMEOUT_MILLIS = 45_000;
    private static final int CHECK_CONNECT_TIMEOUT_MILLIS = 4_000;
    private static final int CHECK_READ_TIMEOUT_MILLIS = 8_000;

    private final String baseUrl;
    private final int readTimeoutMillis;

    /** From the last visit to the home page; null until the first upload. */
    private String csrfToken;

    /** @param baseUrl root of the backend, without a trailing slash. */
    public MedicineApi(String baseUrl) {
        this(baseUrl, READ_TIMEOUT_MILLIS);
    }

    MedicineApi(String baseUrl, int readTimeoutMillis) {
        this.baseUrl = baseUrl;
        this.readTimeoutMillis = readTimeoutMillis;
    }

    /**
     * Uploads one photo and returns the medicines recognised in it. Blocking:
     * call it off the main thread, one photo at a time.
     *
     * @throws ScanException for every failure.
     */
    public ScanResult identify(Photo photo) throws ScanException {
        Response response = upload(photo);
        if (response.status == HttpURLConnection.HTTP_FORBIDDEN) {
            // The token went stale, for example because the server changed.
            // Fetch a new one and repeat the upload once.
            csrfToken = null;
            response = upload(photo);
        }

        if (response.status != HttpURLConnection.HTTP_OK) {
            throw new ScanException(messageFor(response));
        }
        ScanResult result = ScanResult.fromJson(response.json());
        if (result.medicines().isEmpty()) throw new ScanException(NOTHING_FOUND);
        return result;
    }

    /** What {@link #check} returns when no server answers. */
    public static final int UNREACHABLE = -1;

    /**
     * Loads the home page and returns the HTTP status, or {@link #UNREACHABLE}.
     * Blocking, like {@link #identify}.
     */
    public int check() {
        HttpURLConnection connection = null;
        try {
            connection = (HttpURLConnection) new URL(baseUrl + "/").openConnection();
            connection.setConnectTimeout(CHECK_CONNECT_TIMEOUT_MILLIS);
            connection.setReadTimeout(CHECK_READ_TIMEOUT_MILLIS);
            // A redirect is an answer too, wherever it leads.
            connection.setInstanceFollowRedirects(false);
            // Also -1 when the answer is not HTTP.
            return connection.getResponseCode();
        } catch (IOException e) {
            return UNREACHABLE;
        } finally {
            if (connection != null) connection.disconnect();
        }
    }

    private Response upload(Photo photo) throws ScanException {
        if (csrfToken == null) csrfToken = fetchCsrfToken();

        String boundary = "mrs-" + UUID.randomUUID();
        byte[] head = ("--" + boundary + "\r\n"
                + "Content-Disposition: form-data; name=\"photo\"; filename=\""
                + photo.fileName() + "\"\r\n"
                + "Content-Type: " + photo.format.mimeType + "\r\n\r\n")
                .getBytes(StandardCharsets.UTF_8);
        byte[] tail = ("\r\n--" + boundary + "--\r\n").getBytes(StandardCharsets.UTF_8);

        return exchange("/api/upload", connection -> {
            connection.setRequestMethod("POST");
            connection.setRequestProperty("Accept", "application/json");
            connection.setRequestProperty(
                    "Content-Type", "multipart/form-data; boundary=" + boundary);
            if (csrfToken != null) {
                connection.setRequestProperty("Cookie", "csrftoken=" + csrfToken);
                connection.setRequestProperty("X-CSRFToken", csrfToken);
                // Django also requires a same-origin Referer over HTTPS.
                connection.setRequestProperty("Referer", baseUrl + "/");
            }
            connection.setDoOutput(true);
            connection.setFixedLengthStreamingMode(head.length + photo.bytes.length + tail.length);
        }, head, photo.bytes, tail);
    }

    private String fetchCsrfToken() throws ScanException {
        for (String cookie : exchange("/", connection -> { }).cookies) {
            Matcher token = CSRF_COOKIE.matcher(cookie);
            if (token.find()) return token.group(1);
        }
        return null;
    }

    private interface Setup {
        void apply(HttpURLConnection connection) throws IOException;
    }

    /** One request and its answer, with every failure turned into a message. */
    private Response exchange(String path, Setup setup, byte[]... body) throws ScanException {
        HttpURLConnection connection = null;
        try {
            connection = (HttpURLConnection) new URL(baseUrl + path).openConnection();
            connection.setConnectTimeout(CONNECT_TIMEOUT_MILLIS);
            connection.setReadTimeout(readTimeoutMillis);
            setup.apply(connection);
            connection.connect();
        } catch (IOException e) {
            if (connection != null) connection.disconnect();
            throw new ScanException("Can't reach the server");
        }

        try {
            if (body.length > 0) {
                try (OutputStream output = connection.getOutputStream()) {
                    for (byte[] part : body) output.write(part);
                }
            }
            return Response.from(connection);
        } catch (SocketTimeoutException e) {
            throw new ScanException("The server took too long");
        } catch (IOException e) {
            throw new ScanException("The connection dropped");
        } finally {
            connection.disconnect();
        }
    }

    private static String messageFor(Response response) {
        switch (response.status) {
            case 415:
                return "Use a JPEG or PNG photo";
            case 422:
                return NOTHING_FOUND;
            case 406:
            case 500:
                return "Couldn't read the photo. Try again";
            default:
                String detail = response.json().optString("error");
                return detail.isEmpty() ? "Something went wrong (" + response.status + ")" : detail;
        }
    }

    private static final class Response {
        final int status;
        final String body;
        final List<String> cookies;

        private Response(int status, String body, List<String> cookies) {
            this.status = status;
            this.body = body;
            this.cookies = cookies;
        }

        static Response from(HttpURLConnection connection) throws IOException {
            int status = connection.getResponseCode();
            List<String> cookies = List.of();
            for (Map.Entry<String, List<String>> header : connection.getHeaderFields().entrySet()) {
                if ("Set-Cookie".equalsIgnoreCase(header.getKey())) cookies = header.getValue();
            }
            try (InputStream stream =
                    status < 400 ? connection.getInputStream() : connection.getErrorStream()) {
                return new Response(status, stream == null ? "" : read(stream), cookies);
            }
        }

        private static String read(InputStream stream) throws IOException {
            ByteArrayOutputStream output = new ByteArrayOutputStream();
            byte[] buffer = new byte[8192];
            int count;
            while ((count = stream.read(buffer)) != -1) output.write(buffer, 0, count);
            return new String(output.toByteArray(), StandardCharsets.UTF_8);
        }

        /** The body, or an empty object if it is not JSON. */
        JSONObject json() {
            try {
                return new JSONObject(body);
            } catch (JSONException e) {
                return new JSONObject();
            }
        }
    }
}
