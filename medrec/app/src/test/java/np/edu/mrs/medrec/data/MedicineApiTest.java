package np.edu.mrs.medrec.data;

import static org.junit.Assert.assertArrayEquals;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertThrows;
import static org.junit.Assert.assertTrue;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.junit.After;
import org.junit.Before;
import org.junit.Test;

/** Runs the client against a real socket that answers the way Django does. */
public class MedicineApiTest {
    private static final String FOUND =
            "{\"genericName\": \"Ibuprofen\", \"purpose\": [\"Pain\"], \"do_not_use\": [\"Ulcers\"]}";
    private static final Photo PHOTO =
            new Photo(new byte[] {(byte) 0xFF, (byte) 0xD8, (byte) 0xFF, 1}, ImageFormat.JPEG);

    private record Request(String head, byte[] body) {
        boolean isUpload() {
            return head.startsWith("POST /api/upload ");
        }

        String header(String name) {
            Matcher line = Pattern.compile("(?im)^" + name + ": (.*?)\r?$").matcher(head);
            return line.find() ? line.group(1) : null;
        }
    }

    private final List<Request> requests = Collections.synchronizedList(new ArrayList<>());
    private ServerSocket server;
    private MedicineApi api;

    /** What an upload is answered with. */
    private volatile int status = 200;
    private volatile int homeStatus = 200;
    private volatile String body = FOUND;
    /** The token the server hands out, and the only one it accepts. */
    private volatile String token = "token-1";
    private volatile long delayMillis;

    @Before
    public void startServer() throws IOException {
        server = new ServerSocket(0, 5, InetAddress.getLoopbackAddress());
        api = new MedicineApi("http://127.0.0.1:" + server.getLocalPort());
        Thread thread = new Thread(() -> {
            while (!server.isClosed()) {
                try (Socket socket = server.accept()) {
                    answer(socket);
                } catch (IOException | InterruptedException e) {
                    // The test is over, or the client went away.
                }
            }
        });
        thread.setDaemon(true);
        thread.start();
    }

    @After
    public void stopServer() throws IOException {
        server.close();
    }

    private void answer(Socket socket) throws IOException, InterruptedException {
        InputStream input = socket.getInputStream();
        StringBuilder head = new StringBuilder();
        while (head.indexOf("\r\n\r\n") < 0) head.append((char) input.read());
        Request request = new Request(head.toString(), new byte[0]);
        String length = request.header("content-length");
        if (length != null) {
            request = new Request(head.toString(), input.readNBytes(Integer.parseInt(length)));
        }
        requests.add(request);

        if (!request.isUpload()) {
            send(socket, homeStatus,
                    "Set-Cookie: csrftoken=" + token + "; Path=/; SameSite=Lax\r\n", "");
        } else if (!token.equals(request.header("X-CSRFToken"))) {
            send(socket, 403, "", "<html>CSRF</html>");
        } else {
            Thread.sleep(delayMillis);
            send(socket, status, "", body);
        }
    }

    private static void send(Socket socket, int status, String headers, String body)
            throws IOException {
        byte[] payload = body.getBytes(StandardCharsets.UTF_8);
        socket.getOutputStream().write(("HTTP/1.1 " + status + " X\r\n" + headers
                + "Content-Length: " + payload.length + "\r\nConnection: close\r\n\r\n")
                .getBytes(StandardCharsets.UTF_8));
        socket.getOutputStream().write(payload);
        socket.getOutputStream().flush();
    }

    private List<Request> uploads() {
        return requests.stream().filter(Request::isUpload).toList();
    }

    private String failure() {
        return assertThrows(ScanException.class, () -> api.identify(PHOTO)).getMessage();
    }

    private String failure(int status, String body) {
        this.status = status;
        this.body = body;
        return failure();
    }

    @Test
    public void uploadsThePhotoAsMultipartAndParsesTheAnswer() throws Exception {
        ScanResult result = api.identify(PHOTO);

        assertEquals(List.of(new Medicine("Ibuprofen", "Pain", "Ulcers")), result.medicines());
        Request upload = uploads().get(0);
        String boundary = upload.header("content-type").split("boundary=")[1];
        ByteArrayOutputStream expected = new ByteArrayOutputStream();
        expected.write(("--" + boundary + "\r\n"
                + "Content-Disposition: form-data; name=\"photo\"; filename=\"photo.jpg\"\r\n"
                + "Content-Type: image/jpeg\r\n\r\n").getBytes(StandardCharsets.UTF_8));
        expected.write(PHOTO.bytes);
        expected.write(("\r\n--" + boundary + "--\r\n").getBytes(StandardCharsets.UTF_8));
        assertArrayEquals(expected.toByteArray(), upload.body());
    }

    @Test
    public void sendsTheHomePageTokenAsCookieAndHeader() throws Exception {
        api.identify(PHOTO);

        Request upload = uploads().get(0);
        assertEquals("csrftoken=token-1", upload.header("Cookie"));
        assertEquals("token-1", upload.header("X-CSRFToken"));
        assertTrue(upload.header("Referer").endsWith(server.getLocalPort() + "/"));
    }

    @Test
    public void fetchesTheTokenOnceAndReusesIt() throws Exception {
        api.identify(PHOTO);
        api.identify(PHOTO);

        assertEquals(2, uploads().size());
        assertEquals(3, requests.size());
    }

    @Test
    public void aStaleTokenIsReplacedAndTheUploadRepeated() throws Exception {
        api.identify(PHOTO);
        token = "token-2";

        api.identify(PHOTO);

        assertEquals(3, uploads().size());
        assertEquals("token-2", uploads().get(2).header("X-CSRFToken"));
    }

    @Test
    public void statusesBecomeShortMessages() {
        assertEquals("No medicine found. Move closer", failure(422, "{\"error\": \"none\"}"));
        assertEquals("Use a JPEG or PNG photo", failure(415, "{\"error\": \"bad\"}"));
        assertEquals("Couldn't read the photo. Try again", failure(500, "{}"));
        assertEquals("Too large", failure(413, "{\"error\": \"Too large\"}"));
        assertEquals("Something went wrong (418)", failure(418, "not json"));
    }

    @Test
    public void okWithoutMedicinesOrWithoutJsonIsAFailedScan() {
        assertEquals("No medicine found. Move closer", failure(200, "{}"));
        assertEquals("No medicine found. Move closer", failure(200, "this is not json"));
    }

    @Test
    public void aRefusedConnectionSaysTheServerCannotBeReached() throws Exception {
        server.close();

        assertEquals("Can't reach the server", failure());
    }

    @Test
    public void theCheckReturnsTheStatusOfTheHomePage() throws Exception {
        for (int status : new int[] {200, 302, 400, 500}) {
            homeStatus = status;
            assertEquals(status, api.check());
        }
        assertTrue(requests.get(0).head().startsWith("GET / "));

        server.close();
        assertEquals(MedicineApi.UNREACHABLE, api.check());
    }

    @Test
    public void aSilentServerTimesOut() {
        api = new MedicineApi("http://127.0.0.1:" + server.getLocalPort(), 200);
        delayMillis = 2_000;

        assertEquals("The server took too long", failure());
    }
}
