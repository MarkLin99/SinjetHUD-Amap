package com.amap.api.navi;

import android.content.Context;

/** 空壳：原内置高德导航语音开关（SDK 已删）。 */
public class AMapNavi {
    private static final AMapNavi INSTANCE = new AMapNavi();
    public static AMapNavi getInstance(Context c) { return INSTANCE; }
    public void startSpeak() {}
    public void stopSpeak() {}
}
