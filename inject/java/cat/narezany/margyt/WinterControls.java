package cat.narezany.margyt;

import android.app.Activity;
import android.app.Dialog;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.View;
import android.view.ViewOutlineProvider;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

/** Event overlay. Every change to inventory, badges and the public tree comes from the server. */
final class WinterControls extends FrameLayout {
    private static final int INK = 0xff162344, ICE = 0xfff4f7ff, MUTED = 0xff526283;
    private static final int GREEN = 0xff08755c, GOLD = 0xffffdf9b, WHITE = Color.WHITE;
    final LinearLayout header;
    private final Meter overall;
    private String progressText;
    private final TextView games, awards, count, placedAt;
    private final LinearLayout action;
    private final ImageView actionIcon;
    private final Bitmap[] art = new Bitmap[6];
    private final Activity activity;
    private final String uid;
    private final WinterTree tree;
    private final Dialog dialog;
    private final TextView goal, tasks, hang, nick;
    private final ImageView avatar;
    private final LinearLayout ownerCard;
    private final FrameLayout sheet;
    private final float density;
    private JSONObject state;
    private int style = -1, slot = -1, ownerSlot = -1;
    private boolean busy, zoom;
    private String request;
    private int revision;
    private final Runnable poll = new Runnable() {
        @Override public void run() {
            if (!isAttachedToWindow()) return;
            if (!uid.equals(Account.id()) || !Proof.proved()) { dialog.dismiss(); return; }
            if (getWindowVisibility() == VISIBLE && !busy && !placing()) sync();
            postDelayed(this, 15000);
        }
    };

    WinterControls(Activity context, Dialog dialog, WinterTree scene, String uid, JSONObject initial) {
        super(context);
        activity = context;
        this.dialog = dialog;
        this.uid = uid;
        tree = scene;
        density = getResources().getDisplayMetrics().density;
        header = column();
        header.setGravity(Gravity.CENTER);
        TextView title = text(Local.of("Новогодняя ёлка"), 19, WHITE);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        title.setGravity(Gravity.CENTER);
        title.setSingleLine(true);
        title.setEllipsize(android.text.TextUtils.TruncateAt.END);
        header.addView(title);
        LinearLayout score = row();
        goal = text("", 13, GOLD);
        goal.setPadding(dp(9),0,0,0);
        overall = new Meter(GOLD, 0x42ffffff);
        score.addView(overall,new LinearLayout.LayoutParams(dp(90),dp(5)));
        score.addView(goal);
        header.addView(score);
        header.setOnClickListener(v -> { if (!placing()) showAwards(); });

        View shade = new View(context);
        shade.setBackground(new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                new int[] {0x00101c45,0x77101c45,0xff0a1438}));
        addView(shade, new LayoutParams(-1, dp(122), Gravity.BOTTOM));
        LinearLayout footer = row();
        tasks = shortcut("Задания","article");
        tasks.setOnClickListener(v -> {
            if (placing()) cancelPlacement();
            else if (zoom) tree.overview();
            else showTasks();
        });
        awards = shortcut("Награды","workspace_premium");
        awards.setOnClickListener(v -> showAwards());
        action = row();
        GradientDrawable amber = new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                new int[] {0xffffefba,0xffffca68});
        amber.setCornerRadius(dp(19));
        amber.setStroke(dp(1),0xffffedbb);
        action.setBackground(amber);
        action.setElevation(dp(5));
        action.setPadding(dp(7),dp(4),dp(10),dp(4));
        actionIcon = new ImageView(activity);
        action.addView(actionIcon,new LinearLayout.LayoutParams(dp(44),dp(44)));
        hang = text("",16,0xff332011);
        hang.setTypeface(Typeface.DEFAULT_BOLD);
        hang.setGravity(Gravity.CENTER);
        hang.setSingleLine();
        hang.setEllipsize(android.text.TextUtils.TruncateAt.END);
        action.addView(hang);
        count = text("",14,0xff482807);
        count.setGravity(Gravity.CENTER);
        count.setBackground(round(0x1d803700,10));
        count.setPadding(dp(7),0,dp(7),0);
        LinearLayout.LayoutParams counter = new LinearLayout.LayoutParams(-2,dp(26));
        counter.leftMargin = dp(7);
        action.addView(count,counter);
        action.setOnClickListener(v -> {
            if (busy) return;
            if (slot >= 0) submit();
            else if (placing()) Screen.say("Нажмите на свободную ветку");
            else chooseStyle();
        });
        Motion.press(action);
        footer.addView(tasks,new LinearLayout.LayoutParams(dp(74),dp(60)));
        footer.addView(action,new LinearLayout.LayoutParams(0,dp(55),1));
        footer.addView(awards,new LinearLayout.LayoutParams(dp(74),dp(60)));
        LayoutParams below = new LayoutParams(-1,-2,Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL);
        below.setMargins(dp(7),0,dp(7),dp(13));
        addView(footer,below);

        games = text("Игры",14,WHITE);
        games.setGravity(Gravity.CENTER);
        games.setPadding(dp(13),0,dp(14),0);
        games.setBackground(round(0xcc172952,22));
        android.graphics.drawable.Drawable pad = SettingsGlyph.make("gamepad",GOLD);
        pad.setBounds(0,0,dp(23),dp(23));
        games.setCompoundDrawables(pad,null,null,null);
        games.setCompoundDrawablePadding(dp(6));
        games.setOnClickListener(v -> gamesMenu());
        Motion.press(games);
        LayoutParams gameAt = new LayoutParams(-2,dp(44),Gravity.TOP | Gravity.END);
        gameAt.topMargin=dp(74);
        gameAt.rightMargin=dp(14);
        addView(games,gameAt);

        ownerCard = row();
        ownerCard.setBackground(round(ICE,22));
        ownerCard.setElevation(dp(6));
        ownerCard.setPadding(dp(10),dp(9),dp(14),dp(9));
        avatar = new ImageView(context);
        avatar.setBackground(round(0xffdbe3fa,24));
        avatar.setClipToOutline(true);
        avatar.setOutlineProvider(ViewOutlineProvider.BACKGROUND);
        avatar.setScaleType(ImageView.ScaleType.CENTER_CROP);
        ownerCard.addView(avatar,new LinearLayout.LayoutParams(dp(44),dp(44)));
        LinearLayout identity = column();
        identity.setPadding(dp(12),0,dp(18),0);
        nick = text("",16,INK);
        nick.setTypeface(Typeface.DEFAULT_BOLD);
        nick.setMaxWidth(dp(195));
        nick.setSingleLine(true);
        nick.setEllipsize(android.text.TextUtils.TruncateAt.END);
        identity.addView(nick, new LinearLayout.LayoutParams(-2,-2));
        placedAt = text("",12,MUTED);
        identity.addView(placedAt);
        ownerCard.addView(identity);
        ownerCard.addView(glyph("winter_close",MUTED,20));
        ownerCard.setOnClickListener(v -> hideOwner());
        LayoutParams card = new LayoutParams(-2,-2,Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL);
        card.bottomMargin = dp(85);
        addView(ownerCard,card);
        hideOwner();

        sheet = new FrameLayout(context);
        sheet.setBackgroundColor(0x82071029);
        sheet.setOnClickListener(v -> closeSheet());
        sheet.setVisibility(GONE);
        addView(sheet);
        dialog.setOnKeyListener((d,key,event) -> {
            if (key != android.view.KeyEvent.KEYCODE_BACK) return false;
            if (event.getAction() == android.view.KeyEvent.ACTION_UP) {
                if (sheet.getVisibility() == VISIBLE) closeSheet();
                else if (placing()) cancelPlacement();
                else if (zoom) tree.overview();
                else dialog.dismiss();
            }
            return true;
        });
        apply(initial);
    }

    @Override protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        postDelayed(poll, 15000);
    }

    @Override protected void onDetachedFromWindow() {
        removeCallbacks(poll);
        super.onDetachedFromWindow();
    }

    private int dp(float value) { return Math.round(value * density); }

    private GradientDrawable round(int color, int radius) {
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(color);
        bg.setCornerRadius(dp(radius));
        return bg;
    }

    private LinearLayout row() {
        LinearLayout box = new LinearLayout(activity);
        box.setGravity(Gravity.CENTER);
        return box;
    }

    private TextView text(String value, int size, int color) {
        TextView view = new TextView(activity);
        view.setText(value);
        view.setTextColor(color);
        view.setTextSize(size);
        Fonts.apply(view);
        return view;
    }

    private LinearLayout column() {
        LinearLayout box = new LinearLayout(activity);
        box.setOrientation(LinearLayout.VERTICAL);
        return box;
    }

    private ImageView glyph(String name, int color, int size) {
        ImageView icon = new ImageView(activity);
        icon.setImageDrawable(SettingsGlyph.make(name,color));
        icon.setLayoutParams(new LinearLayout.LayoutParams(dp(size),dp(size)));
        return icon;
    }

    private void symbol(TextView button, String name) {
        android.graphics.drawable.Drawable icon = SettingsGlyph.make(name,WHITE);
        icon.setBounds(0,0,dp(24),dp(24));
        button.setCompoundDrawablePadding(dp(4));
        button.setCompoundDrawables(null,icon,null,null);
    }

    private TextView shortcut(String title, String name) {
        TextView label = text(title,12,WHITE);
        label.setGravity(Gravity.CENTER);
        label.setShadowLayer(dp(4),0,dp(1),0x9904122b);
        symbol(label,name);
        return label;
    }

    private final class Meter extends View {
        private final android.graphics.Paint brush = new android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG);
        private final int fill, track;
        private float portion;
        Meter(int fill, int track) {
            super(activity);
            this.fill = fill;
            this.track = track;
        }
        void progress(int value, int target) {
            portion = target == 0 ? 1 : Math.min(1,value/(float)target);
            invalidate();
        }
        @Override protected void onDraw(android.graphics.Canvas c) {
            float h = getHeight();
            brush.setColor(track);
            c.drawRoundRect(0,0,getWidth(),h,h/2,h/2,brush);
            brush.setColor(fill);
            if (portion > 0) c.drawRoundRect(0,0,Math.max(h,getWidth()*portion),h,h/2,h/2,brush);
        }
    }

    void artReady() {
        for (int i=0; i<art.length; i++) art[i] = tree.icon(i);
        buttons();
    }

    private ImageView ornament(int index, int size) {
        ImageView image = new ImageView(activity);
        image.setImageBitmap(art[index]);
        image.setLayoutParams(new LinearLayout.LayoutParams(dp(size),dp(size)));
        return image;
    }

    private void apply(JSONObject data) {
        int before = state == null ? -1 : state.optInt("total");
        state = data;
        if (data.has("tree")) tree.populate(data.optJSONArray("tree"),data.optInt("capacity"));
        int total = data.optInt("total");
        JSONArray goals = data.optJSONArray("goals");
        int target = 0;
        for (int i=0; i<goals.length(); i++) {
            int n = goals.optJSONArray(i).optInt(0);
            if (before >= 0 && before < n && total >= n && data.optInt("mine") > 0) {
                Badges.refresh();
                Mine.ask(null);
                Screen.say("Открыт бейдж «" + goals.optJSONArray(i).optString(1) + "»");
            }
            if (target == 0 && n > total) target = n;
        }
        progressText = total + (target == 0 ? " игрушек" : " / " + target);
        overall.progress(total,target);
        buttons();
    }

    private void buttons() {
        tasks.setText(placing() ? "Отмена" : zoom ? "Вся ёлка" : "Задания");
        symbol(tasks, placing() ? "winter_close" : zoom ? "winter_tree" : "article");
        int stock = state.optInt("balance");
        hang.setText(busy ? "Сохраняем…" : slot >= 0 ? "Повесить" : placing() ?
                "Выберите ветку" : stock == 0 ? "Игрушки" : "Повесить");
        hang.setTextSize(placing() ? 14 : 16);
        actionIcon.setImageBitmap(art[placing() ? style : 0]);
        actionIcon.setVisibility(placing() && slot < 0 ? GONE : VISIBLE);
        count.setText(String.valueOf(stock));
        count.setVisibility(placing() ? GONE : VISIBLE);
        games.setVisibility(placing() || zoom ? GONE : VISIBLE);
        awards.setVisibility(placing() ? GONE : VISIBLE);
        action.setEnabled(!busy);
        action.setAlpha(busy ? .75f : 1f);
        overall.setVisibility(placing() ? GONE : VISIBLE);
        if (placing()) goal.setText(slot < 0 ? "Коснитесь ветки" : "Можно выбрать другое место");
        else goal.setText(progressText);
    }

    void zoomed(boolean zoomed, boolean selected) {
        zoom = zoomed;
        if (!selected) hideOwner();
        buttons();
    }

    private void hideOwner() {
        ownerSlot = -1;
        ownerCard.setVisibility(GONE);
    }

    void owner(int index) {
        if (placing()) return;
        ownerSlot = index;
        nick.setText("Загрузка…");
        placedAt.setText("Автор игрушки");
        avatar.setImageDrawable(SettingsGlyph.make("account_circle",MUTED));
        ownerCard.setVisibility(VISIBLE);
        JSONObject body = WinterEvent.message("owner");
        try { body.put("slot", index); } catch (Exception ignored) {}
        WinterEvent.submit(uid, body, (result, error) -> {
            if (!isAttachedToWindow() || index != ownerSlot) return;
            if (result == null) { hideOwner(); failure(error); return; }
            nick.setText("@" + result.optString("nick"));
            if (result.optLong("placed") > 0) {
                placedAt.setText(new java.text.SimpleDateFormat("d MMMM, HH:mm",new java.util.Locale("ru"))
                        .format(new java.util.Date(result.optLong("placed")*1000L)));
            }
            String encoded = result.optString("avatar");
            if (encoded.isEmpty()) return;
            Net.away("winter-avatar", () -> {
                byte[] raw = android.util.Base64.decode(encoded,android.util.Base64.NO_WRAP);
                BitmapFactory.Options opts = new BitmapFactory.Options();
                opts.inJustDecodeBounds = true;
                BitmapFactory.decodeByteArray(raw,0,raw.length,opts);
                if (opts.outWidth != 80 || opts.outHeight != 80) return;
                opts.inJustDecodeBounds = false;
                Bitmap bitmap = BitmapFactory.decodeByteArray(raw,0,raw.length,opts);
                activity.runOnUiThread(() -> {
                    if (isAttachedToWindow() && index == ownerSlot && bitmap != null) avatar.setImageBitmap(bitmap);
                });
            });
        });
    }

    private void closeSheet() {
        sheet.setVisibility(GONE);
        sheet.removeAllViews();
    }

    private LinearLayout panel(String title) {
        boolean entering = sheet.getVisibility() != VISIBLE;
        closeSheet();
        sheet.setVisibility(VISIBLE);
        ScrollView scroll = new ScrollView(activity);
        scroll.setVerticalScrollBarEnabled(false);
        LinearLayout content = column();
        content.setPadding(dp(21),dp(13),dp(21),dp(24));
        float corner = dp(30);
        GradientDrawable paper = round(ICE,0);
        paper.setCornerRadii(new float[]{corner,corner,corner,corner,0,0,0,0});
        content.setBackground(paper);
        content.setClickable(true);
        scroll.addView(content);
        LayoutParams at = new LayoutParams(-1,-2,Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL);
        at.topMargin = dp(30);
        sheet.addView(scroll,at);
        LinearLayout heading = row();
        TextView name = text(title,24,INK);
        name.setTypeface(Typeface.DEFAULT_BOLD);
        heading.addView(name,new LinearLayout.LayoutParams(0,-2,1));
        ImageView close = glyph("winter_close",INK,44);
        close.setPadding(dp(11),dp(11),dp(11),dp(11));
        close.setBackground(round(0xffe5eaf6,22));
        close.setContentDescription("Закрыть");
        close.setOnClickListener(v -> closeSheet());
        Motion.press(close);
        heading.addView(close);
        content.addView(heading);
        if (entering && Motion.enabled(activity)) {
            scroll.setTranslationY(dp(80));
            scroll.setAlpha(0);
            scroll.animate().alpha(1).translationY(0).setDuration(230)
                    .setInterpolator(new android.view.animation.DecelerateInterpolator()).start();
        }
        return content;
    }

    @Override protected void onMeasure(int widthSpec, int heightSpec) {
        int width = MeasureSpec.getSize(widthSpec);
        int inset = Math.max(0,(width-dp(520))/2);
        sheet.setPadding(inset,0,inset,0);
        LinearLayout footer = (LinearLayout) action.getParent();
        footer.setPadding(inset,0,inset,0);
        super.onMeasure(widthSpec,heightSpec);
    }

    private void note(LinearLayout box, String message) {
        TextView view = text(message,14,MUTED);
        view.setLineSpacing(dp(2),1);
        view.setPadding(0,dp(7),0,dp(12));
        box.addView(view);
    }

    private void divider(LinearLayout box) {
        View rule = new View(activity);
        rule.setBackgroundColor(0x14223355);
        box.addView(rule,-1,Math.max(1,dp(.6f)));
    }

    private void primary(LinearLayout box, String message, Runnable click) {
        TextView button = text(message,16,WHITE);
        button.setTypeface(Typeface.DEFAULT_BOLD);
        button.setGravity(Gravity.CENTER);
        button.setBackground(round(INK,17));
        button.setOnClickListener(v -> click.run());
        Motion.press(button);
        LinearLayout.LayoutParams at = new LinearLayout.LayoutParams(-1,dp(52));
        at.topMargin = dp(6);
        box.addView(button,at);
    }

    private void gamesMenu() {
        if (art[0] == null) return;
        hideOwner();
        LinearLayout box = panel("Мини-игры");
        note(box,"Первая победа в каждой игре приносит одну игрушку в день. Смена дня в 00:00 МСК.");
        gameCard(box,"catch","Лови подарки","Наберите 12 очков. Ловите подарки и пропускайте уголь.",WinterGame.token(false));
        gameCard(box,"pairs","Найди пару","Откройте 6 пар за 14 ходов. Запоминайте, где спрятаны игрушки.",art[1]);
    }

    private void gameCard(LinearLayout box,String game,String title,String help,Bitmap image) {
        JSONObject games = state.optJSONObject("games");
        JSONObject stats = games == null ? null : games.optJSONObject(game);
        boolean paid = stats != null && stats.optBoolean("rewarded");
        int best = stats == null ? 0 : stats.optInt("best");
        LinearLayout card = column();
        card.setPadding(dp(15),dp(12),dp(15),dp(14));
        card.setBackground(round("catch".equals(game) ? 0xffffe8e6 : 0xffe0e9ff,22));
        LinearLayout head = row();
        ImageView icon = new ImageView(activity);
        icon.setImageBitmap(image);
        head.addView(icon,new LinearLayout.LayoutParams(dp(52),dp(52)));
        LinearLayout words = column();
        words.setPadding(dp(10),0,0,0);
        TextView name = text(title,18,INK);
        name.setTypeface(Typeface.DEFAULT_BOLD);
        words.addView(name);
        words.addView(text(paid ? "Награда получена" : "За победу  +1",14,paid ? GREEN : MUTED));
        head.addView(words,new LinearLayout.LayoutParams(0,-2,1));
        card.addView(head);
        note(card,help+(best>0 ? ("pairs".equals(game) ? "\nЛучший результат, ходов: " : "\nРекорд: ")+best : ""));
        primary(card,"Играть",() -> startGame(game));
        LinearLayout.LayoutParams at = new LinearLayout.LayoutParams(-1,-2);
        at.bottomMargin=dp(10);
        box.addView(card,at);
    }

    private void startGame(String game) {
        boolean pairs = "pairs".equals(game);
        LinearLayout box = panel(pairs ? "Найди пару" : "Лови подарки");
        TextView status = text("Готовим игру…",16,INK);
        status.setGravity(Gravity.CENTER);
        status.setPadding(0,dp(14),0,dp(10));
        box.addView(status);
        JSONObject body = WinterEvent.message("game_start");
        try { body.put("game",game); } catch (Exception ignored) { return; }
        WinterEvent.submit(uid,body,(result,error) -> {
            if (!box.isAttachedToWindow()) return;
            if (result == null) {
                failure(error);
                status.setText("Раунд не начался");
                primary(box,"Попробовать ещё раз",() -> startGame(game));
                return;
            }
            WinterGame field = new WinterGame(activity,pairs,result.optJSONArray("board"),art,status,
                    moves -> finishGame(game,result.optString("round"),moves));
            int width = Math.min(getWidth()-dp(42),dp(445));
            int height = Math.min(pairs ? width*4/3 : width,getHeight()-dp(226));
            box.addView(field,-1,Math.max(dp(190),height));
            note(box,pairs ? "Открывайте по две карточки за ход." : "Нажимайте на подарки. Уголь отнимает одно очко.");
        });
    }

    private void finishGame(String game,String round,JSONArray moves) {
        LinearLayout box = panel("Итоги раунда");
        TextView status = text("Проверяем результат…",16,INK);
        status.setGravity(Gravity.CENTER);
        status.setPadding(0,dp(18),0,dp(16));
        box.addView(status);
        JSONObject body = WinterEvent.message("game_finish");
        try { body.put("game",game).put("round",round).put("moves",moves).put("known",state.optInt("total")); }
        catch (Exception ignored) { return; }
        int ticket = ++revision;
        WinterEvent.submit(uid,body,(data,error) -> {
            if (!isAttachedToWindow()) return;
            if (data != null && ticket == revision) apply(data);
            if (!box.isAttachedToWindow()) return;
            if (data == null) {
                failure(error);
                status.setText("offline".equals(error) ? "Нет ответа от сервера" : "Раунд недоступен");
                if ("offline".equals(error)) primary(box,"Повторить отправку",() -> finishGame(game,round,moves));
                primary(box,"К играм",this::gamesMenu);
                return;
            }
            JSONObject score = data.optJSONObject("gameResult");
            boolean won = score.optBoolean("won");
            boolean prize = score.optInt("prize")>0;
            String caption = ("pairs".equals(game) ? "Ходов: " : "Очков: ") + score.optInt("score");
            status.setText((won ? "Победа!" : "Почти получилось!") + "   ·   " + caption);
            status.setTypeface(Typeface.DEFAULT_BOLD);
            if (won) {
                ImageView trophy = ornament(prize ? 0 : 1,100);
                ((LinearLayout.LayoutParams)trophy.getLayoutParams()).gravity=Gravity.CENTER_HORIZONTAL;
                box.addView(trophy,1);
                note(box,prize ? "+1 игрушка уже в запасе" : "Сегодня вы уже получили игрушку за эту игру.");
            } else note(box,"Можно попробовать снова. Попытки бесплатные.");
            primary(box,"Ещё раз",() -> startGame(game));
            primary(box,prize ? "Выбрать игрушку" : "К играм",prize ? this::chooseStyle : this::gamesMenu);
        });
    }


    private void showTasks() {
        LinearLayout box = panel("Задания на сегодня");
        int balance = state.optInt("balance");
        note(box,"В запасе: " + balance + "   ·   Вы повесили: " + state.optInt("mine"));
        JSONArray quests = state.optJSONArray("tasks");
        for (int i=0; i<quests.length(); i++) {
            JSONArray q = quests.optJSONArray(i);
            int done = q.optInt(1), target = q.optInt(2);
            boolean complete = done >= target;
            boolean timed = "time".equals(q.optString(0));
            String name = timed ? target/60 + " мин в TikTok" :
                    "visit".equals(q.optString(0)) ? "Зайти на ёлку" : "Повесить игрушку";
            LinearLayout item = row();
            item.setPadding(0,dp(13),0,dp(13));
            ImageView symbol = glyph(complete ? "check" : timed ? "schedule" : "winter_tree",
                    complete ? GREEN : 0xff4760a6,40);
            symbol.setPadding(dp(9),dp(9),dp(9),dp(9));
            symbol.setBackground(round(complete ? 0xffd4f3e9 : 0xffdfe7fc,20));
            item.addView(symbol);
            LinearLayout info = column();
            info.setPadding(dp(12),0,dp(8),0);
            TextView task = text(name,16,INK);
            task.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
            info.addView(task);
            if (timed && !complete) {
                LinearLayout timer = row();
                Meter bar = new Meter(0xff506fcd,0xffd9e0f0);
                bar.progress(done,target);
                timer.addView(bar,new LinearLayout.LayoutParams(0,dp(5),1));
                timer.addView(text(String.format(java.util.Locale.ROOT,
                        "   %d:%02d",done/60,done%60),12,MUTED));
                info.addView(timer);
            } else info.addView(text(complete ? "Получено" : "Выберите место на ветке",13,
                    complete ? GREEN : MUTED));
            item.addView(info,new LinearLayout.LayoutParams(0,-2,1));
            item.addView(text("+" + q.optInt(3),16,INK));
            item.addView(ornament(0,34));
            divider(box);
            box.addView(item);
        }
        note(box,"Игрушки начисляются автоматически. Время в настройках мода не учитывается. Обновление в 00:00 МСК.");
        primary(box,balance > 0 ? "Выбрать игрушку" : "Вернуться к ёлке",() -> {
            if (state.optInt("balance") > 0) chooseStyle();
            else closeSheet();
        });
    }

    private void showAwards() {
        LinearLayout box = panel("Награды");
        JSONArray goals = state.optJSONArray("goals");
        int total = state.optInt("total");
        boolean joined = state.optInt("mine") > 0;
        note(box,joined ? "Всего игрушек: " + total + "   ·   Вы повесили: " + state.optInt("mine") :
                "Повесьте одну игрушку, чтобы получать общие бейджи.");
        int[] badges = {4,3,1};
        for (int i=0; i<goals.length(); i++) {
            JSONArray goal = goals.optJSONArray(i);
            int n = goal.optInt(0);
            boolean unlocked = total >= n;
            LinearLayout item = row();
            item.addView(ornament(badges[Math.min(i,2)],66));
            LinearLayout detail = column();
            detail.setPadding(dp(6),dp(10),dp(12),dp(10));
            TextView name = text(goal.optString(1),16,INK);
            name.setTypeface(Typeface.DEFAULT_BOLD);
            detail.addView(name);
            TextView status = text(unlocked ? (joined ? "Бейдж получен" : "Цель достигнута") :
                    total + " / " + n + " игрушек",13,unlocked ? GREEN : MUTED);
            status.setPadding(0,dp(3),0,dp(6));
            detail.addView(status);
            Meter progress = new Meter(unlocked ? GREEN : 0xff536ec5,0xffdce3f2);
            progress.progress(total,n);
            detail.addView(progress,-1,dp(5));
            item.addView(detail,new LinearLayout.LayoutParams(0,-2,1));
            item.addView(glyph(unlocked ? "check" : "lock",unlocked ? GREEN : MUTED,20));
            box.addView(item);
        }
        JSONArray leaders = state.optJSONArray("top");
        if (leaders.length() == 0) return;
        TextView title = text("Лидеры",20,INK);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        title.setPadding(0,dp(20),0,dp(8));
        box.addView(title);
        for (int i=0; i<leaders.length(); i++) {
            JSONArray entry = leaders.optJSONArray(i);
            divider(box);
            LinearLayout line = row();
            TextView rank = text(String.valueOf(i+1),14,MUTED);
            rank.setGravity(Gravity.CENTER);
            line.addView(rank,new LinearLayout.LayoutParams(dp(32),dp(43)));
            TextView handle = text("@"+entry.optString(0),15,INK);
            handle.setSingleLine();
            handle.setEllipsize(android.text.TextUtils.TruncateAt.END);
            line.addView(handle,new LinearLayout.LayoutParams(0,-2,1));
            line.addView(text(String.valueOf(entry.optInt(1)),16,INK));
            line.addView(ornament(0,30));
            box.addView(line);
        }
    }

    private void chooseStyle() {
        if (art[0] == null) return;
        hideOwner();
        boolean available = state.optInt("balance") > 0;
        LinearLayout box = panel(available ? "Выберите игрушку" : "Игрушки");
        note(box,available ? "В запасе " + state.optInt("balance") + ". Коснитесь игрушки, затем выберите ветку." :
                "Запас закончился. Новые игрушки можно получить за задания.");
        String[] names = {"Шар","Звезда","Кристалл","Снежинка","Сердце","Капля"};
        int[] colors = {0xffffe3e5,0xffffedc4,0xffd4efff,0xffd9e5ff,0xffffdfef,0xffe9ddff};
        for (int j=0; j<2; j++) {
            LinearLayout line = row();
            for (int k=0; k<3; k++) {
                final int index = j*3+k;
                LinearLayout cell = column();
                cell.setGravity(Gravity.CENTER_HORIZONTAL);
                cell.setBackground(round(colors[index],18));
                View thread = new View(activity);
                thread.setBackgroundColor(0x77876a47);
                cell.addView(thread,dp(1),dp(18));
                ImageView image = ornament(index,92);
                ((LinearLayout.LayoutParams)image.getLayoutParams()).topMargin = -dp(17);
                cell.addView(image);
                TextView name = text(names[index],14,INK);
                name.setGravity(Gravity.CENTER);
                name.setPadding(0,0,0,dp(12));
                cell.addView(name);
                if (available) {
                    cell.setOnClickListener(v -> {
                        style = index;
                        slot = -1;
                        closeSheet();
                        buttons();
                    });
                    Motion.press(cell);
                }
                LinearLayout.LayoutParams at = new LinearLayout.LayoutParams(0,-2,1);
                at.setMargins(k==0 ? 0 : dp(4),dp(4),k==2 ? 0 : dp(4),dp(4));
                line.addView(cell,at);
            }
            box.addView(line);
        }
        if (available) note(box,"На ёлке участники увидят ваш ник и аватар TikTok.");
        else primary(box,"К заданиям",this::showTasks);
    }

    boolean placing() { return style >= 0; }

    void choose(int index) {
        if (busy) return;
        slot = index;
        request = java.util.UUID.randomUUID().toString();
        tree.previewSlot(slot, style);
        tree.showSlot(slot);
        buttons();
    }

    private void cancelPlacement() {
        if (busy) return;
        slot = style = -1;
        tree.previewSlot(-1,0);
        tree.overview();
        buttons();
    }

    private void failure(String error) {
        if ("prove".equals(error) || "closed".equals(error) || "changed".equals(error)) dialog.dismiss();
        Screen.say(WinterEvent.explain(error));
    }

    private void submit() {
        JSONObject body = WinterEvent.message("hang");
        try { body.put("style",style).put("slot",slot).put("request",request); }
        catch (Exception ignored) { return; }
        busy = true;
        buttons();
        revision++;
        WinterEvent.submit(uid,body,(result,error) -> {
            if (!isAttachedToWindow()) return;
            busy = false;
            if (result == null) {
                if (!"offline".equals(error)) { cancelPlacement(); sync(); }
                buttons();
                failure(error);
                return;
            }
            int placed = slot;
            boolean first = state.optInt("mine") == 0;
            slot = style = -1;
            tree.previewSlot(-1,0);
            apply(result);
            if (first && state.optInt("total") >= 100) {
                Mine.ask(null);
                Badges.refresh();
            }
            owner(placed);
            Screen.say("Игрушка на ёлке!");
        });
    }

    private void sync() {
        JSONObject body = WinterEvent.message("state");
        try { body.put("known",state.optInt("total")); } catch (Exception ignored) {}
        int ticket = ++revision;
        WinterEvent.submit(uid,body,(result,error) -> {
            if (!isAttachedToWindow() || ticket != revision || placing()) return;
            if (result == null) {
                if (!"offline".equals(error)) failure(error);
                return;
            }
            apply(result);

        });
    }
}
