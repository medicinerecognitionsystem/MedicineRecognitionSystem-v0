package np.edu.mrs.medrec.ui;

import android.app.Dialog;
import android.os.Bundle;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import androidx.annotation.NonNull;
import androidx.annotation.Nullable;
import androidx.lifecycle.ViewModelProvider;
import com.google.android.material.bottomsheet.BottomSheetBehavior;
import com.google.android.material.bottomsheet.BottomSheetDialog;
import com.google.android.material.bottomsheet.BottomSheetDialogFragment;
import np.edu.mrs.medrec.R;
import np.edu.mrs.medrec.databinding.SheetServerBinding;

/**
 * Asks for the backend's address, in the same kind of sheet as a result. A
 * fragment, so it survives a rotation with its text.
 */
public final class ServerSheet extends BottomSheetDialogFragment {
    static final String TAG = "server";

    private ScannerViewModel scanner;
    private SheetServerBinding views;

    @NonNull
    @Override
    public Dialog onCreateDialog(@Nullable Bundle savedInstanceState) {
        BottomSheetDialog dialog = (BottomSheetDialog) super.onCreateDialog(savedInstanceState);
        dialog.getBehavior().setSkipCollapsed(true);
        dialog.getBehavior().setState(BottomSheetBehavior.STATE_EXPANDED);
        return dialog;
    }

    @NonNull
    @Override
    public View onCreateView(@NonNull LayoutInflater inflater, @Nullable ViewGroup container,
            @Nullable Bundle savedInstanceState) {
        views = SheetServerBinding.inflate(inflater, container, false);
        return views.getRoot();
    }

    @Override
    public void onViewCreated(@NonNull View view, @Nullable Bundle savedInstanceState) {
        scanner = new ViewModelProvider(requireActivity(), ScannerViewModel.FACTORY)
                .get(ScannerViewModel.class);
        if (savedInstanceState == null) views.address.setText(scanner.typedAddress());
        views.save.setOnClickListener(button -> save());
        views.address.setOnEditorActionListener((field, action, event) -> {
            save();
            return true;
        });
        // The text under the box, or the error: as wide as the box, and a little lower.
        View note = views.addressField.getChildAt(1);
        int gap = Math.round(4 * getResources().getDisplayMetrics().density);
        note.setPadding(0, note.getPaddingTop() + gap, 0, note.getPaddingBottom());
    }

    @Override
    public void onViewStateRestored(@Nullable Bundle savedInstanceState) {
        super.onViewStateRestored(savedInstanceState);
        // After a rotation has put the text back, so that an error stays too.
        views.address.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int i, int j, int k) { }
            @Override public void onTextChanged(CharSequence s, int i, int j, int k) { }
            @Override public void afterTextChanged(Editable text) {
                views.addressField.setError(null);
            }
        });
    }

    @Override
    public void onDestroyView() {
        views = null;
        super.onDestroyView();
    }

    private void save() {
        if (scanner.saveAddress(String.valueOf(views.address.getText()))) {
            dismiss();
        } else {
            views.addressField.setError(getString(R.string.server_address_error));
        }
    }
}
