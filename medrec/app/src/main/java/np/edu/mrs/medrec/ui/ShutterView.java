package np.edu.mrs.medrec.ui;

import android.animation.ValueAnimator;
import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.util.AttributeSet;
import android.view.View;
import android.view.animation.LinearInterpolator;
import android.widget.Button;
import androidx.annotation.NonNull;
import androidx.annotation.Nullable;
import np.edu.mrs.medrec.R;

/** The one orange thing on the screen. It shrinks into a spinner while scanning. */
public final class ShutterView extends View {
    private static final float CORE_IDLE = 33;
    private static final float CORE_BUSY = 14;

    private final float density = getResources().getDisplayMetrics().density;
    private final Paint fill = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint ring = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final int sun = getContext().getColor(R.color.sun);
    private final int glow = getContext().getColor(R.color.glow);
    private final ValueAnimator turn = ValueAnimator.ofFloat(0, 360);
    private ValueAnimator resize = ValueAnimator.ofFloat(CORE_IDLE, CORE_IDLE);
    private float core = CORE_IDLE;
    private boolean isBusy;

    public ShutterView(Context context, @Nullable AttributeSet attributes) {
        super(context, attributes);
        setClickable(true);
        setFocusable(true);
        setContentDescription(context.getString(R.string.scan));
        ring.setStyle(Paint.Style.STROKE);
        ring.setStrokeCap(Paint.Cap.ROUND);
        ring.setStrokeWidth(4 * density);

        turn.setDuration(900);
        turn.setInterpolator(new LinearInterpolator());
        turn.setRepeatCount(ValueAnimator.INFINITE);
        turn.addUpdateListener(animation -> invalidate());
    }

    void setState(boolean canCapture, boolean isBusy) {
        setEnabled(canCapture && !isBusy);
        setAlpha(canCapture || isBusy ? 1 : 0.4f);
        if (isBusy == this.isBusy) return;

        this.isBusy = isBusy;
        setContentDescription(getContext().getString(isBusy ? R.string.scanning : R.string.scan));
        if (isBusy) {
            turn.start();
        } else {
            turn.cancel();
        }
        resize.cancel();
        resize = ValueAnimator.ofFloat(core, isBusy ? CORE_BUSY : CORE_IDLE).setDuration(250);
        resize.addUpdateListener(animation -> {
            core = (float) animation.getAnimatedValue();
            invalidate();
        });
        resize.start();
    }

    @Override
    protected void onDetachedFromWindow() {
        turn.cancel();
        resize.cancel();
        super.onDetachedFromWindow();
    }

    @Override
    protected void drawableStateChanged() {
        super.drawableStateChanged();
        invalidate();
    }

    @Override
    public CharSequence getAccessibilityClassName() {
        return Button.class.getName();
    }

    @Override
    protected void onDraw(@NonNull Canvas canvas) {
        float x = getWidth() / 2f;
        float y = getHeight() / 2f;
        float radius = Math.min(x, y);

        fill.setColor(Color.WHITE);
        canvas.drawCircle(x, y, radius, fill);

        float ringRadius = radius - (isBusy ? 6 : 2) * density;
        ring.setColor(isBusy ? glow : sun);
        canvas.drawCircle(x, y, ringRadius, ring);
        if (isBusy) {
            ring.setColor(sun);
            canvas.drawArc(x - ringRadius, y - ringRadius, x + ringRadius, y + ringRadius,
                    (float) turn.getAnimatedValue() - 90, 100, false, ring);
        }

        // Gives way slightly under the finger.
        fill.setColor(sun);
        canvas.drawCircle(x, y, core * density * (isPressed() ? 0.92f : 1), fill);
    }
}
