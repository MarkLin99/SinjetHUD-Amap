package cn.sinjet.model.voice;

import android.content.Context;
import android.os.Handler;
import android.speech.tts.TextToSpeech;
import org.json.JSONObject;

import java.util.Locale;

/**
 * 2026-12-25 精简版桩：原百度语音 BDVoiceModel 的替身。
 * 只保留「车况语音」能力：playWarningText → Android 系统 TextToSpeech（非百度）。
 * 语音助手 / ASR / 唤醒相关方法全部 no-op。
 */
public class BDVoiceModel implements TextToSpeech.OnInitListener {
    private static final BDVoiceModel INSTANCE = new BDVoiceModel();

    private Context mCtx;
    private TextToSpeech mTts;
    private volatile boolean mReady;
    private String mPending;

    public static BDVoiceModel getInstance() { return INSTANCE; }

    public void init(Context ctx) {
        if (ctx != null) {
            try { mCtx = ctx.getApplicationContext(); } catch (Throwable t) { mCtx = ctx; }
        }
    }

    public void deInit() {
        try { if (mTts != null) mTts.shutdown(); } catch (Throwable ignored) {}
        mTts = null;
        mReady = false;
        mPending = null;
    }

    private synchronized void ensureTts() {
        if (mTts != null || mCtx == null) return;
        try { mTts = new TextToSpeech(mCtx, this); } catch (Throwable t) { mTts = null; }
    }

    @Override public void onInit(int status) {
        if (status == TextToSpeech.SUCCESS && mTts != null) {
            try {
                mTts.setLanguage(Locale.CHINA);
                mReady = true;
                String p = mPending;
                mPending = null;
                if (p != null) {
                    mTts.speak(p, TextToSpeech.QUEUE_ADD, null, "warn-" + System.nanoTime());
                }
            } catch (Throwable ignored) {}
        }
    }

    /** 车况语音（门/手刹/安全带/水温/电压/胎压）→ 系统 TTS。 */
    public void playWarningText(String text) {
        if (text == null) return;
        try {
            ensureTts();
            if (mTts != null && mReady) {
                mTts.speak(text, TextToSpeech.QUEUE_ADD, null, "warn-" + System.nanoTime());
            } else {
                mPending = text; // TTS 还没 init 完：等 onInit 再念
            }
        } catch (Throwable ignored) {}
    }

    public void setUpdateUIHandler(Handler h) {}
    public void onVoiceDlgShow() {}
    public void onVoiceDlgDismiss() {}
    public void onClkView(int i) {}
    public void stopRecording() {}
    public void sendNametel(String s) {}
    public void selectPlayer(int i) {}
    public void setResultProcessor(IAsrResultProcessor p) {}
    public AsrResult parseAsrResult(JSONObject o) { return null; }
    public void playNaviText(String s) {}
}
