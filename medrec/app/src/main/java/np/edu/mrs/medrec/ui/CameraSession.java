package np.edu.mrs.medrec.ui;

import android.content.Context;
import android.util.Size;
import androidx.annotation.NonNull;
import androidx.annotation.StringRes;
import androidx.camera.core.CameraSelector;
import androidx.camera.core.ImageCapture;
import androidx.camera.core.ImageCaptureException;
import androidx.camera.core.resolutionselector.ResolutionSelector;
import androidx.camera.core.resolutionselector.ResolutionStrategy;
import androidx.camera.view.CameraController;
import androidx.camera.view.LifecycleCameraController;
import androidx.core.content.ContextCompat;
import androidx.lifecycle.LifecycleOwner;
import java.io.ByteArrayOutputStream;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executor;
import java.util.function.Consumer;
import np.edu.mrs.medrec.R;
import np.edu.mrs.medrec.ui.ScannerViewModel.CaptureException;

/** The camera as the screen needs it: start, take a photo, light. */
final class CameraSession {
    /** Why there is no viewfinder. */
    enum Problem {
        PERMISSION(R.string.camera_off),
        MISSING(R.string.camera_missing),
        FAILED(R.string.camera_failed);

        @StringRes final int title;

        Problem(@StringRes int title) {
            this.title = title;
        }
    }

    final LifecycleCameraController controller;
    private final Executor mainThread;

    CameraSession(Context context) {
        mainThread = ContextCompat.getMainExecutor(context);
        controller = new LifecycleCameraController(context);
        controller.setEnabledUseCases(CameraController.IMAGE_CAPTURE);
        // 720p is plenty for OCR on printed text and keeps uploads quick.
        controller.setImageCaptureResolutionSelector(new ResolutionSelector.Builder()
                .setResolutionStrategy(new ResolutionStrategy(
                        new Size(1280, 720),
                        ResolutionStrategy.FALLBACK_RULE_CLOSEST_HIGHER_THEN_LOWER))
                .build());
    }

    /** Starts the live preview, then reports null, or why it could not start. */
    void start(LifecycleOwner owner, Consumer<Problem> onStarted) {
        controller.getInitializationFuture()
                .addListener(() -> onStarted.accept(bind(owner)), mainThread);
    }

    private Problem bind(LifecycleOwner owner) {
        try {
            CameraSelector selector;
            if (controller.hasCamera(CameraSelector.DEFAULT_BACK_CAMERA)) {
                selector = CameraSelector.DEFAULT_BACK_CAMERA;
            } else if (controller.hasCamera(CameraSelector.DEFAULT_FRONT_CAMERA)) {
                selector = CameraSelector.DEFAULT_FRONT_CAMERA;
            } else {
                return Problem.MISSING;
            }
            controller.setCameraSelector(selector);
            controller.bindToLifecycle(owner);
            return null;
        } catch (RuntimeException e) {
            return Problem.FAILED;
        }
    }

    boolean hasTorch() {
        return controller.getCameraInfo() != null && controller.getCameraInfo().hasFlashUnit();
    }

    /**
     * Takes one photo as JPEG, with its orientation recorded in EXIF. Blocking:
     * call it off the main thread. The preview keeps running throughout.
     */
    byte[] takePhoto() throws CaptureException {
        CompletableFuture<byte[]> photo = new CompletableFuture<>();
        mainThread.execute(() -> {
            try {
                takePhoto(photo);
            } catch (IllegalStateException e) {
                photo.completeExceptionally(e);
            }
        });
        try {
            return photo.get();
        } catch (ExecutionException e) {
            throw new CaptureException(e.getCause());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new CaptureException(e);
        }
    }

    private void takePhoto(CompletableFuture<byte[]> photo) {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        controller.takePicture(
                new ImageCapture.OutputFileOptions.Builder(output).build(),
                mainThread,
                new ImageCapture.OnImageSavedCallback() {
                    @Override
                    public void onImageSaved(@NonNull ImageCapture.OutputFileResults results) {
                        photo.complete(output.toByteArray());
                    }

                    @Override
                    public void onError(@NonNull ImageCaptureException e) {
                        photo.completeExceptionally(e);
                    }
                });
    }
}
