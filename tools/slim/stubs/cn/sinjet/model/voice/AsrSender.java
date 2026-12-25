package cn.sinjet.model.voice;

import java.util.List;

/** 2026-12-25 精简版桩：语音助手 ASR 结果回传已删，全部 no-op。 */
public class AsrSender {
    public static void sendHideAsrPage() {}
    public static void sendContactsFound(String[] s) {}
    public static void sendSearchedPOIResult(List l) {}
    public static void sendRoutePlanInfo(String[] s, int i) {}
}
