"""Exercise the folder filters and TikTok's asynchronous list replacement."""
import pathlib
import shutil
import subprocess
import tempfile
import unittest

from test_settings_safety_runtime import method


@unittest.skipUnless(shutil.which("javac") and shutil.which("java"), "JDK required")
class ChatFoldersRuntimeTest(unittest.TestCase):
    def test_native_updates_and_service_rows(self):
        source = "ChatFolders.java"
        narrowed = method(source, "    private static final class Narrowed")
        for dex, java in {
            "1Hw7": "Adapter", "16bj": "Listener", "0T89": "Personal",
            "0T8V": "Wrapper", "0T8D": "PersonRow", "0T8E": "GroupRow",
        }.items():
            narrowed = narrowed.replace("X." + dex, "X." + java)
        harness = "\n".join([
            narrowed,
            method(source, "    private static void shape"),
            method(source, "    private static boolean marksOnly"),
            method(source, "    private static String clean"),
        ])
        sources = {
            "X/Adapter.java": """package X;
import java.util.*;
public class Adapter {
    public final Differ LL = new Differ();
    public static class Differ {
        public List<?> LJ;
        public int LJI;
        public final List<Listener> LIZLLL = new java.util.concurrent.CopyOnWriteArrayList<>();
        public Runnable queued;
        public void LIZIZ(List<?> value, Runnable done) {
            int revision = ++LJI;
            queued = () -> {
                if (revision != LJI) return;
                List<?> before = LJ;
                LJ = value;
                for (Listener listener : LIZLLL) listener.LIZ(before, value);
                if (done != null) done.run();
            };
        }
        public void commit() { Runnable next = queued; queued = null; next.run(); }
    }
}
""",
            "X/Listener.java": """package X;
public interface Listener { void LIZ(java.util.List<?> before, java.util.List<?> after); }
""",
            "X/Personal.java": """package X;
public class Personal {
    public final String LLJJJ, uid;
    public Personal(String title, String uid) { LLJJJ = title; this.uid = uid; }
    public String getInboxUid() { return uid; }
}
""",
            "X/Group.java": """package X;
public class Group {
    public final String LLJJJ;
    public Group(String title) { LLJJJ = title; }
}
""",
            "X/Wrapper.java": """package X;
public class Wrapper {
    public final Object LIZ;
    public Wrapper(Object item) { LIZ = item; }
}
""",
            "X/PersonRow.java": """package X;
public class PersonRow {
    public final Personal LLJJL;
    public PersonRow(String name, String uid) { LLJJL = new Personal(name, uid); }
}
""",
            "X/GroupRow.java": """package X;
public class GroupRow {
    public final Group LLJJL = new Group("Renamed, Other");
}
""",
            "Test.java": """import java.lang.reflect.*;
import java.util.*;
import X.*;

public class Test {
    static final int TAG_HIDDEN = 1;
    static long settleUntil;
    static String active = "work";
    static Narrowed narrowed;
    static final Folder folder = new Folder();
    static final ViewGroup recycler = new ViewGroup();
    static class Folder {
        final String id = "work";
        final Map<String, String> chats = new LinkedHashMap<>();
    }
    static class View {
        static final int VISIBLE = 0, INVISIBLE = 4;
        String key;
        int visibility;
        Object tag;
        ViewGroup.MarginLayoutParams params = new ViewGroup.MarginLayoutParams();
        Object getTag(int id) { return tag; }
        void setTag(int id, Object value) { tag = value; }
        ViewGroup.LayoutParams getLayoutParams() { return params; }
        void setLayoutParams(ViewGroup.LayoutParams value) { params = (ViewGroup.MarginLayoutParams) value; }
        int getHeight() { return params.height; }
        int getVisibility() { return visibility; }
        void setVisibility(int value) { visibility = value; }
    }
    public static class ViewGroup extends View {
        static class LayoutParams { int height = 72; }
        static class MarginLayoutParams extends LayoutParams { int topMargin = 3, bottomMargin = 4; }
        final Adapter adapter = new Adapter();
        final Queue<Runnable> posts = new ArrayDeque<>();
        public Adapter getAdapter() { return adapter; }
        void post(Runnable work) { posts.add(work); }
    }
    static class Diary {
        static void detail(String text) { throw new AssertionError(text); }
    }
    static Folder folder(String id) { return folder.id.equals(id) ? folder : null; }
    static String keyOf(View view) { return view.key; }
    static boolean header(View view) { return false; }
    static void scrollTo(ViewGroup view, int position) {}
    static ViewGroup inbox() { return recycler; }
    static void filter(ViewGroup list, String id) {
        try { check(narrowed.apply(folder(id)), "updated list can be filtered"); }
        catch (Exception error) { throw new AssertionError(error); }
    }
    static void check(boolean value, String message) {
        if (!value) throw new AssertionError(message);
    }
""" + harness + """
    public static void main(String[] args) throws Exception {
        folder.chats.put("42", "Original name");
        folder.chats.put("n:Legacy ✨", "Legacy ✨");
        View service = new View(), wanted = new View(), excluded = new View();
        wanted.key = "42";
        excluded.key = "13";
        service.tag = new int[] {72, 3, 4, View.VISIBLE};
        service.params.height = service.params.topMargin = service.params.bottomMargin = 0;
        service.visibility = View.INVISIBLE;
        shape(service);
        shape(wanted);
        shape(excluded);
        check(service.getHeight() == 72 && service.visibility == View.VISIBLE && service.tag == null
            && service.params.topMargin == 3 && service.params.bottomMargin == 4, "restore a hidden service row");
        check(wanted.getHeight() == 72 && excluded.getHeight() == 0, "filter only excluded chats");

        Wrapper activity = new Wrapper(new Object()), system = new Wrapper(new Object());
        Wrapper saved = new Wrapper(new PersonRow("Renamed", "42"));
        Wrapper legacy = new Wrapper(new PersonRow("Legacy", "14"));
        Wrapper namesake = new Wrapper(new PersonRow("Renamed", "13"));
        Wrapper group = new Wrapper(new GroupRow());
        Adapter.Differ differ = recycler.adapter.LL;
        differ.LJ = Arrays.asList(activity, saved, namesake, group, system);
        narrowed = Narrowed.bind(recycler);
        check(!narrowed.apply(folder), "keep pagination when a saved conversation is missing");
        differ.LJ = Arrays.asList(activity, saved, namesake, group, system, legacy);
        narrowed.restore();
        narrowed = Narrowed.bind(recycler);
        check(narrowed.apply(folder), "filter the native list when all members are loaded");
        differ.commit();
        check(differ.LJ.equals(Arrays.asList(activity, saved, system, legacy)), "preserve order, service rows and old folder keys");

        Wrapper notification = new Wrapper(new Object());
        List<?> refreshed = Arrays.asList(activity, namesake, group, notification, legacy, saved);
        differ.LIZIZ(refreshed, null);
        differ.commit();
        recycler.posts.remove().run();
        differ.commit();
        check(differ.LJ.equals(Arrays.asList(activity, notification, legacy, saved)), "filter native updates");
        narrowed.restore();
        differ.commit();
        check(differ.LJ == refreshed && differ.LIZLLL.isEmpty(), "restore newest inbox and detach listener");

        narrowed = Narrowed.bind(recycler);
        narrowed.apply(folder);
        differ.commit();
        List<?> pending = Arrays.asList(saved, activity, system, legacy);
        differ.LIZIZ(pending, null);
        narrowed.restore();
        differ.commit();
        check(differ.LJ == pending, "leaving must preserve a pending native update");
    }
}
""",
        }
        with tempfile.TemporaryDirectory() as folder:
            paths = []
            for name, contents in sources.items():
                path = pathlib.Path(folder) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(contents, encoding="utf-8")
                paths.append(str(path))
            compiled = subprocess.run(
                ["javac", "-encoding", "UTF-8", "-d", folder, *paths],
                capture_output=True, text=True,
            )
            self.assertEqual(0, compiled.returncode, compiled.stderr)
            executed = subprocess.run(
                ["java", "-cp", folder, "Test"], capture_output=True, text=True,
            )
            self.assertEqual(0, executed.returncode, executed.stderr)
