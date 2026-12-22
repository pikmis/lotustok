package cat.narezany.margyt;

import android.animation.ValueAnimator;
import android.app.Activity;
import android.app.Dialog;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RadialGradient;
import android.graphics.Rect;
import android.graphics.RectF;
import android.graphics.Shader;
import android.os.SystemClock;
import android.view.Gravity;
import android.view.GestureDetector;
import android.view.ScaleGestureDetector;
import android.view.MotionEvent;
import android.widget.OverScroller;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;

import java.io.IOException;
import java.io.InputStream;
import java.util.Random;

/** Full-screen winter scene. The detailed artwork is rendered by assets/make_winter_tree.py. */
final class WinterTree extends View {
    private static final int SKY = 0xff080e2e;
    private static final int SNOW = 0xff0a1438;
    private static final int FLAKES = 82;
    private final float[] flakes = new float[FLAKES * 3];
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
    private final Paint light = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Rect source = new Rect();
    private final RectF target = new RectF();
    private final int headerHeight;
    private Bitmap landscape, ornaments;
    private final Rect clip = new Rect();
    private boolean playing;
    private long elapsed, lastFrame;

    static Dialog show(Activity activity, String uid, org.json.JSONObject state) {
        Dialog dialog = new Dialog(activity, android.R.style.Theme_Material_NoActionBar);
        dialog.getWindow().setStatusBarColor(SKY);
        dialog.getWindow().setNavigationBarColor(SNOW);
        FrameLayout root = new FrameLayout(activity);
        root.setFitsSystemWindows(true);
        root.setBackgroundColor(SKY);
        float dp = activity.getResources().getDisplayMetrics().density;
        int pad = Math.round(12 * dp);
        WinterTree scene = new WinterTree(activity, Math.round(60 * dp));
        root.addView(scene);
        root.addView(scene.effects);
        scene.controls = new WinterControls(activity, dialog, scene, uid, state);


        LinearLayout bar = new LinearLayout(activity);
        bar.setGravity(Gravity.CENTER_VERTICAL);
        bar.setPadding(pad, pad, pad, 0);
        View back = button(activity, "arrow_forward");
        back.setScaleX(-1f);
        back.setContentDescription(Local.of("Назад"));
        back.setOnClickListener(v -> dialog.dismiss());
        bar.addView(back);

        bar.addView(scene.controls.header, new LinearLayout.LayoutParams(0, -2, 1f));

        FrameLayout pause = button(activity, "pause");
        if (!scene.playing) pause.setVisibility(INVISIBLE);
        pause.setContentDescription(Local.of("Приостановить анимацию"));
        pause.setOnClickListener(v -> {
            scene.playing = !scene.playing;
            if (!scene.playing) scene.stopMotion();
            scene.lastFrame = 0;
            scene.invalidate();
            scene.effects.invalidate();
            pause.setContentDescription(Local.of(scene.playing
                    ? "Приостановить анимацию" : "Продолжить анимацию"));
            ((ImageView) pause.getChildAt(0)).setImageDrawable(
                    SettingsGlyph.make(scene.playing ? "pause" : "play_arrow", Color.WHITE));
        });
        bar.addView(pause);
        root.addView(bar, new FrameLayout.LayoutParams(-1, -2));
        root.addView(scene.controls);
        dialog.setContentView(root);
        dialog.show();

        // Decode only when opened, away from the settings UI thread.
        new Thread(() -> {
            Bitmap image = null, sheet = null;
            try (InputStream stream = activity.getAssets().open("margyt/winter_tree.webp");
                 InputStream sprites = activity.getAssets().open("margyt/winter_ornaments.png")) {
                sheet = BitmapFactory.decodeStream(sprites);
                image = BitmapFactory.decodeStream(stream);
            } catch (IOException error) {
                Diary.note("winter tree: " + error);
            }
            Bitmap result = image, tiles = sheet;
            activity.runOnUiThread(() -> {
                if (!dialog.isShowing()) return;
                if (result == null || tiles == null) {
                    dialog.dismiss();
                    return;
                }
                scene.ornaments = tiles;
                scene.controls.artReady();
                scene.landscape = result;
                scene.invalidate();
                scene.effects.invalidate();
            });
        }, "LotusWinter").start();
        return dialog;
    }

    private static FrameLayout button(Activity activity, String icon) {
        return (FrameLayout) Expressive.roundButton(activity, SettingsGlyph.make(icon, Color.WHITE),
                0x14ffffff, 0x40ffffff, Color.WHITE, 48);
    }

    private final GestureDetector taps;
    private final ScaleGestureDetector pinch;
    private final OverScroller coast;
    private ValueAnimator transition;
    private boolean overview;
    private WinterOrnaments.Ornament labelled;
    private float zoom = 1, panX, panY;
    private float baseScale, top;
    private final View effects;
    private WinterControls controls;
    private int pendingSlot = -1, pendingStyle;
    private WinterOrnaments slots;
    private WinterOrnaments.Ornament[] items;
    private WinterOrnaments.Ornament selected;

    private WinterTree(Activity activity, int headerHeight) {
        super(activity);
        coast = new OverScroller(activity);
        this.headerHeight = headerHeight;
        effects = new View(activity) {
            @Override protected void onDraw(Canvas canvas) { drawWeather(canvas); }
        };
        pinch = new ScaleGestureDetector(activity, new ScaleGestureDetector.SimpleOnScaleGestureListener() {
            private float lastX, lastY;

            @Override public boolean onScaleBegin(ScaleGestureDetector detector) {
                lastX = detector.getFocusX();
                lastY = detector.getFocusY();
                return true;
            }

            @Override public boolean onScale(ScaleGestureDetector detector) {
                float x = detector.getFocusX(), y = detector.getFocusY();
                panX += x - lastX;
                panY += y - lastY;
                lastX = x;
                lastY = y;
                focus(zoom * detector.getScaleFactor(), x, y);
                return true;
            }
        });
        pinch.setQuickScaleEnabled(false);
        taps = new GestureDetector(activity, new GestureDetector.SimpleOnGestureListener() {
            @Override public boolean onDown(MotionEvent e) { return true; }

            @Override public boolean onScroll(MotionEvent start, MotionEvent end,
                                              float dx, float dy) {
                if (!pinch.isInProgress() && zoom > 1) {
                    panX -= dx;
                    panY -= dy;
                    refresh();
                }
                return true;
            }

            @Override public boolean onFling(MotionEvent start, MotionEvent end, float vx, float vy) {
                if (zoom <= 1 || !playing) return false;
                int limit = (int) (getWidth() * (zoom - 1) * .5f);
                coast.fling(Math.round(panX), Math.round(panY), (int) vx, (int) vy,
                        -limit, limit, (int) ((getHeight()-top)*(1-zoom)), 0);
                postInvalidateOnAnimation();
                return true;
            }

            @Override public boolean onDoubleTap(MotionEvent e) {
                selected = null;
                if (zoom >= 6) {
                    moveTo(1, 0, 0);
                } else {
                    float level = zoom < 3 ? 4 : 9;
                    moveTo(level, (getWidth()*.5f + panX - e.getX()) * level / zoom,
                            (getHeight()-top)*.5f + (top + panY - e.getY()) * level / zoom);
                }
                return true;
            }

            @Override public boolean onSingleTapConfirmed(MotionEvent e) {
                pick(e.getX(), e.getY());
                return true;
            }
        });
        playing = Motion.enabled(activity);
        Random random = new Random(1224);
        for (int i = 0; i < flakes.length; i++) flakes[i] = random.nextFloat();
        light.setShader(new RadialGradient(0, 0, 1, new int[] {0xffffffe0, 0x99ffc04a, 0x00ff9028},
                new float[] {0, .28f, 1}, Shader.TileMode.CLAMP));
    }

    Bitmap icon(int style) {
        return ornaments == null ? null : Bitmap.createBitmap(ornaments, style*128, 0, 128, 128);
    }

    void populate(org.json.JSONArray rows, int capacity) {
        slots = new WinterOrnaments(capacity);
        items = new WinterOrnaments.Ornament[rows.length()];
        for (int i=0; i<items.length; i++) {
            org.json.JSONArray cell = rows.optJSONArray(i);
            items[i] = new WinterOrnaments.Ornament(cell.optInt(0), cell.optInt(1), null);
        }
        invalidate();
    }

    void previewSlot(int slot, int style) {
        pendingSlot = slot;
        pendingStyle = style;
        invalidate();
    }

    void overview() { moveTo(1, 0, 0); }

    void showSlot(int slot) {
        float level = Math.max(zoom, 7);
        moveTo(level, -slots.x[slot] * baseScale * level,
                (getHeight()-top)*.5f - slots.y[slot] * baseScale * level);
    }

    @Override public boolean onTouchEvent(MotionEvent event) {
        if (event.getActionMasked() == MotionEvent.ACTION_DOWN ||
                event.getActionMasked() == MotionEvent.ACTION_POINTER_DOWN) stopMotion();
        pinch.onTouchEvent(event);
        taps.onTouchEvent(event);
        return true;
    }

    private void pick(float px, float py) {
        if (baseScale <= 0) return;
        float scale = baseScale * zoom;
        float x = (px - getWidth()*.5f - panX) / scale;
        float y = (py - top - panY) / scale;
        if (controls.placing()) {
            boolean[] taken = new boolean[slots.x.length];
            for (WinterOrnaments.Ornament item : items) taken[item.slot] = true;
            int nearest = -1;
            double distance = Double.MAX_VALUE;
            for (int i=0; i<taken.length; i++) {
                if (taken[i]) continue;
                double d = Math.hypot(slots.x[i] - x, slots.y[i] - y);
                if (d < distance) { nearest = i; distance = d; }
            }
            if (nearest >= 0 && distance < 68) controls.choose(nearest);
            else Screen.say("Нажмите на ветку ёлки");
            return;
        }
        float best = Math.max(slots.radius, headerHeight*.32f / scale);
        selected = null;
        for (WinterOrnaments.Ornament item : items) {
            float dist = (float) Math.hypot(slots.x[item.slot] - x, slots.y[item.slot] - y);
            if (dist < best) {
                selected = item;
                best = dist;
            }
        }
        if (selected != null) {
            showSlot(selected.slot);
            controls.owner(selected.slot);
        } else refresh();
    }

    private void stopMotion() {
        coast.forceFinished(true);
        if (transition != null) {
            transition.cancel();
            transition = null;
        }
    }

    @Override protected void onDetachedFromWindow() {
        stopMotion();
        super.onDetachedFromWindow();
    }

    @Override public void computeScroll() {
        if (coast.computeScrollOffset()) {
            panX = coast.getCurrX();
            panY = coast.getCurrY();
            refresh();
            postInvalidateOnAnimation();
        }
    }

    private void moveTo(float level, float x, float y) {
        stopMotion();
        if (level == 1) selected = null;
        if (!playing) {
            zoom = level;
            panX = x;
            panY = y;
            refresh();
            return;
        }
        float oldZoom = zoom, oldX = panX, oldY = panY;
        transition = ValueAnimator.ofFloat(0, 1);
        transition.setDuration(280);
        transition.setInterpolator(new android.view.animation.DecelerateInterpolator());
        transition.addUpdateListener(animation -> {
            float t = animation.getAnimatedFraction();
            zoom = oldZoom + (level - oldZoom)*t;
            panX = oldX + (x - oldX)*t;
            panY = oldY + (y - oldY)*t;
            refresh();
        });
        transition.start();
    }

    private void focus(float level, float x, float y) {
        float previous = zoom;
        zoom = Math.min(14, Math.max(1, level));
        panX += (x - getWidth()*.5f - panX) * (1 - zoom/previous);
        panY += (y - top - panY) * (1 - zoom/previous);
        if (zoom == 1) selected = null;
        refresh();
    }

    private void refresh() {
        float limit = getWidth() * (zoom-1) * .5f;
        panX = Math.max(-limit, Math.min(limit, panX));
        panY = Math.max((getHeight()-top)*(1-zoom), Math.min(0, panY));
        if (overview != (zoom == 1) || labelled != selected) {
            overview = zoom == 1;
            labelled = selected;
            controls.zoomed(!overview, selected != null);
        }
        invalidate();
        effects.invalidate();
    }

    @Override protected void onSizeChanged(int w, int h, int oldWidth, int oldHeight) {
        stopMotion();
        top = Math.max(0, headerHeight - h * .15f);
        baseScale = (h - top) / 960f;
        focus(1, 0, 0);
    }

    @Override public void onWindowFocusChanged(boolean focused) {
        super.onWindowFocusChanged(focused);
        lastFrame = 0;
        if (focused) effects.invalidate();
    }

    private void transform(Canvas canvas) {
        canvas.translate(getWidth()*.5f + panX, top + panY);
        canvas.scale(baseScale*zoom, baseScale*zoom);
    }

    @Override protected void onDraw(Canvas canvas) {
        if (landscape == null || baseScale <= 0) return;
        float half = getWidth() / (2 * baseScale);
        canvas.save();
        transform(canvas);
        paint.setColor(Color.WHITE);
        if (half <= 432) {
            target.set(-432, 0, 432, 960);
            canvas.drawBitmap(landscape, null, target, paint);
        } else {
            strip(canvas, -432, -240, -half, -240);
            strip(canvas, -240, 240, -240, 240);
            strip(canvas, 240, 432, 240, half);
        }
        float r = slots.radius * 2;
        canvas.getClipBounds(clip);
        for (WinterOrnaments.Ornament item : items) {
            float x = slots.x[item.slot], y = slots.y[item.slot];
            if (x+r < clip.left || x-r > clip.right || y+r < clip.top || y-r > clip.bottom) continue;
            if (selected != null && item.slot == selected.slot) {
                paint.setStyle(Paint.Style.STROKE);
                paint.setStrokeWidth(r*.024f);
                canvas.drawCircle(x, y, r*.69f, paint);
                paint.setStyle(Paint.Style.FILL);
            }
            int left = item.style * 128;
            source.set(left, 0, left+128, 128);
            target.set(x-r, y-r, x+r, y+r);
            canvas.drawBitmap(ornaments, source, target, paint);
        }
        if (pendingSlot >= 0) {
            float x = slots.x[pendingSlot], y = slots.y[pendingSlot];
            paint.setColor(0xffefffff);
            canvas.drawCircle(x,y,r*.7f,paint);
            paint.setColor(Color.WHITE);
            source.set(pendingStyle*128,0,pendingStyle*128+128,128);
            target.set(x-r,y-r,x+r,y+r);
            canvas.drawBitmap(ornaments,source,target,paint);
        }
        canvas.restore();
    }

    // Separate display list: the snow timer never redraws thousands of ornaments.
    private void drawWeather(Canvas canvas) {
        if (landscape == null || baseScale <= 0) return;
        boolean animate = playing && hasWindowFocus();
        if (animate) {
            long now = SystemClock.uptimeMillis();
            if (lastFrame != 0) elapsed += Math.min(now - lastFrame, 100);
            lastFrame = now;
        }
        float seconds = elapsed / 1000f;
        canvas.save();
        transform(canvas);
        shimmer(canvas, seconds);
        canvas.restore();
        float half = getWidth() / (2 * baseScale);
        canvas.save();
        canvas.translate(getWidth()*.5f, top);
        canvas.scale(baseScale, baseScale);
        for (int i = 0; i < flakes.length; i += 3) {
            float depth = flakes[i+2];
            float x = (flakes[i] * 2 - 1) * half + 12 * (float) Math.sin(seconds*.7f + i);
            float y = (flakes[i+1] * 980 + seconds * (16 + 43 * depth)) % 980 - 10;
            paint.setAlpha((int) (65 + 136 * depth));
            canvas.drawCircle(x, y, .7f + depth * depth * 2.2f, paint);
        }
        canvas.restore();
        if (animate) effects.postInvalidateDelayed(32);
    }

    private void strip(Canvas canvas, int from, int to, float left, float right) {
        source.set((432 + from) * 2, 0, (432 + to) * 2, landscape.getHeight());
        target.set(left, 0, right, 960);
        canvas.drawBitmap(landscape, source, target, paint);
    }

    // Positions in the original render, on the star and selected bulbs of each string.
    private static final float[] LIGHTS = {
        0, 189, -24, 257, -8, 275, 24, 269,
        -46, 328, -28, 337, 9, 337, 46, 310,
        -65, 378, -28, 404, 9, 414, 65, 400,
        -90, 476, -36, 492, 18, 487, 90, 446,
        -116, 525, -45, 566, 27, 581, 116, 561,
        -133, 641, -62, 661, 27, 655, 133, 601,
        -159, 676, -71, 726, 35, 748, 159, 724
    };

    private void shimmer(Canvas canvas, float seconds) {
        for (int i = 0; i < LIGHTS.length; i += 2) {
            float pulse = .5f + .5f * (float) Math.sin(seconds * 2.1f + i * 1.7f);
            float radius = (i == 0 ? 51 : 14) * (.75f + pulse * .5f);
            light.setAlpha((int) (175 * pulse * pulse));
            canvas.save();
            canvas.translate(LIGHTS[i], LIGHTS[i+1]);
            canvas.scale(radius, radius);
            canvas.drawCircle(0, 0, 1, light);
            canvas.restore();
        }
    }
}
