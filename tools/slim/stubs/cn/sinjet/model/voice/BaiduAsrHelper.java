package cn.sinjet.model.voice;

import org.json.JSONArray;

/** 2026-12-25 精简版桩：语音助手/ASR 已删，全部 no-op。 */
public class BaiduAsrHelper {
    public static void setWakeupSuccessListener(BaiduWakeup.IWakeupSuccessListener l) {}
    public static void handleJsonArray(JSONArray a) {}
    public static void handleOnlyRawText(String s) {}
    public static void setResultProcessor(IAsrResultProcessor p) {}
    public static void deInitBaiduAsr() {}
    public static void initBaiduAsr() {}
    public static void initAsrAboutMediaPlayer() {}
    public static void hideAsrPage() {}
    public static void playHint(String s) {}
    public static void requestVoiceAnswer(String s) {}
}
