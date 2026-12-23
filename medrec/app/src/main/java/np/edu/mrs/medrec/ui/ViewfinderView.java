package np.edu.mrs.medrec.ui;

import android.animation.ValueAnimator;
import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.util.AttributeSet;
import android.view.View;
import android.view.animation.AccelerateDecelerateInterpolator;
import androidx.annotation.NonNull;
import androidx.annotation.Nullable;
import np.edu.mrs.medrec.R;

/**
 * Corner brackets over the live preview, showing where the name goes. Still while
 * aiming, so nothing competes with the label; while scanning they turn orange and
 * breathe, which says "working" without words.
 */
public final class ViewfinderView extends View {
    /** Wider than tall: generic names are long single words across a box face. */
    private static final float ASPECT_RATIO = 1.45f;
    private static final float MAX_HEIGHT_FRACTION = 0.6f;

    private final float density = getResources().getDisplayMetrics().density;
    private final Paint dim = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint stroke = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path surround = new Path();
    private final Path brackets = new Path();
    private final RectF hole = new RectF();
    private final ValueAnimator breath = ValueAnimator.ofFloat(0, 1);
    private boolean isBusy;

    public ViewfinderView(Context context, @Nullable AttributeSet attributes) {
        super(context, attributes);
        dim.setColor(Color.argb(0.4f, 0, 0, 0));
        stroke.setStyle(Paint.Style.STROKE);
        stroke.setStrokeCap(Paint.Cap.ROUND);
        stroke.setStrokeWidth(4.5f * density);
        stroke.setColor(Color.WHITE);

        breath.setDuration(800);
        breath.setInterpolator(new AccelerateDecelerateInterpolator());
        breath.setRepeatMode(ValueAnimator.REVERSE);
        breath.setRepeatCount(ValueAnimator.INFINITE);
        breath.addUpdateListener(animation -> invalidate());
    }

    /** The width of the framing window centred in a preview of the given size. */
    static float windowWidth(float width, float height, float inset) {
        return Math.min(width - inset * 2, height * MAX_HEIGHT_FRACTION * ASPECT_RATIO);
    }

    static float windowHeight(float windowWidth) {
        return windowWidth / ASPECT_RATIO;
    }

    void setBusy(boolean isBusy) {
        // Not breath.isStarted(): with animations turned off in the system
        // settings, it ends at once.
        if (isBusy == this.isBusy) return;
        this.isBusy = isBusy;
        stroke.setColor(isBusy ? getContext().getColor(R.color.sun) : Color.WHITE);
        if (isBusy) {
            breath.start();
        } else {
            breath.cancel();
        }
        invalidate();
    }

    @Override
    protected void onDetachedFromWindow() {
        breath.cancel();
        super.onDetachedFromWindow();
    }

    @Override
    protected void onDraw(@NonNull Canvas canvas) {
        float squeeze = breath.isStarted() ? 12 * density * (float) breath.getAnimatedValue() : 0;
        float halfWidth = windowWidth(getWidth(), getHeight(), 24 * density) / 2;
        float halfHeight = windowHeight(halfWidth * 2) / 2 - squeeze;
        halfWidth -= squeeze;
        float x = getWidth() / 2f;
        float y = getHeight() / 2f;
        float radius = 24 * density;

        // The hole starts a little inside the brackets, which leaves them on the
        // dimmed area, where white shows up even around a white box.
        float gap = 7 * density;
        hole.set(x - halfWidth + gap, y - halfHeight + gap, x + halfWidth - gap, y + halfHeight - gap);
        surround.rewind();
        surround.setFillType(Path.FillType.EVEN_ODD);
        surround.addRect(0, 0, getWidth(), getHeight(), Path.Direction.CW);
        surround.addRoundRect(hole, radius - gap, radius - gap, Path.Direction.CW);
        canvas.drawPath(surround, dim);

        brackets.rewind();
        addCorner(x - halfWidth, y - halfHeight, 1, 1, radius);
        addCorner(x + halfWidth, y - halfHeight, -1, 1, radius);
        addCorner(x - halfWidth, y + halfHeight, 1, -1, radius);
        addCorner(x + halfWidth, y + halfHeight, -1, -1, radius);
        canvas.drawPath(brackets, stroke);
    }

    /** One corner: a leg, the arc around it, and the other leg. */
    private void addCorner(float x, float y, int dx, int dy, float radius) {
        float reach = radius + 18 * density;
        brackets.moveTo(x, y + dy * reach);
        brackets.lineTo(x, y + dy * radius);
        brackets.quadTo(x, y, x + dx * radius, y);
        brackets.lineTo(x + dx * reach, y);
    }
}
