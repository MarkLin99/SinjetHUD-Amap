package cn.sinjet.model.voice;

/** 2026-12-25 精简版桩：百度语音唤醒已删，只留被外部引用的监听接口。 */
public class BaiduWakeup {
    public interface IWakeupSuccessListener {
        void onWakeupSuccess();
    }
}
