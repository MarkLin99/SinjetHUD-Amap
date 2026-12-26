package com.baidu.speech;

/** 精简版桩：保留原接口类型，具体 no-op 实现由 EventManagerFactory 返回。 */
public interface EventManager {
    void registerListener(EventListener listener);
    void unregisterListener(EventListener listener);
    void send(String a, String b, byte[] c, int d, int e);
}
