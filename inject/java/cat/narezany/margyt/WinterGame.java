package cat.narezany.margyt;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.os.SystemClock;
import android.view.MotionEvent;
import android.view.View;
import android.widget.TextView;

import org.json.JSONArray;
import java.util.Arrays;

/** One server-issued round. Only taps, never the score, are submitted. */
final class WinterGame extends View {
    interface Finish { void send(JSONArray moves); }

    private final boolean pairs;
    private final int[] board;
    private final Bitmap[] toys;
    private final TextView status;
    private final Finish finish;
    private final JSONArray moves = new JSONArray();
    private final boolean[] removed;
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
    private final RectF rect = new RectF();
    private final Bitmap gift, coal;
    private final long[] hit = new long[24];
    private int first = -1, second = -1, score, turns, lastSecond = -1;
    private boolean over;
    private long start;
    private float unit, left, top;

    WinterGame(Context context, boolean pairs, JSONArray data, Bitmap[] toys, TextView status, Finish finish) {
        super(context);
        this.pairs = pairs;
        this.toys = toys;
        this.status = status;
        this.finish = finish;
        board = new int[data.length()];
        removed = new boolean[board.length];
        for (int i=0; i<board.length; i++) board[i] = data.optInt(i);
        gift = token(false);
        coal = token(true);
        Arrays.fill(hit, -1);
        if (pairs) updatePairs();
    }

    // The same painted pieces appear in the lobby and on the playfield.
    static Bitmap token(boolean coal) {
        Bitmap piece = Bitmap.createBitmap(144,144,Bitmap.Config.ARGB_8888);
        Canvas c = new Canvas(piece);
        Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        if (coal) {
            Path chunk = new Path();
            chunk.moveTo(12,88); chunk.lineTo(32,39); chunk.lineTo(75,17);
            chunk.lineTo(117,36); chunk.lineTo(136,88); chunk.lineTo(103,127);
            chunk.lineTo(41,124); chunk.close();
            p.setColor(0xff9faed0);
            p.setStrokeJoin(Paint.Join.ROUND);
            p.setStyle(Paint.Style.STROKE);
            p.setStrokeWidth(5);
            c.drawPath(chunk,p);
            p.setStyle(Paint.Style.FILL);
            p.setColor(0xff283047);
            c.drawPath(chunk,p);
            Path facet = new Path();
            facet.moveTo(32,39); facet.lineTo(75,17); facet.lineTo(117,36);
            facet.lineTo(77,49); facet.close();
            p.setColor(0xff596381);
            c.drawPath(facet,p);
            p.setColor(0xffff9290);
            p.setStrokeCap(Paint.Cap.ROUND);
            p.setStrokeWidth(9);
            c.drawLine(44,68,60,76,p);
            c.drawLine(87,76,103,68,p);
            c.drawLine(62,101,85,101,p);
        } else {
            p.setColor(0xffcf1746);
            c.drawRoundRect(19,53,125,135,13,13,p);
            p.setColor(0xffff4053);
            c.drawRoundRect(19,66,125,127,10,10,p);
            p.setColor(0xffffce50);
            p.setStyle(Paint.Style.STROKE);
            p.setStrokeWidth(11);
            for (int side : new int[]{-1,1}) {
                Path ribbon = new Path();
                ribbon.moveTo(72,47);
                ribbon.cubicTo(72+side*55,-37,72+side*76,47,72,47);
                c.drawPath(ribbon,p);
            }
            p.setStyle(Paint.Style.FILL);
            p.setColor(0xffaf1236);
            c.drawRect(19,66,125,78,p);
            p.setColor(0xffff5a56);
            c.drawRoundRect(10,39,134,70,9,9,p);
            p.setColor(0xffffd852);
            c.drawRect(59,39,85,135,p);
            p.setColor(0xfffff0aa);
            c.drawRect(59,39,85,69,p);
        }
        return piece;
    }

    @Override protected void onSizeChanged(int w, int h, int oldW, int oldH) {
        int cols = pairs ? 3 : 4;
        unit = Math.min(w/(float)cols,h/4f);
        left = (w-unit*cols)/2;
        top = (h-unit*4)/2;
    }

    private void tile(Canvas c, Bitmap bitmap, float x, float y, float radius) {
        rect.set(x-radius,y-radius,x+radius,y+radius);
        c.drawBitmap(bitmap,null,rect,paint);
    }

    private void caption(Canvas c,String text,float x,float y,float size,int color) {
        paint.setTextAlign(Paint.Align.CENTER);
        paint.setTextSize(size);
        paint.setColor(color);
        c.drawText(text,x,y-(paint.descent()+paint.ascent())/2,paint);
        paint.setColor(0xffffffff);
    }

    @Override protected void onDraw(Canvas c) {
        if (unit <= 0) return;
        if (pairs) {
            for (int i=0;i<12;i++) {
                float x=left+unit*(i%3+.5f), y=top+unit*(i/3+.5f), r=unit*.46f;
                boolean up=removed[i] || i==first || i==second;
                paint.setColor(removed[i] ? 0xffc7f4e1 : up ? 0xffffe6ab : 0xff314786);
                c.drawRoundRect(x-r,y-r,x+r,y+r,unit*.16f,unit*.16f,paint);
                paint.setColor(0xffffffff);
                if (up) tile(c,toys[board[i]],x,y,r*.96f);
                else caption(c,"❄",x,y,unit*.40f,0xffe0eaff);
            }
            return;
        }
        if (start == 0) start = SystemClock.uptimeMillis()+1500;
        long ms = SystemClock.uptimeMillis()-start;
        paint.setColor(0xff142348);
        c.drawRoundRect(0,0,getWidth(),getHeight(),unit*.22f,unit*.22f,paint);
        paint.setColor(0x65ffffff);
        for (int i=0;i<55;i++) {
            c.drawCircle((i*97%131)/131f*getWidth(),
                ((i*83+Math.max(ms,0)/42f)%521)/521*getHeight(),unit*(.009f+i%3*.005f),paint);
        }
        paint.setColor(0xffffffff);
        if (ms < 0) caption(c,String.valueOf((-ms+499)/500),getWidth()/2f,getHeight()/2f,unit*.85f,0xffffdc83);
        for (int i=0;i<board.length;i++) {
            long age = ms-i*700L;
            if (age < 0 || age >= 2100) continue;
            float x=lane(i), y=fall(age);
            if (!removed[i]) tile(c,board[i]<4 ? gift : coal,x,y,unit*.385f);
            else if (ms-hit[i]<330) caption(c,board[i]<4 ? "+1" : "−1",x,fall(hit[i]-i*700L)
                    -(ms-hit[i])*unit/960f,unit*.32f,board[i]<4 ? 0xff96ffd1 : 0xffff9b9b);
        }
        int seconds=(int)((18200-Math.max(0,ms)+999)/1000);
        if (seconds != lastSecond) {
            lastSecond=seconds;
            status.setText("Очки  " + score + " / 12      ·      " + Math.max(0,seconds) + " сек");
        }
        if (ms>=18200) end();
        else if (!over) postInvalidateOnAnimation();
    }

    private float lane(int i) { return left+(board[i]%4+.5f)*unit; }
    private float fall(long age) { return top+unit*(.38f+3.24f*age/2100f); }

    @Override public boolean onTouchEvent(MotionEvent event) {
        if (event.getActionMasked()!=MotionEvent.ACTION_DOWN || unit<=0 || over) return true;
        float x=event.getX(), y=event.getY();
        if (pairs) {
            if (x>=left && x<left+3*unit && y>=top && y<top+4*unit)
                flip((int)((y-top)/unit)*3+(int)((x-left)/unit));
        } else if (start!=0) {
            long ms=SystemClock.uptimeMillis()-start;
            for (int i=0;i<board.length;i++) {
                long age=ms-i*700L;
                if (removed[i] || age<0 || age>=2100 ||
                        Math.hypot(x-lane(i),y-fall(age))>unit*.49f) continue;
                removed[i]=true;
                hit[i]=ms;
                score=Math.max(0,score+(board[i]<4 ? 1 : -1));
                moves.put(new JSONArray().put(i).put(ms));
                lastSecond=-1;
                break;
            }
        }
        return true;
    }

    private void updatePairs() {
        status.setText("Пары  " + score + " / 6      ·      Ходы  " + turns + " / 14");
    }

    private void flip(int index) {
        if (second>=0 || first==index || removed[index]) return;
        moves.put(index);
        invalidate();
        if (first<0) { first=index; return; }
        second=index;
        turns++;
        boolean match=board[first]==board[second];
        if (match) {
            removed[first]=removed[second]=true;
            score++;
        }
        updatePairs();
        postDelayed(() -> {
            if (!isAttachedToWindow()) return;
            first=second=-1;
            invalidate();
            if (score==6 || turns==14) end();
        },match ? 220 : 690);
    }

    private void end() {
        if (over) return;
        over=true;
        post(() -> { if (isAttachedToWindow()) finish.send(moves); });
    }
}
