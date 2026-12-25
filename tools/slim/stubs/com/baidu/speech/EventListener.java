package com.baidu.speech;

/** 精简版桩：百度语音事件监听接口（原签名）。 */
public interface EventListener {
    void onEvent(String name, String params, byte[] data, int offset, int length);
}
