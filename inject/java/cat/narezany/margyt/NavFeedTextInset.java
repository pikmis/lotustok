package cat.narezany.margyt;

import android.content.res.Resources;
import android.view.View;
import android.view.ViewGroup;
import java.util.ArrayList;

/** The video can extend under floating tabs, but the caption stays in its original safe area. */
final class NavFeedTextInset {
    private ViewGroup pager;
    private View filler;
    private int originalMargin, appliedMargin;
    private int captionId, footerId, stockHeight, visualInset;
    private int searchTitleId, searchIconId, searchRowId, liveBlockId, liveNameId, liveTitleId;
    private int railId, railParentId, likeId, commentId, shareId, coverId;
    private boolean searchDocked;
    private static final class Slots {
        View cell, footer;
        Anchor rail, cover;
        void releaseRail() {
            if (rail!=null) rail.restore();
            if (cover!=null) cover.restore();
            rail=cover=null;
        }
        boolean live;
        long checked;
    }
    private final ArrayList<Slots> slots = new ArrayList<>();
    boolean searchDocked() { return searchDocked; }
    void setVisualInset(int value) { visualInset = Math.max(0, value); }
    private final int[] box = new int[2], cellBox = new int[2], tabBox = new int[2];
    private final ArrayList<Anchor> anchors = new ArrayList<>();
    private static final class Anchor {
        View cell, caption;
        int slot;
        int originalBottom;
        float offset, applied;
        void apply(float value) {
            if (Math.abs(value-offset) < .5f && Math.abs(caption.getTranslationY()-applied) < .5f) return;
            float nativeY = caption.getTranslationY();
            if (Math.abs(nativeY-applied) < .5f) nativeY -= offset;
            offset = value;
            applied = nativeY + value;
            caption.setTranslationY(applied);
        }
        void restore() {
            if (offset != 0f && Math.abs(caption.getTranslationY()-applied) < .5f)
                caption.setTranslationY(applied-offset);
        }
    }

    boolean capture(View spacer, ViewGroup bar) {
        if (pager != null && pager.isAttachedToWindow()) return true;
        restore();
        if (!(spacer.getParent() instanceof ViewGroup)) return false;
        ViewGroup parent = (ViewGroup)spacer.getParent();
        Resources r = bar.getResources();
        String pkg = r.getResourcePackageName(bar.getId());
        int wrapId = r.getIdentifier("view_pager_layout_wrapper", "id", pkg);
        int pageId = r.getIdentifier("viewpager", "id", pkg);
        captionId = r.getIdentifier("bqx", "id", pkg);
        footerId = r.getIdentifier("lj3", "id", pkg);
        searchRowId = r.getIdentifier("i_y", "id", pkg);
        searchTitleId = r.getIdentifier("vhx", "id", pkg);
        searchIconId = r.getIdentifier("ew1", "id", pkg);
        liveBlockId = r.getIdentifier("o3b", "id", pkg);
        liveNameId = r.getIdentifier("tv_live_nickname", "id", pkg);
        liveTitleId = r.getIdentifier("tv_live_title", "id", pkg);
        railId = r.getIdentifier("lje", "id", pkg);
        railParentId = r.getIdentifier("zsh", "id", pkg);
        likeId = r.getIdentifier("g7s", "id", pkg);
        commentId = r.getIdentifier("epz", "id", pkg);
        shareId = r.getIdentifier("w9l", "id", pkg);
        coverId = r.getIdentifier("videomusiccoverblock", "id", pkg);
        if (wrapId == 0 || pageId == 0 || captionId == 0) return false;
        View wrapper = parent.findViewById(wrapId);
        if (!(wrapper instanceof ViewGroup) || !(spacer.getLayoutParams() instanceof ViewGroup.MarginLayoutParams))
            return false;
        View found = wrapper.findViewById(pageId);
        if (!(found instanceof ViewGroup) || found.getHeight() == 0) return false;
        pager = (ViewGroup) found;
        filler = spacer;
        ViewGroup.MarginLayoutParams lp = (ViewGroup.MarginLayoutParams) spacer.getLayoutParams();
        originalMargin = appliedMargin = lp.topMargin;
        stockHeight = Math.min(pager.getHeight(), parent.getHeight() - spacer.getHeight());
        if (stockHeight <= 0) { restore(); return false; }
        sync(bar);
        return true;
    }

    void sync(ViewGroup bar) {
        if (pager == null) return;
        if (!pager.isAttachedToWindow()) { restore(); return; }
        bar.getLocationInWindow(tabBox);
        int minGap = Math.max(2, Math.round(4f * bar.getResources().getDisplayMetrics().density));
        for (int i = anchors.size()-1; i >= 0; i--) {
            Anchor a = anchors.get(i);
            if (a.cell.getParent() != pager || !a.caption.isAttachedToWindow()) {
                a.restore();
                anchors.remove(i);
            }
        }
        pager.getLocationInWindow(cellBox);
        final int pagerTop = cellBox[1];
        int safeBottom = tabBox[1] - pagerTop - minGap;
        int searchBottom = tabBox[1] - pagerTop + visualInset
                - Math.max(1, Math.round(2f * bar.getResources().getDisplayMetrics().density));
        searchDocked = false;
        long now = android.os.SystemClock.uptimeMillis();
        for (int i=slots.size()-1; i>=0; i--) if (slots.get(i).cell.getParent()!=pager)
            slots.remove(i).releaseRail();
        boolean expanded = pager.getHeight() > stockHeight+1;
        for (int i = 0; i < pager.getChildCount(); i++) {
            View cell = pager.getChildAt(i);
            // Some posts carry a real extra action row below the caption. Keep both controls intact
            // and together ABOVE the floating tabs, instead of leaving the row behind the buttons.
            Slots cached = slots(cell, now);
            // The outer native footer can be bound before its inner search row. A video surface
            // need not schedule another decor draw after our 250ms structural cache expires.
            // Classify the tiny visible footer on this draw, never cache a negative result.
            if (cached.footer==null || !cached.footer.isAttachedToWindow())
                cached.footer=footerId==0?null:cell.findViewById(footerId);
            boolean dock=visualInset>0 && isVisibleSearch(cached.footer);
            int ceiling = anchor(cell, footerId, dock ? searchBottom : safeBottom, expanded, dock);
            anchor(cell, captionId, Math.min(ceiling, safeBottom), expanded, false);
            pinRail(cached, Math.min(ceiling, safeBottom), expanded && visualInset>0);
            if (dock && expanded) {
                cell.getLocationInWindow(cellBox);
                if (Math.abs(cellBox[1]-pagerTop) < cell.getHeight()/2) searchDocked = true;
            }
            // LIVE previews are not video captions: the host stacks the tag, creator and CTA inside
            // this native block. Move their shared parent so their original sizes and handlers survive.
            if (cached.live) anchor(cell, liveBlockId, safeBottom, true, false);
            else for (int a=anchors.size()-1; a>=0; a--) {
                Anchor old=anchors.get(a);
                if (old.cell==cell && old.slot==liveBlockId) {old.restore();anchors.remove(a);}
            }
        }
        // TikTok continuously writes the stock spacer's visibility AND height. Leave both alone.
        // A weighted first child has its negative margins clamped by LinearLayout.measureVertical.
        // Overlap from the fixed-height second child's TOP margin instead: height + margin == 0.
        // Its visibility, height, all built-in insets, and the pager's own parameters stay native.
        if (filler.getLayoutParams() instanceof ViewGroup.MarginLayoutParams && filler.getHeight() > 0) {
            ViewGroup.MarginLayoutParams lp = (ViewGroup.MarginLayoutParams)filler.getLayoutParams();
            int want = originalMargin - filler.getHeight();
            if (lp.topMargin != want) { lp.topMargin=want; filler.setLayoutParams(lp); }
            appliedMargin=want;
        }
    }

    /** Classification walks the view tree at most four times a second per attached cell, not each frame. */
    private Slots slots(View cell, long now) {
        Slots out = null;
        for (Slots cached : slots) if (cached.cell==cell) {out=cached;break;}
        if (out==null) {out=new Slots();out.cell=cell;slots.add(out);}
        if (out.checked>now && (out.rail==null || out.rail.caption.isAttachedToWindow())) return out;
        out.checked=now+250L;
        out.footer=footerId==0?null:cell.findViewById(footerId);
        View live=liveBlockId==0?null:cell.findViewById(liveBlockId);
        out.live=live!=null && liveNameId!=0 && liveTitleId!=0
                && live.findViewById(liveNameId)!=null && live.findViewById(liveTitleId)!=null;
        View rail=railId==0?null:cell.findViewById(railId);
        if (rail!=null && (!(rail.getParent() instanceof ViewGroup)
                || ((View)rail.getParent()).getId()!=railParentId || likeId==0 || rail.findViewById(likeId)==null
                || ((commentId==0 || rail.findViewById(commentId)==null)
                        && (shareId==0 || rail.findViewById(shareId)==null)))) rail=null;
        View cover=rail==null || coverId==0 ? null : ((View)rail.getParent()).findViewById(coverId);
        // The small native cover placeholder is a sibling, not a child of the clickable stack.
        if (cover!=null && cover.getParent()!=rail.getParent()) cover=null;
        out.rail=bind(out.rail,rail);out.cover=bind(out.cover,cover);
        return out;
    }

    private boolean isVisibleSearch(View footer) {
        if (footer==null || footer.getHeight()<=0 || !footer.isShown()
                || searchRowId==0 || searchTitleId==0 || searchIconId==0) return false;
        View row=footer.findViewById(searchRowId);
        return row!=null && row.isShown() && row.findViewById(searchTitleId)!=null && row.findViewById(searchIconId)!=null;
    }

    private static Anchor bind(Anchor a, View v) {
        if (a!=null && a.caption==v) return a;
        if (a!=null) a.restore();
        if (v==null) return null;
        a=new Anchor();a.caption=v;a.applied=v.getTranslationY();return a;
    }

    /** Keep actual right-hand buttons (and their native hitboxes) together. The root also owns
     * unrelated content, so only move the verified share/like/comment stack and its cover anchor.
     * Compute from unadjusted cell-relative geometry, never from a previous frame's adjustment. */
    private void pinRail(Slots s, int ceiling, boolean expanded) {
        if (s.rail==null) return;
        View v=s.rail.caption;
        float offset=0f;
        if (expanded && v.isShown() && v.getHeight()>0) {
            v.getLocationInWindow(box);s.cell.getLocationInWindow(cellBox);
            float ours=Math.abs(v.getTranslationY()-s.rail.applied)<.5f ? s.rail.offset : 0f;
            float raw=box[1]-cellBox[1]+v.getHeight()-ours;
            int footer=s.footer!=null && s.footer.isShown()?s.footer.getHeight():0;
            offset=Math.min(0f,Math.min(ceiling,stockHeight-footer)-raw);
        }
        s.rail.apply(offset);
        if (s.cover!=null) s.cover.apply(offset);
    }

    /** Returns the top of a visible item, or the unchanged ceiling if this post has no such item. */
    private int anchor(View cell, int slot, int ceiling, boolean expanded, boolean dock) {
        if (slot == 0) return ceiling;
        Anchor a = null;
        for (Anchor item : anchors) if (item.cell == cell && item.slot == slot) {a=item;break;}
        if (a == null) {
            View target = cell.findViewById(slot);
            if (target == null || target.getHeight() <= 0 || target.getVisibility() != View.VISIBLE) return ceiling;
            a = new Anchor(); a.cell=cell; a.caption=target; a.slot=slot;
            cell.getLocationInWindow(cellBox); target.getLocationInWindow(box);
            int raw = box[1]-cellBox[1]+target.getHeight();
            a.originalBottom = !expanded ? raw : stockHeight;
            a.applied = target.getTranslationY();
            anchors.add(a);
        }
        View target = a.caption;
        if (target.getHeight() <= 0 || !target.isShown()) return ceiling;
        cell.getLocationInWindow(cellBox);target.getLocationInWindow(box);
        float own = Math.abs(target.getTranslationY()-a.applied)<.5f ? a.offset : 0f;
        float rawBottom = box[1]-cellBox[1]+target.getHeight()-own;
        if (!expanded) return Math.min(ceiling, Math.round(rawBottom-target.getHeight()));
        float finalBottom = dock ? ceiling : Math.min(rawBottom, slot == liveBlockId ? ceiling : Math.min(ceiling,a.originalBottom));
        a.apply(finalBottom-rawBottom);
        return Math.min(ceiling, Math.round(finalBottom-target.getHeight()));
    }

    void restore() {
        for (Anchor a : anchors) a.restore();
        anchors.clear();
        for (Slots s:slots) s.releaseRail();
        slots.clear();
        if (filler != null && filler.getLayoutParams() instanceof ViewGroup.MarginLayoutParams) {
            ViewGroup.MarginLayoutParams lp = (ViewGroup.MarginLayoutParams)filler.getLayoutParams();
            if (lp.topMargin == appliedMargin && appliedMargin != originalMargin) {
                lp.topMargin=originalMargin; filler.setLayoutParams(lp);
            }
        }
        pager=null; filler=null;
        stockHeight=0;
        searchDocked=false;
    }
}
