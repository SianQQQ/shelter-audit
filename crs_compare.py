"""
Exercise 2: CRS Compare — TWD67 vs WGS84 座標差異分析

目的：
氣象站 API 每個測站有兩組座標（TWD67 和 WGS84），
如果把 TWD67 座標直接當成 WGS84 使用（不做轉換），會產生系統性偏移。
本程式將兩組座標都當成 WGS84 畫在同一張地圖上，並統計差距。

預期結果：TWD67 vs WGS84 ≈ 850 公尺（與集集地震文獻中的 800m 一致）
"""

import os
import csv
import math
import requests
import urllib3
import folium

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ============================================================
# 設定
# ============================================================

CWA_API_KEY = "CWA-0724BA92-45E7-4A8D-94B2-35B3D2F8D2DC"

# 自動氣象站觀測資料（含 TWD67 + WGS84 雙座標）
API_URL = "https://opendata.cwa.gov.tw/api/v1/rest/datastore/O-A0001-001"

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "outputs")
MAP_OUTPUT = os.path.join(OUTPUT_DIR, "crs_compare_map.html")
CSV_OUTPUT = os.path.join(OUTPUT_DIR, "crs_compare_results.csv")


# ============================================================
# Haversine 距離計算
# ============================================================

def haversine(lat1, lon1, lat2, lon2):
    """計算兩點之間的大圓距離（公尺）"""
    R = 6371000  # 地球半徑（公尺）
    lat1_r, lat2_r = math.radians(lat1), math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + \
        math.cos(lat1_r) * math.cos(lat2_r) * math.sin(dlon / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


# ============================================================
# 主程式
# ============================================================

def main():
    print("=" * 55)
    print("  CRS Compare: TWD67 vs WGS84 座標差異分析")
    print("=" * 55)

    # 1. 擷取氣象站資料
    print("\n正在擷取自動氣象站資料...")
    params = {"Authorization": CWA_API_KEY, "limit": 1000}
    response = requests.get(API_URL, params=params, verify=False, timeout=30)
    response.raise_for_status()

    data = response.json()
    stations = data["records"]["Station"]
    print(f"取得 {len(stations)} 個測站")

    # 2. 解析兩組座標並計算差距
    results = []
    for st in stations:
        name = st["StationName"]
        county = st["GeoInfo"]["CountyName"]
        coords = st["GeoInfo"]["Coordinates"]

        # 取出 TWD67 和 WGS84 座標
        twd67 = None
        wgs84 = None
        for c in coords:
            try:
                lat = float(c["StationLatitude"])
                lon = float(c["StationLongitude"])
            except (ValueError, TypeError):
                continue
            if c["CoordinateName"] == "TWD67":
                twd67 = (lat, lon)
            elif c["CoordinateName"] == "WGS84":
                wgs84 = (lat, lon)

        if not twd67 or not wgs84:
            continue

        # 計算兩組座標的距離（把 TWD67 當 WGS84 用時的偏移量）
        dist = haversine(twd67[0], twd67[1], wgs84[0], wgs84[1])

        results.append({
            "測站名稱": name,
            "縣市": county,
            "TWD67_lat": twd67[0],
            "TWD67_lon": twd67[1],
            "WGS84_lat": wgs84[0],
            "WGS84_lon": wgs84[1],
            "差距(m)": round(dist, 1),
        })

    print(f"成功解析 {len(results)} 個測站的雙座標")

    # 3. 統計差距
    distances = [r["差距(m)"] for r in results]
    avg_dist = sum(distances) / len(distances)
    max_dist = max(distances)
    min_dist = min(distances)

    print(f"\n{'='*40}")
    print(f"  TWD67 vs WGS84 座標差距統計")
    print(f"{'='*40}")
    print(f"  測站數量: {len(results)}")
    print(f"  平均差距: {avg_dist:.1f} 公尺")
    print(f"  最大差距: {max_dist:.1f} 公尺")
    print(f"  最小差距: {min_dist:.1f} 公尺")
    print(f"{'='*40}")

    # 4. 建立地圖（TWD67 藍色、WGS84 紅色、連線）
    print("\n正在繪製比較地圖...")
    m = folium.Map(location=[23.5, 120.9], zoom_start=8)

    for r in results:
        twd_pos = [r["TWD67_lat"], r["TWD67_lon"]]
        wgs_pos = [r["WGS84_lat"], r["WGS84_lon"]]

        popup_html = f"""
        <div style="font-family: sans-serif; min-width: 200px;">
            <h4>{r['測站名稱']} ({r['縣市']})</h4>
            <b style="color: blue;">TWD67:</b> ({r['TWD67_lat']:.6f}, {r['TWD67_lon']:.6f})<br>
            <b style="color: red;">WGS84:</b> ({r['WGS84_lat']:.6f}, {r['WGS84_lon']:.6f})<br>
            <b>差距: {r['差距(m)']:.1f} m</b>
        </div>
        """

        # TWD67 點（藍色）
        folium.CircleMarker(
            location=twd_pos, radius=5,
            color="blue", fill=True, fill_color="blue", fill_opacity=0.7,
            tooltip=f"{r['測站名稱']} TWD67",
        ).add_to(m)

        # WGS84 點（紅色）
        folium.CircleMarker(
            location=wgs_pos, radius=5,
            color="red", fill=True, fill_color="red", fill_opacity=0.7,
            popup=folium.Popup(popup_html, max_width=280),
            tooltip=f"{r['測站名稱']} WGS84 (差距 {r['差距(m)']:.0f}m)",
        ).add_to(m)

        # 連線（顯示偏移方向）
        folium.PolyLine(
            [twd_pos, wgs_pos],
            color="gray", weight=1, opacity=0.5,
        ).add_to(m)

    # 圖例
    legend_html = f"""
    <div style="position: fixed; bottom: 30px; left: 30px; z-index: 1000;
                background: white; padding: 12px 16px; border-radius: 8px;
                box-shadow: 0 2px 6px rgba(0,0,0,0.3); font-size: 13px;">
        <b>CRS 座標比較</b><br>
        <span style="color: blue;">●</span> TWD67（當作 WGS84 繪製）<br>
        <span style="color: red;">●</span> WGS84（正確位置）<br>
        <span style="color: gray;">—</span> 偏移連線<br><br>
        <b>平均差距: {avg_dist:.0f} m</b>
    </div>
    """
    m.get_root().html.add_child(folium.Element(legend_html))

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    m.save(MAP_OUTPUT)
    print(f"地圖已儲存至: {MAP_OUTPUT}")

    # 5. 輸出 CSV
    fieldnames = results[0].keys()
    with open(CSV_OUTPUT, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)
    print(f"CSV 已儲存至: {CSV_OUTPUT}")

    # 6. 顯示差距最大的 5 個測站
    results.sort(key=lambda x: -x["差距(m)"])
    print(f"\n差距最大的 5 個測站:")
    print(f"{'測站':>8s}  {'縣市':>4s}  {'差距(m)':>10s}")
    print("-" * 30)
    for r in results[:5]:
        print(f"{r['測站名稱']:>8s}  {r['縣市']:>4s}  {r['差距(m)']:>10.1f}")

    print(f"\n結論: TWD67 座標若直接當 WGS84 使用，平均偏移約 {avg_dist:.0f} 公尺")
    print("這與集集地震文獻中 TWD67→TWD97 約 800m 的偏移量一致！")


if __name__ == "__main__":
    main()
