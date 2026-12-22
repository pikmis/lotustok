package cat.narezany.margyt;

import android.content.res.Resources;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewParent;
import java.util.ArrayList;

/** Only the stock underlays for the three 47.2 main tabs; retain a separate safe area for feed text. */
final class NavPageSpacer {
    private static final int FEED = 0, FRIENDS = 1, INBOX = 3;
    private final int[] barAt = new int[2], at = new int[2];
    private int page = -1, feedSpacer, feedParent, friendsOverlay, friendsParent, inboxSpacer, inboxParent;
    private long next;
    private final NavFeedTextInset feedText = new NavFeedTextInset();
    private final ArrayList<Change> changed = new ArrayList<>();

    private static final class Change {
        final View view;
        final boolean collapse;
        int visibility;
        float alpha;
        Change(View v, boolean c) { view = v; collapse = c; }
        void apply() {
            if (collapse) {
                if (view.getVisibility() != View.GONE) {
                    visibility = view.getVisibility();
                    view.setVisibility(View.GONE);
                }
            } else if (view.getAlpha() != 0f) {
                alpha = view.getAlpha();
                view.setAlpha(0f);
            }
        }
        void restore() {
            if (collapse && view.getVisibility() == View.GONE) view.setVisibility(visibility);
            if (!collapse && view.getAlpha() == 0f) view.setAlpha(alpha);
        }
    }

    private boolean reserveInboxRow;
    // Transparent glass must not put a second line of inbox text beneath its labels.
    // Keep the host's own empty spacer in layout; hide only its painted background.
    void setReserveInboxRow(boolean reserve) {
        if (reserveInboxRow == reserve) return;
        if (page == INBOX) restore();
        reserveInboxRow = reserve;
    }

    void setVisualInset(int value) { feedText.setVisualInset(value); }
    boolean searchDocked() { return page == FEED && feedText.searchDocked(); }

    void update(ViewGroup bar, int selected, long now) {
        if (page != selected) {
            restore();
            page = selected;
        }
        if (page == FEED) feedText.sync(bar);
        if ((page != FEED && page != FRIENDS && page != INBOX) || now < next) return;
        next = now + 650L;
        for (int i = changed.size()-1; i >= 0; i--) {
            Change c = changed.get(i);
            if (!c.view.isAttachedToWindow()) { c.restore(); changed.remove(i); }
            else c.apply();
        }
        if (feedSpacer == 0 && bar.getId() != View.NO_ID) {
            try {
                Resources r = bar.getResources();
                String pkg = r.getResourcePackageName(bar.getId());
                feedSpacer = r.getIdentifier("cnk", "id", pkg);
                feedParent = r.getIdentifier("viewpager_container", "id", pkg);
                friendsOverlay = r.getIdentifier("wpe", "id", pkg);
                friendsParent = r.getIdentifier("ibg", "id", pkg);
                inboxSpacer = r.getIdentifier("cha", "id", pkg);
                inboxParent = r.getIdentifier("iy4", "id", pkg);
            } catch (Resources.NotFoundException ignored) { return; }
        }
        if (bar.getWidth() == 0 || bar.getHeight() == 0) return;
        ViewParent p = bar.getParent();
        while (p instanceof ViewGroup && ((ViewGroup) p).getHeight() < bar.getHeight() * 3)
            p = p.getParent();
        if (!(p instanceof ViewGroup)) return;
        bar.getLocationInWindow(barAt);
        find((ViewGroup) p, bar, 0);
    }

    private void find(View view, ViewGroup bar, int depth) {
        if (view == bar || view.getVisibility() != View.VISIBLE || depth > 32) return;
        view.getLocationInWindow(at);
        int w = view.getWidth(), h = view.getHeight(), bottom = barAt[1] + bar.getHeight();
        int tolerance = Math.max(3, bar.getHeight() / 12);
        if (at[0] >= barAt[0] + bar.getWidth() || at[0] + w <= barAt[0]
                || at[1] >= bottom || at[1] + h < barAt[1]) return;
        if (Math.abs(at[0] - barAt[0]) <= tolerance && Math.abs(at[1]+h-bottom) <= tolerance
                && w >= bar.getWidth() * .9f && h > tolerance && h <= bar.getHeight() * 1.5f
                && !view.isClickable() && !view.isFocusable() && view.getParent() instanceof View) {
            int id = view.getId(), parent = ((View) view.getParent()).getId();
            boolean filler = id != 0 && id == feedSpacer && parent == feedParent && (page == FEED || page == FRIENDS);
            boolean overlay = id != 0 && id == friendsOverlay && parent == friendsParent && page == FRIENDS;
            boolean inbox = id != 0 && id == inboxSpacer && parent == inboxParent && page == INBOX;
            if (filler || overlay || inbox) {
                // Keep Friends geometry. On Feed expand the video only when its original caption safe area was captured.
                // wpe is painted OVER the Friends page. cha instead reserves an empty row BELOW the inbox list.
                for (Change c : changed) if (c.view == view) return;
                if (filler && page == FEED) feedText.capture(view, bar);
                Change c = new Change(view, inbox && !reserveInboxRow);
                c.visibility = view.getVisibility();
                c.alpha = view.getAlpha();
                changed.add(c);
                c.apply();
                return;
            }
        }
        if (!(view instanceof ViewGroup)) return;
        ViewGroup group = (ViewGroup) view;
        for (int i = 0; i < group.getChildCount(); i++) find(group.getChildAt(i), bar, depth + 1);
    }

    void restore() {
        for (Change c : changed) c.restore();
        changed.clear();
        feedText.restore();
        page = -1;
        next = 0L;
    }
}
