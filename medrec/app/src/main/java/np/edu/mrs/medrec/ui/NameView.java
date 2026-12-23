package np.edu.mrs.medrec.ui;

import android.content.Context;
import android.text.TextPaint;
import android.util.AttributeSet;
import android.util.TypedValue;
import androidx.annotation.Nullable;
import androidx.appcompat.widget.AppCompatTextView;

/**
 * A medicine name that shrinks just enough to keep its longest word whole.
 * Android's own auto-sizing would break a word before shrinking it.
 */
public final class NameView extends AppCompatTextView {
    private static final float SMALLEST = 0.6f;
    private float fullSize = getTextSize();

    public NameView(Context context, @Nullable AttributeSet attributes) {
        super(context, attributes);
    }

    @Override
    public void setTextAppearance(int style) {
        super.setTextAppearance(style);
        fullSize = getTextSize();
    }

    @Override
    protected void onMeasure(int widthSpec, int heightSpec) {
        if (MeasureSpec.getMode(widthSpec) != MeasureSpec.UNSPECIFIED) {
            TextPaint paint = new TextPaint(getPaint());
            paint.setTextSize(fullSize);
            float longest = 1;
            for (String word : getText().toString().split("\\s+")) {
                longest = Math.max(longest, paint.measureText(word));
            }
            // A little slack, because text does not scale in exact proportion.
            float scale = (MeasureSpec.getSize(widthSpec) - 2) / longest;
            float size = fullSize * Math.max(SMALLEST, Math.min(1, scale));
            if (size != getTextSize()) setTextSize(TypedValue.COMPLEX_UNIT_PX, size);
        }
        super.onMeasure(widthSpec, heightSpec);
    }
}
