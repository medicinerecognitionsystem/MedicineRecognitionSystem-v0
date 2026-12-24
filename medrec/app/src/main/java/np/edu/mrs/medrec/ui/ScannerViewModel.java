package np.edu.mrs.medrec.ui;

import androidx.lifecycle.LiveData;
import androidx.lifecycle.MutableLiveData;
import androidx.lifecycle.ViewModel;
import androidx.lifecycle.ViewModelProvider;
import androidx.lifecycle.viewmodel.ViewModelInitializer;
import java.io.IOException;
import java.net.HttpURLConnection;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Function;
import np.edu.mrs.medrec.data.MedicineApi;
import np.edu.mrs.medrec.data.Photo;
import np.edu.mrs.medrec.data.ScanException;
import np.edu.mrs.medrec.data.ScanResult;
import np.edu.mrs.medrec.data.ServerAddress;

/**
 * The scan itself: photo in, medicines or a message out. Whether the camera is
 * usable is separate and lives in the activity, so a failed gallery scan returns
 * to whatever the camera was already showing.
 */
public final class ScannerViewModel extends ViewModel {
    interface Identifier {
        ScanResult identify(Photo photo) throws ScanException;
    }

    interface PhotoSource {
        /** Blocking; called off the main thread. */
        byte[] read() throws IOException, CaptureException;
    }

    /** The camera failed to deliver a photo. */
    static final class CaptureException extends Exception {
        CaptureException(Throwable cause) {
            super(cause);
        }
    }

    static final ViewModelProvider.Factory FACTORY = ViewModelProvider.Factory.from(
            new ViewModelInitializer<>(ScannerViewModel.class, extras -> new ScannerViewModel(
                    new ServerAddress(extras.get(
                            ViewModelProvider.AndroidViewModelFactory.APPLICATION_KEY)))));

    private final ServerAddress address;
    private final Function<String, Identifier> clients;
    private final ExecutorService worker;
    private final ExecutorService checker;
    private final MutableLiveData<ScanState> state = new MutableLiveData<>(ScanState.IDLE);
    private final MutableLiveData<String> message = new MutableLiveData<>();
    private ScanState lastShown;

    /** The client for {@link #clientUrl}; null until the first scan. */
    private Identifier client;
    private String clientUrl;

    private ScannerViewModel(ServerAddress address) {
        // A check never waits for a scan, or for the check of an earlier address.
        this(address, baseUrl -> new MedicineApi(baseUrl)::identify,
                Executors.newSingleThreadExecutor(), Executors.newCachedThreadPool());
    }

    /** @param clients makes the client for a base URL. */
    ScannerViewModel(ServerAddress address, Function<String, Identifier> clients,
            ExecutorService worker, ExecutorService checker) {
        this.address = address;
        this.clients = clients;
        this.worker = worker;
        this.checker = checker;
    }

    LiveData<ScanState> state() {
        return state;
    }

    /** Why the last scan failed, or whether the server answered, or null. */
    LiveData<String> message() {
        return message;
    }

    void messageShown() {
        message.setValue(null);
    }

    /** Scans the bytes {@code source} provides. Ignored while another scan is running. */
    void scan(PhotoSource source) {
        if (state.getValue() == ScanState.SCANNING) return;
        state.setValue(ScanState.SCANNING);
        Identifier identifier = client();

        worker.execute(() -> {
            try {
                Photo photo = Photo.from(source.read());
                state.postValue(ScanState.done(identifier.identify(photo), photo));
            } catch (ScanException e) {
                fail(e.getMessage());
            } catch (CaptureException e) {
                fail("Couldn't take the photo");
            } catch (IOException e) {
                fail("Couldn't open that photo");
            }
        });
    }

    /** One client per address: it holds a CSRF token, which must not go to another server. */
    private Identifier client() {
        String baseUrl = address.baseUrl();
        if (!baseUrl.equals(clientUrl)) {
            client = clients.apply(baseUrl);
            clientUrl = baseUrl;
        }
        return client;
    }

    /** What was typed as the server address last time, or empty. */
    String typedAddress() {
        return address.typed();
    }

    /**
     * Uses another server from the next scan, and checks whether it answers.
     *
     * @return false, with nothing changed, if {@code typed} is not an address.
     */
    boolean saveAddress(String typed) {
        if (!address.save(typed)) return false;
        String baseUrl = address.baseUrl();
        checker.execute(() -> {
            int status = new MedicineApi(baseUrl).check();
            // Changed again in the meantime: only the last address matters.
            if (!baseUrl.equals(address.baseUrl())) return;
            message.postValue(messageFor(status));
        });
        return true;
    }

    private static String messageFor(int status) {
        switch (status) {
            case MedicineApi.UNREACHABLE:
                return "Can't reach the server. Check the address and Wi-Fi";
            case HttpURLConnection.HTTP_BAD_REQUEST:
                // Django's answer to a host that it does not know.
                return "The server refuses this address. Add it to DJANGO_ALLOWED_HOSTS";
            default:
                return "Connected to the server";
        }
    }

    private void fail(String reason) {
        message.postValue(reason);
        state.postValue(ScanState.IDLE);
    }

    /** Whether this result is being shown for the first time, not after a rotation. */
    boolean isNew(ScanState shown) {
        if (shown == lastShown) return false;
        lastShown = shown;
        return true;
    }

    void scanAgain() {
        if (state.getValue() != ScanState.SCANNING) state.setValue(ScanState.IDLE);
    }

    @Override
    protected void onCleared() {
        worker.shutdownNow();
        checker.shutdownNow();
    }
}
