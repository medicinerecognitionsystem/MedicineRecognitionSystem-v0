package np.edu.mrs.medrec.ui;

import np.edu.mrs.medrec.data.Photo;
import np.edu.mrs.medrec.data.ScanResult;

/** Where the scan is. {@code result} and {@code photo} are set only when done. */
record ScanState(Phase phase, ScanResult result, Photo photo) {
    enum Phase { IDLE, SCANNING, DONE }

    static final ScanState IDLE = new ScanState(Phase.IDLE, null, null);
    static final ScanState SCANNING = new ScanState(Phase.SCANNING, null, null);

    static ScanState done(ScanResult result, Photo photo) {
        return new ScanState(Phase.DONE, result, photo);
    }
}
