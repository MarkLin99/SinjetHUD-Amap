package cn.sinjet.model.voice;

import org.json.JSONArray;

/** 原接口签名照抄（语音已删，方法不会被调用）。 */
public interface IAsrResultProcessor {
    void onAsrOnlyRawResult(String s);
    void onAsrResult(JSONArray a);
    void onCancelCommand();
    void onUnexecuted();
}
