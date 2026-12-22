package cat.narezany.margyt;

import android.animation.ValueAnimator;
import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RectF;
import android.view.MotionEvent;
import android.view.View;
import android.view.accessibility.AccessibilityNodeInfo;

/** MaterialSwitch geometry rendered with Canvas for the APK injection build. */
public final class M3Switch extends View {

    /** Kept public so a screen that has to change its structure can wait for the motion. */
    public static final long ANIMATION_DURATION_MS = 300L;

    public interface OnChanged {
        void onChanged(boolean checked);
    }

    private static final int TRACK_WIDTH = 52;
    private static final int TRACK_HEIGHT = 32;

    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF box = new RectF();

    private int trackOff, trackOn, thumbOff, thumbOn;
    private boolean checked;
    private float position;  // 0 off, 1 on
    private OnChanged listener;
    private ValueAnimator animator;
    private boolean interruptingAnimation;

    public M3Switch(Context context) {
        super(context);
        setClickable(true);
        setFocusable(true);
        colours(Accent.colour(), 0xFFA9A9AE, 0xFF202024);
    }

    public void colours(int accent, int off, int surface) {
        thumbOff = NavBar.readable(off, surface, Color.WHITE, 3f);
        trackOff = blend(surface, thumbOff, 0.12f);
        trackOn = NavBar.readable(accent | 0xFF000000, surface, thumbOff, 3f);
        thumbOn = SettingsHome.readableOn(trackOn);
        invalidate();
    }

    public void setChecked(boolean value) {
        setChecked(value, false);
    }

    public void setChecked(boolean value, boolean animate) {
        if (checked == value && (position == (value ? 1f : 0f))) return;
        if (animator != null) {
            // Keep the interpolated position. Snapping to the old or new end
            // point here is visible when someone taps the row twice quickly.
            interruptingAnimation = true;
            animator.cancel();
            animator = null;
            interruptingAnimation = false;
        }
        checked = value;
        if (!animate || !Motion.enabled(getContext())) {
            position = value ? 1f : 0f;
            invalidate();
            return;
        }
        animator = ValueAnimator.ofFloat(position, value ? 1f : 0f);
        animator.setDuration(ANIMATION_DURATION_MS);
        animator.setInterpolator(new android.view.animation.DecelerateInterpolator(1.4f));
        animator.addUpdateListener(a -> {
            position = (Float) a.getAnimatedValue();
            invalidate();
        });
        animator.addListener(new android.animation.AnimatorListenerAdapter() {
            @Override
            public void onAnimationEnd(android.animation.Animator animation) {
                if (!interruptingAnimation && animation == animator) {
                    position = checked ? 1f : 0f;
                    animator = null;
                    invalidate();
                }
            }
        });
        animator.start();
    }

    public boolean isChecked() {
        return checked;
    }

    public void setOnChanged(OnChanged listener) {
        this.listener = listener;
    }

    @Override
    public boolean onTouchEvent(MotionEvent event) {
        if (!isEnabled()) return false;
        switch (event.getActionMasked()) {
            case MotionEvent.ACTION_DOWN:
                setPressed(true);
                return true;
            case MotionEvent.ACTION_CANCEL:
                setPressed(false);
                return true;
            case MotionEvent.ACTION_UP:
                boolean inside = event.getX() >= 0 && event.getX() < getWidth()
                        && event.getY() >= 0 && event.getY() < getHeight();
                setPressed(false);
                if (inside) performClick();
                return true;
            default:
                return true;
        }
    }

    /**
     * The one place the switch changes, so everything that can press it works.
     *
     * TalkBack and a keyboard call this and never touch the screen; the toggle
     * used to live in the touch handler, where neither of them could reach it.
     */
    @Override
    public boolean performClick() {
        if (!isEnabled()) return false;
        setChecked(!checked, true);
        if (listener != null) listener.onChanged(checked);
        super.performClick();
        return true;
    }

    @Override
    public void onInitializeAccessibilityNodeInfo(AccessibilityNodeInfo info) {
        super.onInitializeAccessibilityNodeInfo(info);
        info.setClassName("android.widget.Switch");
        info.setCheckable(true);
        info.setChecked(checked);
    }

    @Override
    protected void onMeasure(int widthSpec, int heightSpec) {
        setMeasuredDimension(resolveSize(dp(TRACK_WIDTH), widthSpec),
                resolveSize(dp(TRACK_HEIGHT), heightSpec));
    }

    @Override
    protected void onDraw(Canvas canvas) {
        float width = Math.min(getWidth(), dp(TRACK_WIDTH));
        float height = Math.min(getHeight(), dp(TRACK_HEIGHT));
        float scale = Math.min(width / TRACK_WIDTH, height / TRACK_HEIGHT);
        float cx = getWidth() / 2f;
        float cy = getHeight() / 2f;
        box.set(cx - 26f * scale, cy - 16f * scale, cx + 26f * scale, cy + 16f * scale);

        paint.setStyle(Paint.Style.FILL);
        paint.setColor(blend(trackOff, trackOn, position));
        canvas.drawRoundRect(box, 16f * scale, 16f * scale, paint);

        if (position < 1f) {
            paint.setStyle(Paint.Style.STROKE);
            paint.setStrokeWidth(2f * scale);
            paint.setColor(blend(thumbOff, trackOn, position));
            box.inset(scale, scale);
            canvas.drawRoundRect(box, 15f * scale, 15f * scale, paint);
        }

        float direction = getLayoutDirection() == LAYOUT_DIRECTION_RTL ? -1f : 1f;
        float thumbX = cx + direction * (20f * position - 10f) * scale;
        float radius = isPressed() ? 14f : 8f + 4f * position;
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(blend(thumbOff, thumbOn, position));
        canvas.drawCircle(thumbX, cy, radius * scale, paint);
    }

    @Override
    protected void drawableStateChanged() {
        super.drawableStateChanged();
        invalidate();
    }

    private static int blend(int from, int to, float amount) {
        float t = Math.max(0f, Math.min(1f, amount));
        return Color.argb(
                Math.round(Color.alpha(from) + (Color.alpha(to) - Color.alpha(from)) * t),
                Math.round(Color.red(from) + (Color.red(to) - Color.red(from)) * t),
                Math.round(Color.green(from) + (Color.green(to) - Color.green(from)) * t),
                Math.round(Color.blue(from) + (Color.blue(to) - Color.blue(from)) * t));
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

}
