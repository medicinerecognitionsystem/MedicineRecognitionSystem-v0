package np.edu.mrs.medrec.ui;

import android.content.Context;
import android.view.View;
import android.widget.ImageView;
import androidx.core.content.ContextCompat;
import androidx.core.widget.TextViewCompat;
import com.google.android.material.bottomsheet.BottomSheetBehavior;
import com.google.android.material.bottomsheet.BottomSheetDialog;
import com.google.android.material.button.MaterialButton;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import np.edu.mrs.medrec.R;
import np.edu.mrs.medrec.data.Medicine;
import np.edu.mrs.medrec.data.Photo;
import np.edu.mrs.medrec.data.ScanResult;
import np.edu.mrs.medrec.data.SpokenResult;
import np.edu.mrs.medrec.databinding.ItemMedicineBinding;
import np.edu.mrs.medrec.databinding.SheetResultBinding;

/** What was found, in a standard sheet that can be swiped away. */
final class ResultSheet extends BottomSheetDialog {
    ResultSheet(Context context, ScanResult result, Photo photo, Speaker speaker) {
        super(context);
        SheetResultBinding sheet = SheetResultBinding.inflate(getLayoutInflater());
        setContentView(sheet.getRoot());

        for (int i = 0; i < result.medicines().size(); i++) {
            ItemMedicineBinding item =
                    ItemMedicineBinding.inflate(getLayoutInflater(), sheet.medicines, true);
            show(result.medicines().get(i), item);
            if (i == 0) {
                item.divider.setVisibility(View.GONE);
                load(photo, item.photo);
                connect(item.speech, speaker, SpokenResult.sentences(result));
            } else {
                // Only the first medicine gets the photo, the loud name
                // and the button, which covers them all.
                item.photo.setVisibility(View.GONE);
                item.speech.setVisibility(View.GONE);
                TextViewCompat.setTextAppearance(
                        item.name, R.style.TextAppearance_MedRec_Title);
            }
        }
        sheet.scanAnother.setOnClickListener(view -> cancel());

        // As tall as its content, so the button is never below the edge.
        getBehavior().setSkipCollapsed(true);
        getBehavior().setState(BottomSheetBehavior.STATE_EXPANDED);
    }

    private static void show(Medicine medicine, ItemMedicineBinding item) {
        item.name.setText(medicine.genericName());
        item.purpose.setText(medicine.purposeText());
        item.purpose.setVisibility(visibleIf(medicine.hasPurpose()));
        item.warningTitle.setText(medicine.warningTitle());
        item.warningText.setText(medicine.warningText());
        item.warning.setVisibility(visibleIf(medicine.hasWarning()));
        item.noDetails.setVisibility(visibleIf(!medicine.hasPurpose() && !medicine.hasWarning()));
    }

    /** The button shows whether the result is being read out, and changes it. */
    private void connect(MaterialButton button, Speaker speaker, List<String> sentences) {
        speaker.state().observe(this, state -> {
            boolean isSpeaking = state == Speaker.State.SPEAKING;
            button.setVisibility(visibleIf(state != Speaker.State.UNAVAILABLE));
            button.setIconResource(isSpeaking ? R.drawable.ic_volume_on : R.drawable.ic_volume_off);
            button.setContentDescription(getContext().getString(
                    isSpeaking ? R.string.stop_reading : R.string.read_aloud));
        });
        button.setOnClickListener(view -> {
            if (speaker.state().getValue() == Speaker.State.SPEAKING) {
                speaker.stop();
            } else {
                speaker.speak(sentences);
            }
        });
    }

    /** Decodes off the main thread. */
    private static void load(Photo photo, ImageView view) {
        view.setClipToOutline(true);
        CompletableFuture.supplyAsync(photo::thumbnail).thenAcceptAsync(
                view::setImageBitmap, ContextCompat.getMainExecutor(view.getContext()));
    }

    private static int visibleIf(boolean condition) {
        return condition ? View.VISIBLE : View.GONE;
    }
}
