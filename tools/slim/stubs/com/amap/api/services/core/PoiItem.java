package com.amap.api.services.core;

/** 空壳数据类（原内置高德 POI 已删，getMyFavorPOIs 返回空列表，正常不会走到）。 */
public class PoiItem {
    public LatLonPoint getLatLonPoint() { return null; }
    public String getPoiId() { return null; }
    public String getSnippet() { return null; }
    public String getTitle() { return null; }
}
