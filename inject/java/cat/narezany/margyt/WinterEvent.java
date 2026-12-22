package cat.narezany.margyt;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.Handler;
import android.os.Looper;
import org.json.JSONObject;

/** The authentication and foreground clock shared by the tree and TikTok activities. */
final class WinterEvent {
    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static final String JOINED = "winter_joined_uid";
    private static final String DONE = "winter_done_day";
    private static final java.util.concurrent.ExecutorService CLOCK =
            java.util.concurrent.Executors.newSingleThreadExecutor();
    private static String active;

    interface Reply { void complete(JSONObject result, String error); }

    static JSONObject message(String op) {
        JSONObject body = new JSONObject();
        try { body.put("op", op); } catch (Exception ignored) {}
        return body;
    }

    static void submit(String uid, JSONObject body, Reply reply) {
        Net.away("winter", () -> send(uid, body, reply));
    }

    private static void send(String uid, JSONObject body, Reply reply) {
        JSONObject data = null;
        String error = "offline";
        try {
            if (!uid.equals(Account.id()) || !Proof.proved()) {
                error = "prove";
            } else {
                String op = body.getString("op");
                body.put("uid", uid).put("token", Mine.token());
                if ("hang".equals(op)) {
                    String handle = Account.profileHandle();
                    String avatar = Account.profileAvatar();
                    body.put("nick", handle == null ? "" : handle.replaceFirst("^@", ""));
                    body.put("avatar", thumbnail(avatar));
                }
                if (!uid.equals(Account.id())) {
                    UI.post(() -> reply.complete(null,"changed"));
                    return;
                }
                Net.Said answer = Net.talk(Badges.SERVER + "/winter", body.toString());
                JSONObject json = new JSONObject(answer.body);
                if (answer.ok()) {
                    data = json;
                    error = "";
                } else error = json.optString("error", "offline");
            }
        } catch (Exception ignored) {}
        JSONObject result = data;
        String reason = error;
        UI.post(() -> {
            if (!uid.equals(Account.id())) reply.complete(null, "changed");
            else {
                if ("prove".equals(reason)) Proof.lost();
                reply.complete(result, reason);
            }
        });
    }

    // Keep a small snapshot with the ornament. TikTok's CDN links expire.
    private static String thumbnail(String address) {
        if (address == null || address.isEmpty()) return "";
        byte[] raw = Net.bytes(address);
        if (raw == null) return "";
        android.graphics.BitmapFactory.Options opts = new android.graphics.BitmapFactory.Options();
        opts.inJustDecodeBounds = true;
        android.graphics.BitmapFactory.decodeByteArray(raw,0,raw.length,opts);
        opts.inJustDecodeBounds = false;
        opts.inSampleSize = Math.max(1,Math.max(opts.outWidth,opts.outHeight)/128);
        android.graphics.Bitmap image = android.graphics.BitmapFactory.decodeByteArray(raw,0,raw.length,opts);
        if (image == null) return "";
        android.graphics.Bitmap small = android.graphics.Bitmap.createScaledBitmap(image,80,80,true);
        java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream();
        small.compress(android.graphics.Bitmap.CompressFormat.JPEG,78,out);
        if (out.size() > 5100) {
            out.reset();
            small.compress(android.graphics.Bitmap.CompressFormat.JPEG,50,out);
        }
        return out.size() > 5100 ? "" : android.util.Base64.encodeToString(out.toByteArray(),android.util.Base64.NO_WRAP);
    }

    static void join(String uid) {
        SharedPreferences p = prefs();
        if (!uid.equals(p.getString(JOINED, ""))) p.edit().putString(JOINED, uid).remove(DONE).apply();
    }

    private static SharedPreferences prefs() {
        return Margy.context().getSharedPreferences(Margy.PREFS, Context.MODE_PRIVATE);
    }

    // Only accounts that entered the event participate. No screen names, video IDs or durations.
    static void resume(android.app.Activity activity) {
        if (activity instanceof SettingsActivity) return;
        if (Margy.context() == null) return;
        String uid = prefs().getString(JOINED, "");
        if (uid.isEmpty() || !uid.equals(Account.id()) || !Proof.proved()) return;
        active = uid;
        pulse("start");
    }

    static void pause() {
        UI.removeCallbacks(TICK);
        if (active != null) pulse("stop");
        active = null;
    }

    private static final Runnable TICK = () -> pulse("beat");

    private static void pulse(String op) {
        String uid = active;
        if (uid == null) return;
        UI.removeCallbacks(TICK);
        long day = (System.currentTimeMillis()/1000 + 10800)/86400;
        if (!"stop".equals(op)) UI.postDelayed(TICK, 25000);
        if (day == prefs().getLong(DONE, -1)) return;
        CLOCK.execute(() -> send(uid, message(op), (result, error) -> {
            if (!uid.equals(prefs().getString(JOINED, ""))) return;
            if (result != null && result.optBoolean("done")) {
                prefs().edit().putLong(DONE, result.optLong("day")).apply();
            }
            if ("closed".equals(error) || "prove".equals(error) || "join".equals(error)) {
                prefs().edit().remove(JOINED).apply();
                if (uid.equals(active)) {
                    active = null;
                    UI.removeCallbacks(TICK);
                }
            }
        }));
    }

    static String explain(String error) {
        switch (error) {
            case "prove": return "Подтвердите аккаунт для участия в ивенте";
            case "changed": return "Аккаунт изменился. Откройте ёлку заново";
            case "closed": return "Ивент завершён";
            case "balance": return "Нет игрушек. Выполните задание";
            case "profile": return "Откройте свой профиль TikTok, чтобы загрузить ник и аватар";
            case "taken": return "Эту ветку уже заняли. Выберите другую";
            default: return "Не удалось обновить ёлку. Проверьте соединение";
        }
    }
}
