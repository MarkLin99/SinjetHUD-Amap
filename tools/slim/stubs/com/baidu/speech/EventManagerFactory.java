package com.baidu.speech;

import android.content.Context;

/** 精简版桩：百度语音事件管理器工厂 no-op。 */
public class EventManagerFactory {
    public static EventManager create(Context c, String s) { return new EventManager(); }
}
