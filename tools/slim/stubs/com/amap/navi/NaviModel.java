package com.amap.navi;

import android.content.Context;
import java.util.ArrayList;
import java.util.List;

/**
 * 2026-12-25 精简版空壳桩：原包「内置高德导航」已删（libAMapSDK 等整块）。
 * 保留方法签名，调用 no-op；isAmapNavigating/isHomeSet/isOfficeSet → false。
 */
public class NaviModel {
    private static final NaviModel INSTANCE = new NaviModel();

    public static NaviModel getInstance() { return INSTANCE; }
    public void init(Context c) {}
    public void deInit() {}
    public boolean isAmapNavigating() { return false; }
    public boolean isNetworkAvailable() { return false; }
    public boolean isHomeSet() { return false; }
    public boolean isOfficeSet() { return false; }
    public void startLocation() {}
    public void setCurCityName(String s) {}
    public void onRequestTrafficData() {}
    public void onSelectedInnerVoice(boolean b) {}
    public void playNaviText(String s) {}
    public void goHome(Context c, boolean b) {}
    public void gotoOffice(Context c, boolean b) {}
    public void onClkSetHomeAddress() {}
    public void onClkSetOfficeAddress() {}
    public void setEndPoint(cn.sinjet.entity.ShortPOI p) {}
    public void requestCalculateRoute(Context c, boolean b) {}
    public void addMyFavorPOI(cn.sinjet.entity.ShortPOI p) {}
    public void deleteMyFavorItem(cn.sinjet.entity.ShortPOI p) {}
    public List getMyFavorPOIs() { return new ArrayList(); }
}
