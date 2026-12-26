package cn.sinjet.model.voice;

import android.content.Context;
import android.os.Handler;
import android.speech.tts.TextToSpeech;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Locale;

/**
 * 2026-12-25 精简版桩：原百度语音 BDVoiceModel 的替身。
 * 只保留「车况语音」能力：playWarningText → Android 系统 TextToSpeech（非百度）。
 * 语音助手 / ASR / 唤醒相关方法全部 no-op。
 */
public class BDVoiceModel {
    private static final BDVoiceModel INSTANCE = new BDVoiceModel();
    private static final int MAX_PENDING = 8;

    private Context mCtx;
    private TextToSpeech mTts;
    private volatile boolean mReady;
    private TtsAttempt mAttempt;
    private final ArrayList<String> mPending = new ArrayList<String>();

    public static BDVoiceModel getInstance() { return INSTANCE; }

    public void init(Context ctx) {
        if (ctx == null) return;
        Context app = ctx;
        try {
            Context candidate = ctx.getApplicationContext();
            if (candidate != null) app = candidate;
        } catch (Throwable ignored) {}
        synchronized (this) {
            if (mCtx == null) mCtx = app;
        }
    }

    public void deInit() {
        TextToSpeech oldTts;
        TtsAttempt oldAttempt;
        synchronized (this) {
            oldTts = mTts;
            oldAttempt = mAttempt;
            mTts = null;
            mAttempt = null;
            mReady = false;
            mPending.clear();
        }
        if (oldAttempt != null) oldAttempt.invalidate();
        try {
            if (oldTts != null) oldTts.shutdown();
        } catch (Throwable ignored) {}
    }

    private void ensureTtsLocked() {
        if (mTts != null || mCtx == null) return;
        TtsAttempt attempt = new TtsAttempt(this);
        mAttempt = attempt;
        TextToSpeech tts;
        try {
            tts = new TextToSpeech(mCtx, attempt);
        } catch (Throwable t) {
            if (mAttempt == attempt) mAttempt = null;
            mReady = false;
            return;
        }
        if (mAttempt != attempt) {
            try { tts.shutdown(); } catch (Throwable ignored) {}
            return;
        }
        mTts = tts;
        attempt.attach(tts);
    }

    private void completeInitLocked(TtsAttempt attempt, int status) {
        if (mAttempt != attempt || mTts == null) return;
        if (status != TextToSpeech.SUCCESS) {
            failAttemptLocked(attempt);
            return;
        }
        try {
            int languageResult = mTts.setLanguage(Locale.CHINA);
            if (languageResult == TextToSpeech.LANG_MISSING_DATA
                    || languageResult == TextToSpeech.LANG_NOT_SUPPORTED) {
                failAttemptLocked(attempt);
                return;
            }
            mReady = true;
            while (!mPending.isEmpty()) {
                speakLocked(mPending.remove(0));
            }
        } catch (Throwable t) {
            failAttemptLocked(attempt);
        }
    }

    private void failAttemptLocked(TtsAttempt attempt) {
        if (mAttempt != attempt) return;
        TextToSpeech tts = mTts;
        mAttempt = null;
        mTts = null;
        mReady = false;
        attempt.invalidate();
        try {
            if (tts != null) tts.shutdown();
        } catch (Throwable ignored) {}
    }

    private void speakLocked(String text) {
        if (text == null || !mReady || mTts == null) return;
        try {
            mTts.speak(text, TextToSpeech.QUEUE_ADD, null);
        } catch (Throwable ignored) {}
    }

    private static final class TtsAttempt implements TextToSpeech.OnInitListener {
        private final BDVoiceModel mOwner;
        private TextToSpeech mEngine;
        private int mCallbackStatus = -1;

        TtsAttempt(BDVoiceModel owner) {
            mOwner = owner;
        }

        @Override
        public void onInit(int status) {
            synchronized (mOwner) {
                mCallbackStatus = status;
                if (mEngine != null) mOwner.completeInitLocked(this, status);
            }
        }

        void attach(TextToSpeech engine) {
            synchronized (mOwner) {
                mEngine = engine;
                if (mCallbackStatus != -1) mOwner.completeInitLocked(this, mCallbackStatus);
            }
        }

        void invalidate() {
            synchronized (mOwner) {
                mEngine = null;
            }
        }
    }

    /** 车况语音（门/手刹/安全带/水温/电压/胎压）→ 系统 TTS。 */
    public void playWarningText(String text) {
        if (text == null) return;
        synchronized (this) {
            if (mReady && mTts != null) {
                speakLocked(text);
                return;
            }
            if (mPending.size() >= MAX_PENDING) mPending.remove(0);
            mPending.add(text);
            ensureTtsLocked();
        }
    }

    public void setUpdateUIHandler(Handler h) {}
    public void onVoiceDlgShow() {}
    public void onVoiceDlgDismiss() {}
    public void onClkView(int i) {}
    public void stopRecording() {}
    public void sendNametel(String s) {}
    public void selectPlayer(int i) {}
    public void setResultProcessor(IAsrResultProcessor p) {}
    public static AsrResult parseAsrResult(JSONObject o) { return null; }
    public void playNaviText(String s) {}
}
