package cn.sinjet.model.voice;

import org.json.JSONObject;

/** 2026-12-25 精简版桩：ASR 结果数据类（原字段名保留，避免外部引用断裂）。 */
public class AsrResult {
    public String domain;
    public String intent;
    public JSONObject intentObj;
}
