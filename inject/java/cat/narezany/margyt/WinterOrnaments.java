package cat.narezany.margyt;

/** Stable slots: the server can assign each ornament its own index, independent of its owner. */
final class WinterOrnaments {
    static final class Ornament {
        final int slot, style;
        final String owner;

        Ornament(int slot, int style, String owner) {
            this.slot = slot;
            this.style = style;
            this.owner = owner;
        }
    }

    final float[] x, y;
    final float radius;

    // A low-discrepancy R2 sequence. Extending it never moves an existing ornament.
    private static final double DX = .7548776662466927, DY = .5698402909980532;
    private static final int[] ROW = {263, 319, 389, 461, 543, 621, 700};
    private static final int[] WIDTH = {24, 46, 65, 90, 116, 133, 159};

    WinterOrnaments(int count) {
        x = new float[count];
        y = new float[count];
        int next = 0;
        double gap = 24;
        for (int i = 1; next < count; i++) {
            double u = (i * DX) % 1, v = (i * DY) % 1;
            // Pair distances depend only on the difference in sequence indices.
            // Track a lower bound as we go instead of checking every pair.
            gap = Math.min(gap, Math.hypot(Math.min(u, 1-u)*352, Math.min(v, 1-v)*520));
            float a = (float) (352*u - 176), b = (float) (246 + 520*v);
            if (!onBranch(a, b)) continue;
            x[next] = a;
            y[next++] = b;
        }
        radius = (float) gap * .42f;
    }

    private static boolean onBranch(float x, float y) {
        float edge = Math.abs(x);
        if (edge > 9 + (y - 246)*.325f) return false;
        if (y > 693 && x > 65 && x < 139) return false;
        if (y > 718 && x < -60 && x > -154) return false;
        if (y > 738 && edge > 29) return false;
        for (int i = 0; i < ROW.length; i++) {
            float width = WIDTH[i], t = x / width;
            if (Math.abs(t) > 1.04f) continue;
            float wire = ROW[i] + (1-t*t)*(.22f*width+10)
                    + t*(i%2 == 0 ? 1 : -1)*(width*.13f+3);
            if (Math.abs(y-wire) < 7) return false;
        }
        return true;
    }
}
