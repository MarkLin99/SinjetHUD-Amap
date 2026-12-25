package com.baidu.android.common.logging;

/** 精简版桩：原百度公共日志类（只被调 e/i）。 */
public final class Log {
    public static void e(String a, String b) { android.util.Log.e(a, b); }
    public static void i(String a, String b) { android.util.Log.i(a, b); }
}
