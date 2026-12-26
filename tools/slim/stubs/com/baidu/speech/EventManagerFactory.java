package com.baidu.speech;

import android.content.Context;

/** 精简版桩：百度语音事件管理器工厂 no-op。 */
public class EventManagerFactory {
    public static EventManager create(Context c, String s) {
        return new EventManager() {
            @Override public void registerListener(EventListener listener) {}
            @Override public void unregisterListener(EventListener listener) {}
            @Override public void send(String a, String b, byte[] c, int d, int e) {}
        };
    }
}
