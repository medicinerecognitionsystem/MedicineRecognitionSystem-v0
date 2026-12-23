package np.edu.mrs.medrec.ui;

import androidx.lifecycle.LiveData;
import androidx.lifecycle.MutableLiveData;
import androidx.lifecycle.ViewModel;
import java.io.IOException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import np.edu.mrs.medrec.BuildConfig;
import np.edu.mrs.medrec.data.MedicineApi;
import np.edu.mrs.medrec.data.Photo;
import np.edu.mrs.medrec.data.ScanException;
import np.edu.mrs.medrec.data.ScanResult;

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

    private final Identifier identifier;
    private final ExecutorService worker;
    private final MutableLiveData<ScanState> state = new MutableLiveData<>(ScanState.IDLE);
    private final MutableLiveData<String> message = new MutableLiveData<>();
    private ScanState lastShown;

    public ScannerViewModel() {
        this(new MedicineApi(BuildConfig.MRS_BASE_URL)::identify,
                Executors.newSingleThreadExecutor());
    }

    ScannerViewModel(Identifier identifier, ExecutorService worker) {
        this.identifier = identifier;
        this.worker = worker;
    }

    LiveData<ScanState> state() {
        return state;
    }

    /** Why the last scan failed, or null. */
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
    }
}
