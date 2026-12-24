package np.edu.mrs.medrec.ui;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertSame;
import static org.junit.Assert.assertTrue;

import androidx.arch.core.executor.testing.InstantTaskExecutorRule;
import java.io.IOException;
import java.io.InputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Queue;
import java.util.concurrent.AbstractExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import np.edu.mrs.medrec.data.FakePreferences;
import np.edu.mrs.medrec.data.Medicine;
import np.edu.mrs.medrec.data.MedicineApi;
import np.edu.mrs.medrec.data.ScanException;
import np.edu.mrs.medrec.data.ScanResult;
import np.edu.mrs.medrec.data.ServerAddress;
import org.junit.Rule;
import org.junit.Test;

public class ScannerViewModelTest {
    private static final byte[] JPEG = {(byte) 0xFF, (byte) 0xD8, (byte) 0xFF};
    private static final ScanResult RESULT =
            new ScanResult(List.of(new Medicine("Ibuprofen", "Pain", "Ulcers")));

    @Rule public final InstantTaskExecutorRule liveDataOnThisThread = new InstantTaskExecutorRule();

    /** Holds work until the test runs it, so the scanning state can be seen. */
    private static final class ManualExecutor extends AbstractExecutorService {
        final Queue<Runnable> waiting = new ArrayDeque<>();

        void runAll() {
            while (!waiting.isEmpty()) waiting.remove().run();
        }

        @Override public void execute(Runnable work) { waiting.add(work); }
        @Override public void shutdown() { }
        @Override public List<Runnable> shutdownNow() { return List.of(); }
        @Override public boolean isShutdown() { return false; }
        @Override public boolean isTerminated() { return false; }
        @Override public boolean awaitTermination(long time, TimeUnit unit) { return true; }
    }

    /** Answers as Django does, and keeps the heads of the requests. */
    private static final class Server implements AutoCloseable {
        final List<String> requests = Collections.synchronizedList(new ArrayList<>());
        volatile int status = 200;
        private final ServerSocket socket = new ServerSocket(0, 5, InetAddress.getLoopbackAddress());

        Server(String token) throws IOException {
            Thread thread = new Thread(() -> {
                while (!socket.isClosed()) {
                    try (Socket client = socket.accept()) {
                        answer(client, token);
                    } catch (IOException e) {
                        // The test is over.
                    }
                }
            });
            thread.setDaemon(true);
            thread.start();
        }

        private void answer(Socket client, String token) throws IOException {
            InputStream input = client.getInputStream();
            StringBuilder head = new StringBuilder();
            while (head.indexOf("\r\n\r\n") < 0) head.append((char) input.read());
            requests.add(head.toString());
            Matcher length = Pattern.compile("(?i)content-length: (\\d+)").matcher(head);
            if (length.find()) input.readNBytes(Integer.parseInt(length.group(1)));
            String body = "{\"genericName\": \"Ibuprofen\"}";
            client.getOutputStream().write(("HTTP/1.1 " + status + " X\r\n"
                    + "Set-Cookie: csrftoken=" + token + "; Path=/\r\n"
                    + "Content-Length: " + body.length() + "\r\nConnection: close\r\n\r\n"
                    + body).getBytes(StandardCharsets.UTF_8));
        }

        String address() {
            return "127.0.0.1:" + socket.getLocalPort();
        }

        @Override public void close() throws IOException { socket.close(); }
    }

    private final ManualExecutor worker = new ManualExecutor();
    private final ManualExecutor checker = new ManualExecutor();
    private final ServerAddress address = new ServerAddress(new FakePreferences());

    private ScannerViewModel scanner(ScannerViewModel.Identifier identifier) {
        return new ScannerViewModel(address, baseUrl -> identifier, worker, checker);
    }

    /** One that notes the address of each client it makes, and of each scan. */
    private ScannerViewModel scanner(List<String> made, List<String> used) {
        return new ScannerViewModel(address, baseUrl -> {
            made.add(baseUrl);
            return photo -> {
                used.add(baseUrl);
                return RESULT;
            };
        }, worker, checker);
    }

    private void scan(ScannerViewModel scanner) {
        scanner.scan(() -> JPEG);
        worker.runAll();
    }

    @Test
    public void aScanShowsItsResultAndScanAgainClearsIt() {
        ScannerViewModel scanner = scanner(photo -> RESULT);

        scanner.scan(() -> JPEG);
        assertSame(ScanState.SCANNING, scanner.state().getValue());
        worker.runAll();
        assertEquals(ScanState.Phase.DONE, scanner.state().getValue().phase());
        assertSame(RESULT, scanner.state().getValue().result());

        scanner.scanAgain();
        assertSame(ScanState.IDLE, scanner.state().getValue());
    }

    @Test
    public void aSecondScanIsIgnoredWhileOneIsRunning() {
        ScannerViewModel scanner = scanner(photo -> RESULT);

        scanner.scan(() -> JPEG);
        scanner.scan(() -> JPEG);

        assertEquals(1, worker.waiting.size());
    }

    @Test
    public void failuresReturnToIdleWithAMessage() {
        ScannerViewModel scanner = scanner(photo -> {
            throw new ScanException("No luck");
        });

        assertEquals("No luck", messageAfter(scanner, () -> JPEG));
        assertEquals("Couldn't open that photo", messageAfter(scanner, () -> {
            throw new IOException();
        }));
        assertEquals("Couldn't take the photo", messageAfter(scanner, () -> {
            throw new ScannerViewModel.CaptureException(new IOException());
        }));
    }

    @Test
    public void aNewAddressIsUsedFromTheNextScan() {
        List<String> made = new ArrayList<>();
        List<String> used = new ArrayList<>();
        ScannerViewModel scanner = scanner(made, used);
        scanner.saveAddress("192.168.1.5");
        scan(scanner);

        // Changed while a scan is running, which keeps the old address.
        scanner.scan(() -> JPEG);
        scanner.saveAddress("192.168.1.6");
        worker.runAll();
        scan(scanner);

        String first = "http://192.168.1.5:8000";
        String second = "http://192.168.1.6:8000";
        assertEquals(List.of(first, first, second), used);
        assertEquals("one client while the address stays", List.of(first, second), made);
    }

    @Test
    public void theTokenIsNotCarriedToANewAddress() throws Exception {
        try (Server first = new Server("token-1"); Server second = new Server("token-2")) {
            ScannerViewModel scanner = new ScannerViewModel(
                    address, baseUrl -> new MedicineApi(baseUrl)::identify, worker, checker);
            scanner.saveAddress(first.address());
            scan(scanner);
            scanner.saveAddress(second.address());
            scan(scanner);

            assertEquals(2, first.requests.size());
            assertTrue(first.requests.get(1).contains("X-CSRFToken: token-1"));
            assertEquals(2, second.requests.size());
            assertTrue(second.requests.get(1).contains("X-CSRFToken: token-2"));
            assertFalse(second.requests.toString().contains("token-1"));
        }
    }

    @Test
    public void savingAnAddressChecksTheServer() throws Exception {
        ScannerViewModel scanner = scanner(photo -> RESULT);
        Server server = new Server("token");

        assertTrue(scanner.saveAddress(server.address()));
        checker.runAll();
        assertEquals("Connected to the server", scanner.message().getValue());

        server.close();
        scanner.saveAddress(server.address());
        checker.runAll();
        assertEquals("Can't reach the server. Check the address and Wi-Fi",
                scanner.message().getValue());
    }

    @Test
    public void aServerThatRefusesTheAddressSaysWhatToChange() throws Exception {
        ScannerViewModel scanner = scanner(photo -> RESULT);
        try (Server server = new Server("token")) {
            server.status = 400;
            assertTrue(scanner.saveAddress(server.address()));
            checker.runAll();
            assertEquals("The server refuses this address. Add it to DJANGO_ALLOWED_HOSTS",
                    scanner.message().getValue());
            assertEquals(server.address(), scanner.typedAddress());

            // Any other status counts as connected.
            for (int status : new int[] {302, 404, 500}) {
                server.status = status;
                scanner.saveAddress(server.address());
                checker.runAll();
                assertEquals("Connected to the server", scanner.message().getValue());
            }
        }
    }

    @Test
    public void onlyTheLastAddressIsReported() throws Exception {
        ScannerViewModel scanner = scanner(photo -> RESULT);
        try (Server server = new Server("token")) {
            scanner.saveAddress(server.address());
            scanner.saveAddress("192.168.1.5");
            checker.waiting.remove().run();

            assertNull(scanner.message().getValue());
        }
    }

    @Test
    public void aBadAddressIsNotSavedOrChecked() {
        ScannerViewModel scanner = scanner(photo -> RESULT);

        assertFalse(scanner.saveAddress("laptop"));

        assertEquals("", scanner.typedAddress());
        assertEquals(0, checker.waiting.size());
    }

    private String messageAfter(ScannerViewModel scanner, ScannerViewModel.PhotoSource source) {
        scanner.scan(source);
        worker.runAll();
        assertSame(ScanState.IDLE, scanner.state().getValue());
        String message = scanner.message().getValue();
        scanner.messageShown();
        assertNull(scanner.message().getValue());
        return message;
    }
}
