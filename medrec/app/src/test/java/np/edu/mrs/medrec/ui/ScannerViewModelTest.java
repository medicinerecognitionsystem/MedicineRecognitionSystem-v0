package np.edu.mrs.medrec.ui;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertSame;

import androidx.arch.core.executor.testing.InstantTaskExecutorRule;
import java.io.IOException;
import java.util.ArrayDeque;
import java.util.List;
import java.util.Queue;
import java.util.concurrent.AbstractExecutorService;
import java.util.concurrent.TimeUnit;
import np.edu.mrs.medrec.data.Medicine;
import np.edu.mrs.medrec.data.ScanException;
import np.edu.mrs.medrec.data.ScanResult;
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

    private final ManualExecutor worker = new ManualExecutor();

    @Test
    public void aScanShowsItsResultAndScanAgainClearsIt() {
        ScannerViewModel scanner = new ScannerViewModel(photo -> RESULT, worker);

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
        ScannerViewModel scanner = new ScannerViewModel(photo -> RESULT, worker);

        scanner.scan(() -> JPEG);
        scanner.scan(() -> JPEG);

        assertEquals(1, worker.waiting.size());
    }

    @Test
    public void failuresReturnToIdleWithAMessage() {
        ScannerViewModel scanner = new ScannerViewModel(photo -> {
            throw new ScanException("No luck");
        }, worker);

        assertEquals("No luck", messageAfter(scanner, () -> JPEG));
        assertEquals("Couldn't open that photo", messageAfter(scanner, () -> {
            throw new IOException();
        }));
        assertEquals("Couldn't take the photo", messageAfter(scanner, () -> {
            throw new ScannerViewModel.CaptureException(new IOException());
        }));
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
