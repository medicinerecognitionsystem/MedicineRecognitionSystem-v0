package np.edu.mrs.medrec.ui;

import android.Manifest;
import android.content.ContentResolver;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.provider.Settings;
import android.text.SpannableString;
import android.text.Spanned;
import android.text.style.ForegroundColorSpan;
import android.view.View;
import androidx.activity.EdgeToEdge;
import androidx.activity.SystemBarStyle;
import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.PickVisualMediaRequest;
import androidx.activity.result.contract.ActivityResultContracts.PickVisualMedia;
import androidx.activity.result.contract.ActivityResultContracts.RequestPermission;
import androidx.appcompat.app.AppCompatActivity;
import androidx.camera.core.TorchState;
import androidx.core.content.ContextCompat;
import androidx.core.graphics.Insets;
import androidx.core.view.HapticFeedbackConstantsCompat;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.fragment.app.FragmentManager;
import androidx.lifecycle.ViewModelProvider;
import com.google.android.material.snackbar.Snackbar;
import java.io.ByteArrayOutputStream;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import np.edu.mrs.medrec.R;
import np.edu.mrs.medrec.data.SpokenResult;
import np.edu.mrs.medrec.databinding.ActivityMainBinding;

/**
 * The single screen of the app: aim, capture, read. There is no home screen;
 * opening the app puts you in the viewfinder, which stays live throughout.
 */
public final class MainActivity extends AppCompatActivity {
    private ActivityMainBinding views;
    private ScannerViewModel scanner;
    private CameraSession camera;
    private Speaker speaker;
    private ResultSheet sheet;

    private boolean isCameraStarted;
    private boolean isCameraReady;
    private CameraSession.Problem problem;

    private final ActivityResultLauncher<String> permissionRequest =
            registerForActivityResult(new RequestPermission(), isGranted -> {
                if (!isGranted) showCamera(CameraSession.Problem.PERMISSION);
            });

    private final ActivityResultLauncher<PickVisualMediaRequest> photoPicker =
            registerForActivityResult(new PickVisualMedia(), uri -> {
                if (uri != null) {
                    ContentResolver resolver = getApplicationContext().getContentResolver();
                    scanner.scan(() -> read(resolver, uri));
                }
            });

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        // Always light, so the bars need dark icons whatever the system theme.
        SystemBarStyle light = SystemBarStyle.light(Color.TRANSPARENT, Color.TRANSPARENT);
        EdgeToEdge.enable(this, light, light);

        views = ActivityMainBinding.inflate(getLayoutInflater());
        setContentView(views.getRoot());
        ViewCompat.setOnApplyWindowInsetsListener(views.root, (view, insets) -> {
            Insets safe = insets.getInsets(
                    WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout());
            view.setPadding(safe.left, safe.top, safe.right, safe.bottom);
            return insets;
        });
        views.wordmark.setText(wordmark());

        scanner = new ViewModelProvider(this, ScannerViewModel.FACTORY)
                .get(ScannerViewModel.class);
        camera = new CameraSession(getApplicationContext());
        speaker = new Speaker(getApplicationContext());
        views.preview.setController(camera.controller);

        views.shutter.setOnClickListener(view -> scanner.scan(camera::takePhoto));
        views.pickPhoto.setOnClickListener(view -> pickPhoto());
        views.pickPhotoWide.setOnClickListener(view -> pickPhoto());
        views.torch.setOnClickListener(
                view -> camera.controller.enableTorch(views.torch.isChecked()));
        views.openSettings.setOnClickListener(view -> openSettings());
        views.server.setOnClickListener(view -> askForServer());

        camera.controller.getTorchState().observe(this, torch -> {
            boolean isOn = torch == TorchState.ON;
            views.torch.setChecked(isOn);
            views.torch.setIconResource(
                    isOn ? R.drawable.ic_flashlight_on : R.drawable.ic_flashlight_off);
        });
        scanner.state().observe(this, state -> {
            showControls();
            showResult(state);
        });
        scanner.message().observe(this, this::showMessage);

        if (!hasCameraPermission()) {
            if (savedInstanceState == null) {
                permissionRequest.launch(Manifest.permission.CAMERA);
            } else {
                showCamera(CameraSession.Problem.PERMISSION);
            }
        }
    }

    /** Also picks up a permission granted in Settings while the app was away. */
    @Override
    protected void onResume() {
        super.onResume();
        if (hasCameraPermission() && !isCameraStarted) {
            isCameraStarted = true;
            camera.start(this, this::showCamera);
        }
    }

    @Override
    protected void onStop() {
        speaker.stop();
        super.onStop();
    }

    @Override
    protected void onDestroy() {
        // The result outlives a rotation, and the new activity shows it again.
        if (sheet != null) sheet.dismiss();
        speaker.close();
        super.onDestroy();
    }

    /** @param problem why there is no camera, or null when it is running. */
    private void showCamera(CameraSession.Problem problem) {
        this.problem = problem;
        isCameraReady = problem == null;
        views.noCamera.setVisibility(isCameraReady ? View.GONE : View.VISIBLE);
        if (problem != null) {
            views.noCameraTitle.setText(problem.title);
            views.openSettings.setVisibility(
                    problem == CameraSession.Problem.PERMISSION ? View.VISIBLE : View.GONE);
        }
        showControls();
    }

    private void showControls() {
        boolean isBusy = scanner.state().getValue() == ScanState.SCANNING;
        boolean hasBar = problem == null || isBusy;
        views.captureBar.setVisibility(hasBar ? View.VISIBLE : View.GONE);
        views.pickPhotoWide.setVisibility(hasBar ? View.GONE : View.VISIBLE);
        views.viewfinder.setBusy(isBusy);
        views.shutter.setState(isCameraReady, isBusy);
        views.pickPhoto.setEnabled(!isBusy);
        views.torch.setEnabled(!isBusy);
        views.torch.setVisibility(isCameraReady && camera.hasTorch() ? View.VISIBLE : View.GONE);
    }

    private void showResult(ScanState state) {
        if (state.phase() != ScanState.Phase.DONE || sheet != null) return;
        sheet = new ResultSheet(this, state.result(), state.photo(), speaker);
        sheet.setOnCancelListener(dialog -> {
            sheet = null;
            speaker.stop();
            scanner.scanAgain();
        });
        sheet.show();
        if (scanner.isNew(state)) {
            ViewCompat.performHapticFeedback(views.root, HapticFeedbackConstantsCompat.CONFIRM);
            speaker.speak(SpokenResult.sentences(state.result()));
        }
    }

    private void showMessage(String message) {
        if (message == null) return;
        Snackbar.make(views.root, message, Snackbar.LENGTH_LONG)
                .setAnchorView(views.controls)
                .show();
        scanner.messageShown();
    }

    private void pickPhoto() {
        photoPicker.launch(new PickVisualMediaRequest.Builder()
                .setMediaType(PickVisualMedia.ImageOnly.INSTANCE)
                .build());
    }

    private void askForServer() {
        FragmentManager fragments = getSupportFragmentManager();
        // Two quick taps must not open it twice.
        if (fragments.isStateSaved() || fragments.findFragmentByTag(ServerSheet.TAG) != null) {
            return;
        }
        new ServerSheet().showNow(fragments, ServerSheet.TAG);
    }

    private void openSettings() {
        startActivity(new Intent(
                Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                Uri.fromParts("package", getPackageName(), null)));
    }

    private boolean hasCameraPermission() {
        return ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA)
                == PackageManager.PERMISSION_GRANTED;
    }

    /** The two halves of the name in two colours. */
    private CharSequence wordmark() {
        SpannableString name = new SpannableString(getString(R.string.app_name));
        name.setSpan(new ForegroundColorSpan(getColor(R.color.dusk)), "Med".length(),
                name.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        return name;
    }

    private static byte[] read(ContentResolver resolver, Uri uri) throws IOException {
        try (InputStream stream = resolver.openInputStream(uri)) {
            if (stream == null) throw new FileNotFoundException(uri.toString());
            ByteArrayOutputStream output = new ByteArrayOutputStream();
            byte[] buffer = new byte[8192];
            int count;
            while ((count = stream.read(buffer)) != -1) output.write(buffer, 0, count);
            return output.toByteArray();
        } catch (SecurityException e) {
            throw new IOException(e);
        }
    }
}
