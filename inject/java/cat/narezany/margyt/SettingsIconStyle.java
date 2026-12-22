package cat.narezany.margyt;

import android.content.Context;
import android.content.SharedPreferences;

/** Colorful circular badges for the LotusTok mod settings only. */
public final class SettingsIconStyle {
    private SettingsIconStyle() {}

    private static final String KEY = "md3_colorful_icons";
    private static final int[][] PAIRS = {
        {0xFFB8DCFF, 0xFF003258}, {0xFFF6DCA8, 0xFF452B00},
        {0xFFFFD8B8, 0xFF4F2500}, {0xFFB6F0C0, 0xFF003919},
        {0xFFFFC2D4, 0xFF5C112B}, {0xFFC5D0FF, 0xFF13266B},
        {0xFFB4ECFA, 0xFF003642}, {0xFFE4C4FF, 0xFF3E1263}
    };

    private static SharedPreferences prefs() {
        Context c = Margy.context();
        return c == null ? null : c.getSharedPreferences(Margy.PREFS, Context.MODE_PRIVATE);
    }

    static boolean enabled() {
        SharedPreferences p = prefs();
        return p == null || p.getBoolean(KEY, true);
    }

    static void setEnabled(boolean enabled) {
        SharedPreferences p = prefs();
        if (p != null) p.edit().putBoolean(KEY, enabled).apply();
    }

    static int[] colors(Object key) {
        int hash = key == null ? 0 : key.toString().hashCode();
        return PAIRS[(int)(Math.abs((long)hash) % PAIRS.length)];
    }
}
