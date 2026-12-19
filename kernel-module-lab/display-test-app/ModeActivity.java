package org.nx809j.displaylab.probe;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.Log;
import android.view.Display;
import android.view.View;
import android.view.WindowManager;

public final class ModeActivity extends Activity {
    private static final String TAG = "NX809JDisplayTest";
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Runnable finishTest = () -> finish();
    private TestView view;

    @Override
    public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        view = new TestView();
        setContentView(view);
        requestMode(getIntent());
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        requestMode(intent);
    }

    private void requestMode(Intent intent) {
        int hz = intent.getIntExtra("hz", 60);
        Display display = getWindowManager().getDefaultDisplay();
        for (Display.Mode mode : display.getSupportedModes()) {
            if (mode.getPhysicalWidth() == 1216 && mode.getPhysicalHeight() == 2688
                    && Math.abs(mode.getRefreshRate() - hz) < 0.5f) {
                WindowManager.LayoutParams attributes = getWindow().getAttributes();
                attributes.preferredDisplayModeId = mode.getModeId();
                getWindow().setAttributes(attributes);
                view.requested = hz;
                Log.i(TAG, "requested=" + hz + " mode=" + mode.getModeId());
                handler.removeCallbacks(finishTest);
                handler.postDelayed(finishTest, 20000);
                return;
            }
        }
        Log.w(TAG, "requested mode unavailable");
        finish();
    }

    @Override
    protected void onDestroy() {
        handler.removeCallbacks(finishTest);
        super.onDestroy();
    }

    private final class TestView extends View {
        final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        int requested = 60;
        TestView() { super(ModeActivity.this); }
        @Override
        protected void onDraw(Canvas canvas) {
            canvas.drawColor(Color.rgb(20, 27, 39));
            paint.setColor(Color.WHITE);
            paint.setTextSize(42);
            canvas.drawText("NX809J display test  " + requested + " Hz", 32, 90, paint);
            float position = (SystemClock.uptimeMillis() % 2000) / 2000f;
            paint.setColor(Color.rgb(58, 194, 220));
            canvas.drawCircle(36 + position * Math.max(1, getWidth() - 72),
                    getHeight() * 0.5f, 22, paint);
            postInvalidateOnAnimation();
        }
    }
}
