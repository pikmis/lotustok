package cat.narezany.margyt;

import android.view.ViewOutlineProvider;
import android.content.Context;
import android.graphics.Canvas;
import android.graphics.ColorFilter;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.PixelFormat;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.text.TextUtils;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.util.List;

/** The settings home in Material 3 Expressive. */
final class SettingsHome {

    private SettingsHome() {}

    // ------------------------------------------------------------------ the bar

    /** Two round buttons: back on the left and a shortcut on the right. */
    static View bar(Context context, ProfileM3.Roles r, Runnable back, Drawable glyph, String description, Runnable right) {
        float unit = context.getResources().getDisplayMetrics().density;
        LinearLayout bar = new LinearLayout(context);
        bar.setOrientation(LinearLayout.HORIZONTAL);
        bar.setGravity(Gravity.CENTER_VERTICAL);
        bar.setPadding(Math.round(16f * unit), Math.round(12f * unit), Math.round(16f * unit), 0);
        View left = Expressive.roundButton(context, SettingsGlyph.make("arrow_forward", r.ink),
                r.container, (r.primary & 0xFFFFFF) | 0x33000000, r.ink, 48);
        ((ViewGroup) left).getChildAt(0).setScaleX(-1f);
        left.setContentDescription(Local.of("Назад"));
        left.setOnClickListener(v -> back.run());
        bar.addView(left);
        View gap = new View(context);
        bar.addView(gap, new LinearLayout.LayoutParams(0, 1, 1f));
        View end = Expressive.roundButton(context, glyph, r.container,
                (r.primary & 0xFFFFFF) | 0x33000000, r.ink, 48);
        end.setContentDescription(description);
        end.setOnClickListener(v -> right.run());
        bar.addView(end);
        return bar;
    }

    /** The arrow in a disc: 36dp, on the page's colour. */
    static View disc(Context context, ProfileM3.Roles r, boolean open) {
        float unit = context.getResources().getDisplayMetrics().density;
        FrameLayout disc = new FrameLayout(context);
        GradientDrawable shape = new GradientDrawable();
        shape.setShape(GradientDrawable.OVAL);
        shape.setColor(r.ground);
        disc.setBackground(shape);
        ImageView arrow = new ImageView(context);
        Drawable more = SettingsGlyph.make("chevron_right", r.variant);
        if (more != null) arrow.setImageDrawable(more);
        disc.addView(arrow, new FrameLayout.LayoutParams(Math.round(24f * unit), Math.round(24f * unit), Gravity.CENTER));
        return disc;
    }

    // ------------------------------------------------------------------ the sections

    /** A section of the settings: what is on the row and what touching it does. */
    static final class Section {
        final String icon, title, note;
        final Runnable open;
        Section(String icon, String title, String note, Runnable open) {
            this.icon = icon; this.title = title; this.note = note; this.open = open;
        }
    }

    /** n waves, how deep, how turned: cookie, clover, sunny, gem, pentagon, burst. */
    private static final double[][] SHAPES = {
            {9, 0.07, 0}, {4, 0.13, Math.PI / 4}, {8, 0.045, 0}, {6, 0.05, 0}, {5, 0.06, -Math.PI / 2}, {12, 0.06, 0}};

    /** The label of the list and the list itself, as one block. */
    static View sections(Context context, ProfileM3.Roles r, List<Section> list, boolean compact) {
        float unit = context.getResources().getDisplayMetrics().density;
        LinearLayout block = new LinearLayout(context);
        block.setOrientation(LinearLayout.VERTICAL);

        TextView label = new TextView(context);
        label.setText(Local.of("РАЗДЕЛЫ"));
        label.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14f);
        label.setLetterSpacing(0.02f);
        label.setTextColor(NavBar.readable(r.primary, r.ground, r.ink, 3f));
        Fonts.apply(label);
        label.setTypeface(Typeface.create(label.getTypeface(), 700, false));
        label.setPadding(Math.round(28f * unit), Math.round(22f * unit), Math.round(28f * unit), Math.round(8f * unit));
        block.addView(label);

        int height = Math.round((compact ? 56f : 80f) * unit);
        int vertical = Math.round((compact ? 8f : 12f) * unit);
        int iconSize = Math.round((compact ? 40f : 56f) * unit);
        int glyphSize = Math.round((compact ? 22f : 26f) * unit);
        boolean circles = SettingsIconStyle.enabled();
        int[][] pairs = {{containerOf(r, 0), onOf(r, 0)}, {containerOf(r, 1), onOf(r, 1)}, {containerOf(r, 2), onOf(r, 2)}};
        LinearLayout group = new LinearLayout(context);
        group.setOrientation(LinearLayout.VERTICAL);
        group.setPadding(Math.round(12f * unit), 0, Math.round(12f * unit), 0);
        for (int i = 0; i < list.size(); i++) {
            final Section section = list.get(i);
            LinearLayout row = new LinearLayout(context);
            row.setOrientation(LinearLayout.HORIZONTAL);
            row.setGravity(Gravity.CENTER_VERTICAL);
            row.setMinimumHeight(height);
            row.setPadding(Math.round(12f * unit), vertical, Math.round(16f * unit), vertical);
            GradientDrawable back = new GradientDrawable();
            back.setColor(r.container);
            float big = 28f * unit, small = 8f * unit;
            boolean first = i == 0, last = i == list.size() - 1;
            float top = first ? big : small, bottom = last ? big : small;
            back.setCornerRadii(new float[] {top, top, top, top, bottom, bottom, bottom, bottom});
            row.setBackground(back);
            row.setClickable(true);
            row.setContentDescription(section.title + ". " + section.note);

            int[] pair = circles ? SettingsIconStyle.colors(section.icon) : pairs[i % 3];
            FrameLayout box = new FrameLayout(context);
            if (circles) {
                GradientDrawable background = new GradientDrawable();
                background.setShape(GradientDrawable.OVAL);
                background.setColor(pair[0]);
                box.setBackground(background);
            } else {
                box.setBackground(new Blob(SHAPES[i % SHAPES.length], pair[0]));
            }
            ImageView glyph = new ImageView(context);
            Drawable drawing = SettingsGlyph.make(section.icon, pair[1]);
            if (drawing != null) glyph.setImageDrawable(drawing);
            box.addView(glyph, new FrameLayout.LayoutParams(glyphSize, glyphSize, Gravity.CENTER));
            row.addView(box, new LinearLayout.LayoutParams(iconSize, iconSize));

            LinearLayout words = new LinearLayout(context);
            words.setOrientation(LinearLayout.VERTICAL);
            TextView title = new TextView(context);
            title.setText(section.title);
            title.setTextColor(r.ink);
            title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 18f);
            Fonts.apply(title);
            title.setTypeface(Typeface.create(title.getTypeface(), 700, false));
            words.addView(title);
            if (!compact) {
                TextView note = new TextView(context);
                note.setText(section.note);
                note.setTextColor(r.variant);
                note.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14f);
                note.setSingleLine(true);
                note.setEllipsize(TextUtils.TruncateAt.END);
                Fonts.apply(note);
                LinearLayout.LayoutParams noteAt = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT,
                        ViewGroup.LayoutParams.WRAP_CONTENT);
                noteAt.topMargin = Math.round(2f * unit);
                words.addView(note, noteAt);
            }
            LinearLayout.LayoutParams wordsAt = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            wordsAt.leftMargin = Math.round(16f * unit);
            row.addView(words, wordsAt);

            View chevron = disc(context, r, false);
            LinearLayout.LayoutParams chevronAt = new LinearLayout.LayoutParams(Math.round(36f * unit), Math.round(36f * unit));
            chevronAt.leftMargin = Math.round(16f * unit);
            row.addView(chevron, chevronAt);

            row.setOnClickListener(v -> section.open.run());
            Motion.touch(row);
            LinearLayout.LayoutParams rowAt = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT);
            if (i > 0) rowAt.topMargin = Math.round(3f * unit);
            group.addView(row, rowAt);
        }
        block.addView(group);
        return block;
    }

    /** A shape of the sections: r = R (1 + a cos(n t)), in a square. */
    private static final class Blob extends Drawable {
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Path path = new Path();
        private final double[] shape;
        private int made;

        Blob(double[] shape, int colour) {
            this.shape = shape;
            paint.setColor(colour);
        }

        @Override public void draw(Canvas canvas) {
            int side = Math.min(getBounds().width(), getBounds().height());
            if (side == 0) return;
            if (made != side) {
                made = side;
                path.reset();
                for (int i = 0; i <= 240; i++) {
                    double t = i * 2 * Math.PI / 240;
                    double reach = side * 0.46 * (1 + shape[1] * Math.cos(shape[0] * (t + shape[2])));
                    float x = (float) (side / 2.0 + reach * Math.cos(t)), y = (float) (side / 2.0 + reach * Math.sin(t));
                    if (i == 0) path.moveTo(x, y); else path.lineTo(x, y);
                }
                path.close();
            }
            canvas.save();
            canvas.translate(getBounds().left, getBounds().top);
            canvas.drawPath(path, paint);
            canvas.restore();
        }

        @Override public void setAlpha(int alpha) { paint.setAlpha(alpha); }
        @Override public void setColorFilter(ColorFilter filter) { paint.setColorFilter(filter); }
        @Override public int getOpacity() { return PixelFormat.TRANSLUCENT; }
    }

    private static int containerOf(ProfileM3.Roles r, int which) {
        return which == 0 ? r.primaryContainer : which == 1 ? r.secondary : r.tertiaryContainer;
    }

    private static int onOf(ProfileM3.Roles r, int which) {
        int container = containerOf(r, which);
        int tone = which == 0 ? r.primary : which == 1 ? NavBar.mix(r.ink, r.primary, 0.20f) : r.error;
        return NavBar.readable(which == 2 ? NavBar.mix(r.ink, r.tertiaryContainer, 0.10f) : tone, container, r.ink, 4.5f);
    }

    // ------------------------------------------------------------------ the foot

    /** Two buttons in one group: 56dp, 4dp apart, on the secondary container. */
    static View foot(Context context, ProfileM3.Roles r, Runnable telegram, Runnable about) {
        float unit = context.getResources().getDisplayMetrics().density;
        LinearLayout group = new LinearLayout(context);
        group.setOrientation(LinearLayout.HORIZONTAL);
        group.addView(button(context, r, new Plane(r.onSecondary), Local.of("Telegram"), telegram, true),
                new LinearLayout.LayoutParams(0, Math.round(56f * unit), 1f));
        LinearLayout.LayoutParams second = new LinearLayout.LayoutParams(0, Math.round(56f * unit), 1f);
        second.leftMargin = Math.round(4f * unit);
        group.addView(button(context, r, SettingsGlyph.make("info", r.onSecondary), Local.of("О моде"), about, false), second);
        LinearLayout.LayoutParams size = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT);
        size.setMargins(Math.round(16f * unit), Math.round(12f * unit), Math.round(16f * unit), 0);
        group.setLayoutParams(size);
        return group;
    }

    private static View button(Context context, ProfileM3.Roles r, Drawable glyph, String text, Runnable tap, boolean first) {
        float unit = context.getResources().getDisplayMetrics().density;
        LinearLayout button = new LinearLayout(context);
        button.setOrientation(LinearLayout.HORIZONTAL);
        button.setGravity(Gravity.CENTER);
        GradientDrawable back = new GradientDrawable();
        back.setColor(r.secondary);
        float big = 28f * unit, small = 8f * unit;
        back.setCornerRadii(first ? new float[] {big, big, small, small, small, small, big, big}
                : new float[] {small, small, big, big, big, big, small, small});
        button.setBackground(back);
        button.setClickable(true);
        ImageView icon = new ImageView(context);
        if (glyph != null) icon.setImageDrawable(glyph);
        button.addView(icon, new LinearLayout.LayoutParams(Math.round(20f * unit), Math.round(20f * unit)));
        TextView label = new TextView(context);
        label.setText(text);
        label.setTextColor(r.onSecondary);
        label.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15f);
        Fonts.apply(label);
        label.setTypeface(Typeface.create(label.getTypeface(), 700, false));
        LinearLayout.LayoutParams at = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT,
                ViewGroup.LayoutParams.WRAP_CONTENT);
        at.leftMargin = Math.round(8f * unit);
        button.addView(label, at);
        button.setContentDescription(text);
        button.setOnClickListener(v -> tap.run());
        Motion.touch(button);
        return button;
    }

    /** A paper plane, for the Telegram button. */
    private static final class Plane extends Drawable {
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Path path = new Path();
        Plane(int colour) { paint.setColor(colour); }
        @Override public void draw(Canvas canvas) {
            float w = getBounds().width(), h = getBounds().height();
            path.reset();
            // the outline of the "send" glyph: a triangle with a notch, in a 24 by 24 box
            path.moveTo(2.01f, 21f); path.lineTo(23f, 12f); path.lineTo(2.01f, 3f); path.lineTo(2f, 10f);
            path.lineTo(17f, 12f); path.lineTo(2f, 14f); path.close();
            canvas.save();
            canvas.translate(getBounds().left, getBounds().top);
            canvas.scale(w / 24f, h / 24f);
            canvas.drawPath(path, paint);
            canvas.restore();
        }
        @Override public void setAlpha(int alpha) { paint.setAlpha(alpha); }
        @Override public void setColorFilter(ColorFilter filter) { paint.setColorFilter(filter); }
        @Override public int getOpacity() { return PixelFormat.TRANSLUCENT; }
    }

    // ------------------------------------------------------------------ colours

    /** The accent as a card's colour, darkened only as far as it takes for what is written on it to be read. */
    static int card(int accent) {
        int use = accent | 0xFF000000;
        for (int step = 0; step < 12 && best(use) < 4.5f; step++) use = NavBar.mix(use, 0xFF000000, 0.06f);
        return use;
    }

    private static float best(int on) {
        return Math.max(NavBar.contrast(0xFFFFFFFF, on), NavBar.contrast(0xFF161823, on));
    }

    static int readableOn(int primary) {
        return NavBar.contrast(0xFFFFFFFF, primary) >= NavBar.contrast(0xFF161823, primary) ? 0xFFFFFFFF : 0xFF161823;
    }
}
