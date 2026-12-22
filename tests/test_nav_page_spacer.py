"""The stock tab spacer is collapsed reversibly, without changing Android's gesture area."""
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCES = {
    "android/os/SystemClock.java": "package android.os; public class SystemClock {static long now; public static int step=300; public static long uptimeMillis(){return now+=step;}}",
    "android/util/Log.java": "package android.util; public class Log { public static int d(String k,String s){return 0;} }",
    "android/util/DisplayMetrics.java": "package android.util; public class DisplayMetrics {public float density=2.75f;}",
    "android/view/ViewParent.java": "package android.view; public interface ViewParent { ViewParent getParent(); }",
    "android/content/res/Resources.java": """package android.content.res;
public class Resources {
    public android.util.DisplayMetrics getDisplayMetrics(){return new android.util.DisplayMetrics();}
    public static class NotFoundException extends RuntimeException {}
    public String getResourcePackageName(int id) { return "test"; }
    public int getIdentifier(String name,String type,String pkg) {return java.util.Arrays.asList("cnk","viewpager_container","wpe","ibg","cha","iy4","view_pager_layout_wrapper","viewpager","bqx","lj3","i_y","vhx","ew1","o3b","tv_live_nickname","tv_live_title","lje","zsh","g7s","epz","videomusiccoverblock","w9l").indexOf(name)+7;}
}""",
    "android/view/View.java": """package android.view;
public class View implements ViewParent {
    public static final int NO_ID=-1,VISIBLE=0,INVISIBLE=4,GONE=8;
    public int x,y,w,h,id,vis; public boolean click,focus; public ViewGroup parent; public float a=1f; public float getAlpha(){return a;} public void setAlpha(float v){a=v;}
    public ViewGroup.LayoutParams lp=new ViewGroup.MarginLayoutParams(); public ViewGroup.LayoutParams getLayoutParams(){return lp;} public void setLayoutParams(ViewGroup.LayoutParams p){lp=p;} public float ty; public float getTranslationY(){return ty;} public void setTranslationY(float y){ty=y;} public View findViewById(int key){return id==key?this:null;} public int getId(){return id;} public int getWidth(){return w;} public int getHeight(){return h;}
    public int getVisibility(){return vis;} public void setVisibility(int n){vis=n;}
    public boolean isAttachedToWindow(){return parent!=null;} public boolean isShown(){return vis==VISIBLE;}
    public boolean isClickable(){return click;} public boolean isFocusable(){return focus;}
    public ViewParent getParent(){return parent;} public void getLocationInWindow(int[] a){a[0]=x;a[1]=y+Math.round(ty);}
    public android.content.res.Resources getResources(){ return new android.content.res.Resources(); }
}""",
    "android/view/ViewGroup.java": """package android.view;
public class ViewGroup extends View {
    public static class LayoutParams { public int height; } public static class MarginLayoutParams extends LayoutParams {public int topMargin,bottomMargin;}
    private final java.util.List<View> children=new java.util.ArrayList<>();
    public View findViewById(int key){if(id==key)return this;for(View v:children){View m=v.findViewById(key);if(m!=null)return m;}return null;}
    public int getChildCount(){return children.size();} public View getChildAt(int i){return children.get(i);}
    public void add(View v){v.parent=this;children.add(v);}
}""",
    "android/widget/Space.java": "package android.widget; public class Space extends android.view.View {}",
    "cat/narezany/margyt/Check.java": """package cat.narezany.margyt;
import android.view.*; import android.widget.Space;
public class Check {
    static <T extends View> T box(T v, int id,int x,int y,int w,int h) {v.id=id;v.x=x;v.y=y;v.w=w;v.h=h;v.lp.height=h;return v;}
    static void ck(boolean ok) { if(!ok) throw new AssertionError(); }
    public static void main(String[] args) {
        ViewGroup host=box(new ViewGroup(),2,0,0,1080,2416), bar=box(new ViewGroup(),4,0,2251,1080,165);
        ViewGroup feed=box(new ViewGroup(),8,0,0,1080,2416), friends=box(new ViewGroup(),10,0,0,1080,2416);
        ViewGroup inbox=box(new ViewGroup(),12,0,0,1080,2416);host.add(feed);host.add(friends);host.add(inbox);host.add(bar);
        View filler=box(new View(),7,0,2281,1080,135);feed.add(filler);filler.a=.8f;
        View overlay=box(new View(),9,0,2281,1080,135);friends.add(overlay);
        View row=box(new View(),11,0,2281,1080,135);inbox.add(row);
        View gesture=box(new View(),7,0,2416,1080,44);feed.add(gesture);
        View lookalike=box(new View(),11,0,2281,1080,135);feed.add(lookalike);
        View button=box(new View(),7,0,2281,1080,135);button.click=true;feed.add(button);
        NavPageSpacer s=new NavPageSpacer();s.update(bar,-1,0);ck(filler.a==.8f);
        s.update(bar,0,12);ck(filler.a==0f && filler.vis==View.VISIBLE && filler.h==135);
        ck(overlay.a==1f && row.vis==0 && gesture.a==1f && button.a==1f);
        s.update(bar,1,13);ck(filler.vis==0 && overlay.a==0 && overlay.vis==0 && row.vis==0);
        s.update(bar,3,14);ck(filler.a==.8f && overlay.a==1f && row.vis==View.GONE && lookalike.vis==0);
        // Switching to glass on the open Inbox restores the row, retains its height, and hides paint only.
        s.setReserveInboxRow(true);s.update(bar,3,14);ck(row.vis==View.VISIBLE && row.a==0f && row.h==135 && lookalike.a==1f);
        s.setReserveInboxRow(true);s.update(bar,3,14);ck(row.vis==View.VISIBLE && row.a==0f);
        s.update(bar,-1,15);ck(row.vis==View.VISIBLE && row.a==1f && filler.a==.8f && overlay.a==1f);
        row.a=.7f;s.update(bar,3,16);ck(row.vis==View.VISIBLE && row.a==0f);
        s.setReserveInboxRow(false);s.update(bar,3,17);ck(row.vis==View.GONE && row.a==.7f);
        s.update(bar,-1,18);ck(row.vis==View.VISIBLE && row.a==.7f);
        inbox.vis=View.INVISIBLE;s.update(bar,3,16);ck(row.vis==View.VISIBLE);s.restore();
        ViewGroup wrap=box(new ViewGroup(),13,0,0,1080,2281),vp=box(new ViewGroup(),14,0,0,1080,2281);
        feed.add(wrap);wrap.add(vp);ViewGroup video=box(new ViewGroup(),20,0,0,1080,2281);vp.add(video);
        View caption=box(new View(),15,0,1975,1080,206);video.add(caption);
        ViewGroup railParent=box(new ViewGroup(),24,0,0,1080,2281);
        ViewGroup rail=box(new ViewGroup(),23,0,1118,1080,1163);video.add(railParent);railParent.add(rail);
        View cover=box(new View(),27,819,2020,261,261);railParent.add(cover);
        View like=box(new View(),25,904,1450,176,123),comment=box(new View(),26,904,1615,176,165);rail.add(like);rail.add(comment);
        s.setVisualInset(33);
        s.update(bar,0,40);ck(filler.vis==View.VISIBLE && filler.lp.height==135 && filler.a==0f && Math.max(0, filler.h+((ViewGroup.MarginLayoutParams)filler.lp).topMargin)==0 && ((ViewGroup.MarginLayoutParams)wrap.lp).bottomMargin==0 && caption.ty==0);
        // The native layout stretched the VIDEO and tried moving its caption down 135 px.
        vp.h=video.h=2416;caption.y+=135;rail.y+=135;cover.y+=135;s.update(bar,0,48);
        ck(rail.y+rail.h+rail.ty==2240 && cover.ty==rail.ty && like.ty==0 && comment.ty==0);
        // Host rewrote the translation during swipe; recover once. Already-high controls stay native.
        rail.setTranslationY(0);s.update(bar,0,49);ck(rail.y+rail.h+rail.ty==2240);
        rail.y-=260;s.update(bar,0,49);ck(rail.ty==0 && cover.ty==0);
        rail.y+=260;s.update(bar,0,49);ck(rail.ty==-176 && cover.ty==-176);
        ck(caption.ty==-135f && caption.y+caption.ty+caption.h==2181f);
        s.update(bar,0,50);ck(caption.ty==-135f);
        // A genuine action row can appear on a recycled post: do not paint it behind the tabs
        // or hide its content; move both the caption and row above the floating controls instead.
        ViewGroup action=box(new ViewGroup(),16,0,2316,1080,100);video.add(action);s.update(bar,0,52);
        ck(action.vis==0 && action.y+action.ty+action.h<=2240);
        ck(caption.y+caption.ty+caption.h<=action.y+action.ty);

        // A non-search action row keeps the v7 safe ceiling. A native search row docks 2dp
        // above the actual 48dp painted pill, not the top of its taller 60dp touch container.
        s.setVisualInset(33);s.update(bar,0,53);ck(action.y+action.ty+action.h==2240&&!s.searchDocked());
        ViewGroup sr=box(new ViewGroup(),17,0,2316,1080,100);action.add(sr);
        // The row may finish binding (or disappear) within the same cache interval, with no
        // subsequent frame when the video itself is rendered on a different surface.
        android.os.SystemClock.step=0;
        sr.add(box(new View(),18,90,2343,800,45));sr.add(box(new View(),19,33,2343,44,44));
        s.update(bar,0,54);ck(s.searchDocked() && action.vis==0 && action.y+action.ty+action.h==2278);
        ck(caption.y+caption.ty+caption.h<=action.y+action.ty);
        sr.vis=View.INVISIBLE;s.update(bar,0,54);ck(!s.searchDocked() && action.y+action.ty+action.h==2240);
        sr.vis=View.VISIBLE;s.update(bar,0,54);ck(s.searchDocked() && action.y+action.ty+action.h==2278);
        android.os.SystemClock.step=300;
        // A disabled-comments layout retains the genuine like + share stack.
        comment.id=55;View share=box(new View(),28,904,2040,176,145);rail.add(share);
        rail.y-=100;cover.y-=100;s.update(bar,0,54);
        ck(rail.y+rail.h+rail.ty==2178 && cover.ty==rail.ty && action.y+action.ty==2178);
        s.update(bar,0,54);ck(rail.ty==-138 && cover.ty==-138);
        // LIVE previews have a separate actual-control group; a same-id lookalike without the
        // native LIVE children does not qualify. Its video and the ordinary post don't move.
        ViewGroup liveCell=box(new ViewGroup(),41,0,0,1080,2416),live=box(new ViewGroup(),20,0,2017,1080,366);
        vp.add(liveCell);liveCell.add(live);
        ViewGroup unrelated=box(new ViewGroup(),23,0,2200,1080,216);liveCell.add(unrelated);s.update(bar,0,54);ck(live.ty==0);
        live.add(box(new View(),21,33,2249,200,61));live.add(box(new View(),22,33,2333,100,50));
        s.update(bar,0,54);ck(live.y+live.ty+live.h==2240 && liveCell.ty==0 && unrelated.ty==0);
        s.update(bar,1,55);ck(rail.ty==0 && cover.ty==0 && !s.searchDocked()&&live.ty==0f&&caption.ty==0f&&action.ty==0f&&filler.vis==View.VISIBLE&&filler.lp.height==135&&overlay.a==0f&&((ViewGroup.MarginLayoutParams)filler.lp).topMargin==0);

    }
}"""
}

class NavPageSpacerTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("javac") and shutil.which("java"), "requires JDK")
    def test_scoped_spacer_and_restoration(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=pathlib.Path(tmp)
            for name,source in SOURCES.items():
                p=d/name
                p.parent.mkdir(parents=True,exist_ok=True)
                p.write_text(source,encoding="utf-8")
            production=ROOT/"inject/java/cat/narezany/margyt/NavPageSpacer.java"
            subprocess.run(["javac","-encoding","UTF-8","-d",str(d),str(production),str(production.with_name("NavFeedTextInset.java")),
                            *[str(d/n) for n in SOURCES]],check=True)
            subprocess.run(["java","-cp",str(d),"cat.narezany.margyt.Check"],check=True)
