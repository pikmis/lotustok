package cat.narezany.margyt;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.drawable.GradientDrawable;
import android.text.TextUtils;
import android.util.Base64;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

final class SettingsAnnouncement {
    private SettingsAnnouncement() {}

    static void load(FrameLayout host, int background, int ink) {
        new Thread(() -> {
            HttpURLConnection connection = null;
            try {
                connection = (HttpURLConnection) new URL(Badges.SERVER + "/announcement").openConnection();
                connection.setConnectTimeout(5000);
                connection.setReadTimeout(5000);
                connection.setInstanceFollowRedirects(false);
                if (connection.getResponseCode() != 200) return;
                JSONObject data;
                try (InputStream input = connection.getInputStream();
                     ByteArrayOutputStream output = new ByteArrayOutputStream()) {
                    byte[] buffer = new byte[8192];
                    int count;
                    while ((count = input.read(buffer)) != -1) {
                        if (output.size() + count > 720 * 1024) return;
                        output.write(buffer, 0, count);
                    }
                    data = new JSONObject(new String(output.toByteArray(), StandardCharsets.UTF_8));
                }
                if (!data.optBoolean("enabled") || data.optString("title").isEmpty()) return;
                String picture = data.optString("image");
                Bitmap image = null;
                if (!picture.isEmpty()) {
                    byte[] bytes = Base64.decode(picture, Base64.DEFAULT);
                    BitmapFactory.Options options = new BitmapFactory.Options();
                    options.inJustDecodeBounds = true;
                    BitmapFactory.decodeByteArray(bytes, 0, bytes.length, options);
                    if (options.outWidth > 0 && options.outHeight > 0
                            && options.outWidth <= 1600 && options.outHeight <= 1600) {
                        options.inJustDecodeBounds = false;
                        image = BitmapFactory.decodeByteArray(bytes, 0, bytes.length, options);
                    }
                }
                Bitmap cover = image;
                host.post(() -> {
                    if (!host.isAttachedToWindow()) return;
                    LinearLayout announcement = render(host.getContext(), data, cover, background, ink);
                    host.removeAllViews();
                    host.getLayoutParams().height = -2;
                    host.addView(announcement, new FrameLayout.LayoutParams(-1, -2));
                });
            } catch (Exception ignored) {
                // Offline or an older server: keep the normal settings card.
            } finally {
                if (connection != null) connection.disconnect();
            }
        }, "LotusTok announcement").start();
    }

    private static LinearLayout render(Context context, JSONObject data, Bitmap image, int background, int ink) {
        LinearLayout card = new LinearLayout(context);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setBackground(shape(context, background, 40));
        card.setClipToOutline(true);
        if (image != null) {
            ImageView cover = new ImageView(context);
            cover.setScaleType(ImageView.ScaleType.CENTER_CROP);
            cover.setImageBitmap(image);
            card.addView(cover, new LinearLayout.LayoutParams(-1, dp(context, 130)));
        }
        LinearLayout content = new LinearLayout(context);
        content.setOrientation(LinearLayout.VERTICAL);
        int padding = dp(context, 20);
        content.setPadding(padding, padding, padding, padding);
        card.addView(content, new LinearLayout.LayoutParams(-1, -2));
        TextView title = label(context, data.optString("title"), ink, 26);
        title.setTypeface(title.getTypeface(), android.graphics.Typeface.BOLD);
        content.addView(title);
        String body = data.optString("body");
        if (!body.isEmpty()) {
            TextView copy = label(context, body, ink, 16);
            copy.setPadding(0, dp(context, 8), 0, 0);
            content.addView(copy);
        }
        JSONArray tags = data.optJSONArray("tags");
        if (tags != null && tags.length() > 0) {
            LinearLayout row = new LinearLayout(context);
            row.setPadding(0, dp(context, 8), 0, 0);
            for (int i = 0; i < Math.min(tags.length(), 3); i++) {
                TextView chip = label(context, tags.optString(i), ink, 13);
                chip.setSingleLine();
                chip.setEllipsize(TextUtils.TruncateAt.END);
                chip.setPadding(dp(context, 12), dp(context, 3), dp(context, 12), dp(context, 3));
                chip.setBackground(shape(context, (ink & 0xFFFFFF) | 0x33000000, 13));
                LinearLayout.LayoutParams at = new LinearLayout.LayoutParams(-2, -2, 1);
                at.setMarginEnd(dp(context, 6));
                row.addView(chip, at);
            }
            content.addView(row);
        }
        return card;
    }

    private static TextView label(Context context, String text, int color, int size) {
        TextView label = new TextView(context);
        label.setText(text);
        label.setTextColor(color);
        label.setTextSize(size);
        label.setIncludeFontPadding(false);
        Fonts.apply(label);
        return label;
    }

    private static GradientDrawable shape(Context context, int color, int radius) {
        GradientDrawable shape = new GradientDrawable();
        shape.setColor(color);
        shape.setCornerRadius(dp(context, radius));
        return shape;
    }

    private static int dp(Context context, int value) {
        return Math.round(value * context.getResources().getDisplayMetrics().density);
    }
}
