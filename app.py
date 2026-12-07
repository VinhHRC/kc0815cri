"""
app.py
Hệ thống Đánh giá Rủi ro Thủy lực An toàn Công trình Hạ du (RiverCRI)
Đề tài KHCN cấp Quốc gia KC08.15/21-30
Cơ quan chủ trì: Phòng TNTĐ Quốc gia về Động lực học Sông Biển (KLORCE)
Chủ nhiệm đề tài: TS. Hoàng Đức Vinh
"""

import os
import io
import json
import pandas as pd
import numpy as np
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import folium
from streamlit_folium import st_folium

from hydraulics_engine import (
    calc_weir_sluice,
    calc_bridge_scour,
    calc_revetment_bank,
    calc_pump_intake,
    evaluate_all_works,
    classify_cri,
)

# ================= CẤU HÌNH TRANG & CSS =================
st.set_page_config(
    page_title="RiverCRI — Đánh giá Rủi ro Công trình Hạ du (KC08.15/21-30)",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .main-header {
        background: linear-gradient(90deg, #0F4C81 0%, #176B87 100%);
        padding: 16px 24px;
        border-radius: 10px;
        color: white;
        margin-bottom: 16px;
    }
    .main-header h2 {
        margin: 0;
        font-size: 1.55rem;
        font-weight: 700;
        color: #FFFFFF;
    }
    .main-header p {
        margin: 4px 0 0 0;
        font-size: 0.92rem;
        color: #E0F2FE;
    }
    .kpi-card {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-left: 5px solid #0F4C81;
        border-radius: 8px;
        padding: 14px 16px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.05);
    }
    .kpi-title {
        font-size: 0.85rem;
        color: #64748B;
        font-weight: 600;
        text-transform: uppercase;
    }
    .kpi-value {
        font-size: 1.75rem;
        font-weight: 700;
        color: #0F172A;
        margin: 4px 0;
    }
    .kpi-sub {
        font-size: 0.8rem;
        color: #475569;
    }
    .status-badge {
        display: inline-block;
        padding: 4px 12px;
        border-radius: 999px;
        font-weight: 700;
        font-size: 0.85rem;
        color: white;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ================= NẠP DỮ LIỆU EXCEL =================
DATA_PATH = os.path.join("data", "RiverCRI_Database_QN_BD_Full.xlsx")


@st.cache_data
def load_database(file_path):
    df_master = pd.read_excel(file_path, sheet_name="Works_Master")
    df_weirs = pd.read_excel(file_path, sheet_name="Weirs_Sluices")
    df_bridges = pd.read_excel(file_path, sheet_name="Bridges_Scour")
    df_revs = pd.read_excel(file_path, sheet_name="Revetments_Banks")
    df_pumps = pd.read_excel(file_path, sheet_name="Pumps_Intakes")
    return df_master, df_weirs, df_bridges, df_revs, df_pumps


if not os.path.exists(DATA_PATH):
    st.error(f"Không tìm thấy tệp dữ liệu tại `{DATA_PATH}`. Vui lòng kiểm tra thư mục `data/`.")
    st.stop()

df_master_raw, df_weirs, df_bridges, df_revs, df_pumps = load_database(DATA_PATH)

# ================= BANNER TIÊU ĐỀ =================
import base64

def get_base64_image(image_path):
    if os.path.exists(image_path):
        with open(image_path, "rb") as img_file:
            return base64.b64encode(img_file.read()).decode()
    return ""

# ================= BANNER TIÊU ĐỀ =================
logo_b64 = get_base64_image(os.path.join("assets", "klorce.png"))
logo_html = (
    f'<img src="data:image/png;base64,{logo_b64}" '
    f'style="height:64px; background:white; padding:4px; border-radius:8px; margin-right:16px;">'
    if logo_b64
    else ""
)

st.markdown(
    f"""
    <div class="main-header" style="display:flex; align-items:center;">
        {logo_html}
        <div>
            <h2>🌊 RiverCRI — Hệ thống Đánh giá Rủi ro Thủy lực & An toàn Công trình Hạ du</h2>
            <p>Đề tài KHCN cấp Quốc gia KC08.15/21-30 | Phòng TNTĐ Quốc gia về Động lực học Sông Biển (KLORCE) — Chủ nhiệm: TS. Hoàng Đức Vinh</p>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ================= THANH ĐIỀU KHIỂN SIDEBAR =================
with st.sidebar:
    logo_path = os.path.join("assets", "klorce.png")
    if os.path.exists(logo_path):
        st.image(logo_path, width=140)
    else:
        st.image("https://img.icons8.com/fluency/96/dam.png", width=56)
    st.markdown("### 🎛️ Bộ lọc & Kịch bản Mô phỏng")

    prov_options = ["Tất cả"] + sorted(df_master_raw["province"].dropna().unique().tolist())
    sel_prov = st.selectbox("1. Chọn Tỉnh / Khu vực:", prov_options)

    if sel_prov != "Tất cả":
        sub_df_prov = df_master_raw[df_master_raw["province"] == sel_prov]
    else:
        sub_df_prov = df_master_raw

    basin_options = ["Tất cả"] + sorted(sub_df_prov["basin"].dropna().unique().tolist())
    sel_basin = st.selectbox("2. Chọn Lưu vực / Tiểu vùng:", basin_options)

    type_labels = {
        "Weir": "Đập dâng, đập tràn",
        "Sluice": "Cống điều tiết, đập ngăn mặn",
        "Bridge": "Cầu đường bộ & đường sắt",
        "Revetment": "Kè bảo vệ bờ & đê ven sông",
        "PumpStation": "Trạm bơm & cửa lấy nước",
    }
    sel_types = st.multiselect(
        "3. Nhóm công trình hạ du:",
        options=list(type_labels.keys()),
        default=list(type_labels.keys()),
        format_func=lambda x: type_labels.get(x, x),
    )

    risk_options = ["Cấp I - Rất cao", "Cấp II - Cao", "Cấp III - Trung bình", "An toàn"]
    sel_risks = st.multiselect(
        "4. Phân cấp rủi ro CRI:",
        options=risk_options,
        default=risk_options,
    )

    st.markdown("---")
    st.markdown("### 📉 Kịch bản Biến đổi Tương lai (What-if)")
    st.caption("Giả định mực nước hạ lưu hoặc đáy sông tiếp tục hạ thấp bổ sung (chuyển giao Nội dung 4):")
    extra_dHh = st.slider(
        "Hạ thấp mực nước bổ sung ΔHh (m):",
        min_value=-2.0,
        max_value=0.0,
        value=0.0,
        step=0.1,
    )
    extra_dZ = st.slider(
        "Xói sâu đáy sông bổ sung ΔZđáy (m):",
        min_value=-2.5,
        max_value=0.0,
        value=0.0,
        step=0.1,
    )

    with st.expander("⚖️ Tùy chỉnh Trọng số AHP (Chuyên gia)"):
        w1 = st.number_input("w1 - Thủy lực & Hạ thấp MN:", 0.0, 1.0, 0.30, 0.05)
        w2 = st.number_input("w2 - An toàn Kết cấu & Móng:", 0.0, 1.0, 0.35, 0.05)
        w3 = st.number_input("w3 - Năng lực Vận hành:", 0.0, 1.0, 0.20, 0.05)
        w4 = st.number_input("w4 - Kinh tế - Xã hội:", 0.0, 1.0, 0.15, 0.05)
        w_sum = w1 + w2 + w3 + w4
        if w_sum > 0:
            weights = (w1 / w_sum, w2 / w_sum, w3 / w_sum, w4 / w_sum)
        else:
            weights = (0.30, 0.35, 0.20, 0.15)
        st.caption(f"Trọng số chuẩn hóa: {weights[0]:.2f} / {weights[1]:.2f} / {weights[2]:.2f} / {weights[3]:.2f}")

# ================= TÍNH TOÁN TOÀN BỘ DỮ LIỆU =================
df_eval = evaluate_all_works(
    df_master_raw,
    df_weirs,
    df_bridges,
    df_revs,
    df_pumps,
    extra_dHh=extra_dHh,
    extra_dZ=extra_dZ,
    weights=weights,
)

# Áp dụng bộ lọc
df_filtered = df_eval.copy()
if sel_prov != "Tất cả":
    df_filtered = df_filtered[df_filtered["province"] == sel_prov]
if sel_basin != "Tất cả":
    df_filtered = df_filtered[df_filtered["basin"] == sel_basin]
if sel_types:
    df_filtered = df_filtered[df_filtered["work_type"].isin(sel_types)]
if sel_risks:
    df_filtered = df_filtered[df_filtered["risk_level_eff"].isin(sel_risks)]

# ================= 4 THẺ KPI TỔNG QUAN =================
c1, c2, c3, c4 = st.columns(4)
total_works = len(df_filtered)
cap1_count = int((df_filtered["risk_level_eff"] == "Cấp I - Rất cao").sum())
cap2_count = int((df_filtered["risk_level_eff"] == "Cấp II - Cao").sum())
mean_cri = round(df_filtered["CRI_eff"].mean(), 1) if total_works > 0 else 0.0
max_row = df_filtered.sort_values("CRI_eff", ascending=False).iloc[0] if total_works > 0 else None

with c1:
    st.markdown(
        f"""
        <div class="kpi-card" style="border-left-color: #0F4C81;">
            <div class="kpi-title">Tổng số công trình rà soát</div>
            <div class="kpi-value">{total_works}</div>
            <div class="kpi-sub">Phạm vi lọc hiện tại (Trên tổng {len(df_eval)} CT)</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with c2:
    st.markdown(
        f"""
        <div class="kpi-card" style="border-left-color: #DC2626;">
            <div class="kpi-title">Rủi ro Cấp I — Nguy cấp</div>
            <div class="kpi-value" style="color:#DC2626;">{cap1_count}</div>
            <div class="kpi-sub">Điểm CRI ≥ 75 (Ưu tiên xử lý khẩn cấp)</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with c3:
    st.markdown(
        f"""
        <div class="kpi-card" style="border-left-color: #EA580C;">
            <div class="kpi-title">Rủi ro Cấp II — Nguy hiểm</div>
            <div class="kpi-value" style="color:#EA580C;">{cap2_count}</div>
            <div class="kpi-sub">Điểm CRI từ 50 đến 74 (Cảnh báo đỏ)</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with c4:
    top_name = max_row["work_name"] if max_row is not None else "N/A"
    top_score = max_row["CRI_eff"] if max_row is not None else 0.0
    st.markdown(
        f"""
        <div class="kpi-card" style="border-left-color: #176B87;">
            <div class="kpi-title">Điểm CRI Cao nhất / Trung bình</div>
            <div class="kpi-value">{top_score} <span style="font-size:1rem;color:#64748B;">/ {mean_cri}</span></div>
            <div class="kpi-sub">Xung yếu nhất: <b>{top_name[:32]}</b></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown("<br>", unsafe_allow_html=True)

# ================= 4 TABS CHỨC NĂNG CHÍNH =================
tab1, tab2, tab3, tab4 = st.tabs(
    [
        "🗺️ 1. Bản đồ WebGIS & Phân bố Rủi ro",
        "🔬 2. Kiểm tra Thủy lực & Kết cấu",
        "📊 3. Phân cấp CRI & Xếp hạng Ưu tiên",
        "📦 4. Cơ sở Lý luận & Dữ liệu Biên (ND 4, 6, 7, 8)",
    ]
)

# ---------------------------------------------------------
# TAB 1: BẢN ĐỒ WEBGIS & BIỂU ĐỒ TỔNG QUAN
# ---------------------------------------------------------
with tab1:
    col_map, col_chart = st.columns([1.45, 1.0])

    with col_map:
        st.subheader("Bản đồ Không gian Rủi ro Công trình Hạ du")
        df_geo = df_filtered.dropna(subset=["lat", "lon"]).copy()
        st.caption(
            f"Hiển thị **{len(df_geo)}/{len(df_filtered)}** công trình đã có tọa độ chuẩn WGS84. "
            "Các công trình mới bổ sung từ Excel địa phương chưa có tọa độ có thể xem đầy đủ tại Tab 2 & Tab 3."
        )

        center_lat = df_geo["lat"].mean() if len(df_geo) > 0 else 14.35
        center_lon = df_geo["lon"].mean() if len(df_geo) > 0 else 108.95

        m = folium.Map(location=[center_lat, center_lon], zoom_start=8, tiles="CartoDB positron")
        folium.TileLayer(
            tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
            attr="Esri",
            name="Ảnh vệ tinh (Esri)",
            overlay=False,
            control=True,
        ).add_to(m)

        icon_map = {
            "Weir": "tint",
            "Sluice": "sliders",
            "Bridge": "road",
            "Revetment": "shield",
            "PumpStation": "cog",
        }

        for _, r in df_geo.iterrows():
            c_hex = r["color_hex"]
            popup_html = f"""
            <div style="font-family:Arial; width:270px; font-size:12px;">
                <h4 style="margin:0 0 6px 0; color:#0F4C81;">{r['work_name']}</h4>
                <b>Mã CT:</b> {r['work_id']} | <b>Tỉnh:</b> {r['province']}<br>
                <b>Lưu vực:</b> {r['basin']}<br>
                <b>Điểm CRI:</b> <span style="color:{c_hex}; font-weight:bold; font-size:14px;">{r['CRI_eff']}</span> ({r['risk_level_eff']})<br>
                <b>Hạ thấp MN / Đáy:</b> {r['delta_Hh_sim']} m / {r['delta_Zbed_sim']} m<br>
                <b>Hiện trạng:</b> {r['damage_desc']}<br>
                <b>Ưu tiên:</b> {r['priority_phase']}
            </div>
            """
            folium.CircleMarker(
                location=[r["lat"], r["lon"]],
                radius=9 if r["CRI_eff"] >= 75 else 7,
                color="#1E293B",
                weight=1.5,
                fill=True,
                fill_color=c_hex,
                fill_opacity=0.9,
                popup=folium.Popup(popup_html, max_width=300),
                tooltip=f"{r['work_name']} (CRI: {r['CRI_eff']})",
            ).add_to(m)

        folium.LayerControl().add_to(m)
        st_folium(m, width=None, height=490, returned_objects=[])

    with col_chart:
        st.subheader("Cơ cấu Cấp độ Rủi ro theo Lưu vực & Loại hình")
        if len(df_filtered) > 0:
            fig_sun = px.sunburst(
                df_filtered,
                path=["province", "work_type", "risk_level_eff"],
                color="risk_level_eff",
                color_discrete_map={
                    "Cấp I - Rất cao": "#DC2626",
                    "Cấp II - Cao": "#EA580C",
                    "Cấp III - Trung bình": "#CA8A04",
                    "An toàn": "#16A34A",
                },
                title="Phân tầng Rủi ro theo Tỉnh → Loại công trình → Cấp CRI",
            )
            fig_sun.update_layout(margin=dict(t=40, l=10, r=10, b=10), height=260)
            st.plotly_chart(fig_sun, use_container_width=True)

            top10 = df_filtered.sort_values("CRI_eff", ascending=False).head(10)
            fig_bar = px.bar(
                top10[::-1],
                x="CRI_eff",
                y="work_name",
                orientation="h",
                color="risk_level_eff",
                color_discrete_map={
                    "Cấp I - Rất cao": "#DC2626",
                    "Cấp II - Cao": "#EA580C",
                    "Cấp III - Trung bình": "#CA8A04",
                    "An toàn": "#16A34A",
                },
                text="CRI_eff",
                title="Top 10 Công trình Xung yếu nhất (Điểm CRI cao nhất)",
                labels={"CRI_eff": "Điểm CRI (0-100)", "work_name": ""},
            )
            fig_bar.update_layout(showlegend=False, margin=dict(t=40, l=10, r=20, b=10), height=260)
            st.plotly_chart(fig_bar, use_container_width=True)
        else:
            st.info("Không có công trình nào khớp với điều kiện lọc.")

# ---------------------------------------------------------
# TAB 2: KIỂM ĐỊNH THỦY LỰC & KẾT CẤU TỪNG CÔNG TRÌNH
# ---------------------------------------------------------
with tab2:
    if len(df_filtered) == 0:
        st.warning("Vui lòng nới rộng bộ lọc ở thanh bên trái để chọn công trình.")
    else:
        # Ưu tiên hiển thị các công trình có thông số kiểm định chi tiết lên đầu danh sách chọn
        df_sorted_sel = df_filtered.sort_values(by=["CRI_eff", "work_id"], ascending=[False, True])
        work_options = df_sorted_sel["work_id"].tolist()
        work_label_map = {
            r["work_id"]: f"[{r['work_id']}] {r['work_name']} — {r['province']} (CRI: {r['CRI_eff']})"
            for _, r in df_sorted_sel.iterrows()
        }

        sel_wid = st.selectbox(
            "🔍 Chọn công trình cần chẩn đoán thủy lực – kết cấu chi tiết:",
            options=work_options,
            format_func=lambda x: work_label_map.get(x, x),
        )

        w_row = df_sorted_sel[df_sorted_sel["work_id"] == sel_wid].iloc[0]
        wtype = w_row["work_type"]

        st.markdown("---")
        col_info, col_phys, col_rec = st.columns([1.0, 1.35, 1.0])

        with col_info:
            st.markdown(f"#### 📋 Hồ sơ Kỹ thuật: {w_row['work_name']}")
            st.markdown(
                f'<span class="status-badge" style="background-color:{w_row["color_hex"]};">'
                f'{w_row["risk_level_eff"]} — CRI: {w_row["CRI_eff"]} / 100</span>',
                unsafe_allow_html=True,
            )
            st.markdown(
                f"""
                - **Mã định danh:** `{w_row['work_id']}`
                - **Tỉnh / Lưu vực:** {w_row['province']} — {w_row['basin']}
                - **Sông / Vị trí:** {w_row['river_name']} ({w_row['location_admin']})
                - **Đơn vị quản lý:** {w_row['manager']}
                - **Năm XD / Sửa chữa gần nhất:** {w_row['build_year']} / {w_row['repair_year'] if pd.notna(w_row.get('repair_year')) else 'Chưa ghi nhận'}
                - **Diện tích tưới TK / TT:** {w_row['F_tuoi_tk_ha']} / {w_row['F_tuoi_tt_ha']} ha
                - **Hạ thấp MN kịch bản:** `{w_row['delta_Hh_sim']} m` | **Xói đáy:** `{w_row['delta_Zbed_sim']} m`
                """
            )

            # Biểu đồ Radar 4 thành phần chỉ số CRI
            categories = ["Thủy lực (I_TL)", "Kết cấu (I_KC)", "Vận hành (I_VH)", "KT-XH (I_KTXH)"]
            vals_radar = [w_row["I_TL_eff"], w_row["I_KC_eff"], w_row["I_VH_eff"], w_row["I_KTXH_eff"]]
            fig_radar = go.Figure(
                data=go.Scatterpolar(
                    r=vals_radar + [vals_radar[0]],
                    theta=categories + [categories[0]],
                    fill="toself",
                    line_color=w_row["color_hex"],
                )
            )
            fig_radar.update_layout(
                polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
                showlegend=False,
                title="Cấu trúc 4 Trụ cột Rủi ro CRI",
                height=280,
                margin=dict(t=40, b=20, l=30, r=30),
            )
            st.plotly_chart(fig_radar, use_container_width=True)

        with col_phys:
            st.markdown("#### ⚙️ Kết quả Kiểm định Thủy lực")

            if wtype in ("Weir", "Sluice"):
                sub_w = df_weirs[df_weirs["work_id"] == sel_wid]
                if len(sub_w) > 0:
                    res = calc_weir_sluice(sub_w.iloc[0].to_dict(), extra_dHh=extra_dHh, extra_dZ=extra_dZ)
                    st.info(f"**Trạng thái nối tiếp:** {res['jump_state']}")
                    m1, m2, m3 = st.columns(3)
                    m1.metric("Hệ số ngập σj = hh/h''", f"{res['sigma_j']}", delta=f"{round(res['sigma_j']-1.08, 2)} so TK", delta_color="inverse")
                    m2.metric("Lưu tốc co hẹp vc", f"{res['vc']} m/s", f"Fr1 = {res['Fr1']}")
                    m3.metric("Hố xói sau sân ds", f"{res['dz_scour']} m", f"Chân khay hck = {res['h_cutoff']} m")

                    # Biểu đồ so sánh h'' (yêu cầu) vs hh (thực tế) và chiều sâu hố xói vs chân khay
                    fig_w = go.Figure()
                    fig_w.add_trace(
                        go.Bar(
                            x=["Độ sâu liên hiệp h'' (Yêu cầu)", "Độ sâu hạ lưu hh (Thực tế)", "Hố xói sau sân ds", "Chiều sâu chân khay hck"],
                            y=[res["h2_conj"], res["hh"], res["dz_scour"], res["h_cutoff"]],
                            marker_color=["#0F4C81", "#EA580C" if res["hh"] < res["h2_conj"] else "#16A34A", "#DC2626", "#475569"],
                            text=[f"{res['h2_conj']} m", f"{res['hh']} m", f"{res['dz_scour']} m", f"{res['h_cutoff']} m"],
                            textposition="outside",
                        )
                    )
                    fig_w.update_layout(
                        title="Đối sánh Độ sâu Nước nhảy & Hố xói sau Bể tiêu năng",
                        yaxis_title="Chiều sâu (m)",
                        height=330,
                        margin=dict(t=45, b=20),
                    )
                    st.plotly_chart(fig_w, use_container_width=True)
                else:
                    st.warning("Chưa có thông số kích thước bể tiêu năng chi tiết cho công trình này.")

            elif wtype == "Bridge":
                sub_b = df_bridges[df_bridges["work_id"] == sel_wid]
                if len(sub_b) > 0:
                    res = calc_bridge_scour(sub_b.iloc[0].to_dict(), extra_dHh=extra_dHh, extra_dZ=extra_dZ)
                    st.error(f"**Đánh giá kết cấu móng:** {res['bridge_state']}")
                    m1, m2, m3 = st.columns(3)
                    m1.metric("Tổng chiều sâu xói ΔZtổng", f"{res['dZ_total']} m", f"Xói chung {res['dZ_ch']} m")
                    m2.metric("Lộ thân cọc / Mất ngàm", f"{res['L_exposed_pile']} m", f"-{res['pct_embed_loss']}% chiều dài cọc")
                    m3.metric("Hệ số an toàn tải đứng FSv", f"{res['FSv_sim']}", f"Mô men uốn x{res['moment_mult']} lần")

                    fig_b = go.Figure()
                    fig_b.add_trace(
                        go.Bar(
                            name="Chiều dài cọc còn ngàm (Le)",
                            x=["Trạng thái Móng cọc"],
                            y=[res["L_embed_rem"]],
                            marker_color="#16A34A",
                            text=[f"Ngàm đất: {res['L_embed_rem']} m"],
                        )
                    )
                    fig_b.add_trace(
                        go.Bar(
                            name="Đoạn cọc bị xói lộ trơ (ΔZlộ)",
                            x=["Trạng thái Móng cọc"],
                            y=[res["L_exposed_pile"]],
                            marker_color="#DC2626",
                            text=[f"Lộ trơ: {res['L_exposed_pile']} m"],
                        )
                    )
                    fig_b.update_layout(
                        barmode="stack",
                        title="Tỷ lệ Ngàm đất vs. Lộ trơ của Cọc móng Trụ cầu",
                        yaxis_title="Chiều dài cọc (m)",
                        height=330,
                        margin=dict(t=45, b=20),
                    )
                    st.plotly_chart(fig_b, use_container_width=True)

            elif wtype == "Revetment":
                sub_r = df_revs[df_revs["work_id"] == sel_wid]
                if len(sub_r) > 0:
                    res = calc_revetment_bank(sub_r.iloc[0].to_dict(), extra_dHh=extra_dHh, extra_dZ=extra_dZ)
                    st.error(f"**Cơ chế mất ổn định:** {res['rev_state']}")
                    m1, m2, m3 = st.columns(3)
                    m1.metric("Hệ số ổn định trượt Kot", f"{res['Kot_sim']}", "Ngưỡng an toàn ≥ 1.25")
                    m2.metric("Gradien thấm ngược i", f"{res['i_seep']}", f"Giới hạn icr = {res['i_cr']}")
                    m3.metric("Lộ dưới đáy chân khay", f"{res['below_toe_bot']} m", f"Tốc độ rút {res['v_draw_sim']} m/ngày")

                    fig_r = go.Figure()
                    fig_r.add_trace(
                        go.Bar(
                            x=["Kot (Ổn định trượt)", "K_piping (Chống xói ngầm)", "Gradien thấm ngược i"],
                            y=[res["Kot_sim"], res["K_piping"], res["i_seep"]],
                            marker_color=["#DC2626" if res["Kot_sim"] < 1.0 else "#EA580C", "#0F4C81", "#CA8A04"],
                            text=[res["Kot_sim"], res["K_piping"], res["i_seep"]],
                            textposition="outside",
                        )
                    )
                    fig_r.add_hline(y=1.0, line_dash="dash", line_color="red", annotation_text="Ngưỡng phá hoại (1.0)")
                    fig_r.update_layout(title="Chỉ số Ổn định Trượt mái & Thấm ngược Kè bờ", height=330, margin=dict(t=45, b=20))
                    st.plotly_chart(fig_r, use_container_width=True)

            elif wtype == "PumpStation":
                sub_p = df_pumps[df_pumps["work_id"] == sel_wid]
                if len(sub_p) > 0:
                    res = calc_pump_intake(sub_p.iloc[0].to_dict(), extra_dHh=extra_dHh, extra_dZ=extra_dZ)
                    st.warning(f"**Trạng thái thủy lực hút:** {res['pump_state']}")
                    m1, m2, m3 = st.columns(3)
                    m1.metric("Chiều cao hút thực tế Hs", f"{res['Hs_sim']} m", "Giới hạn bơm ly tâm ≤ 6.0 m")
                    m2.metric("Dự trữ chống xâm thực NPSHa", f"{res['NPSHa_sim']} m", f"Yêu cầu NPSHr = {res['NPSHr']} m")
                    m3.metric("Độ ngập miệng ống hút S", f"{res['S_submerge']} m", f"Độ mặn {res['S_sal']} mg/l")

                    fig_p = go.Figure()
                    fig_p.add_trace(
                        go.Bar(
                            x=["NPSHa (Khả dụng)", "NPSHr + 0.5m (Yêu cầu)", "Chiều cao hút Hs (m)"],
                            y=[res["NPSHa_sim"], res["NPSHr"] + 0.5, res["Hs_sim"]],
                            marker_color=["#16A34A" if res["NPSHa_sim"] >= res["NPSHr"] + 0.5 else "#DC2626", "#0F4C81", "#EA580C"],
                            text=[f"{res['NPSHa_sim']} m", f"{round(res['NPSHr']+0.5,2)} m", f"{res['Hs_sim']} m"],
                            textposition="outside",
                        )
                    )
                    fig_p.update_layout(title="Kiểm định Điều kiện Chống Xâm thực Khí (Cavitation)", height=330, margin=dict(t=45, b=20))
                    st.plotly_chart(fig_p, use_container_width=True)

        with col_rec:
            st.markdown("#### 🛠️ Hiện trạng & Định hướng Giải pháp")
            st.warning(f"**Mô tả hư hỏng / nguy cơ:**\n\n{w_row['damage_desc']}")
            st.success(f"**Phân kỳ ưu tiên đầu tư:** {w_row['priority_phase']}")

            if wtype in ("Weir", "Sluice"):
                st.markdown(
                    """
                    **Định hướng giải pháp (Chuyển giao ND 6 & ND 7):**
                    1. Xây dựng **đập phụ / ngưỡng dâng nước hạ lưu** cách sân sau 25–40 m để tạo bể tiêu năng đa cấp, thu hồi hệ số ngập $\sigma_j \ge 1,08$.
                    2. Bổ sung hàng **mố nhám chữ T / răng cưa** trong bể tiêu năng hiện hữu để giảm lưu tốc đáy sau sân xuống $< 2,2\\text{ m/s}$.
                    3. Đóng tường cừ bản chống xói ngầm cuối sân tiêu năng.
                    """
                )
            elif wtype == "Bridge":
                st.markdown(
                    """
                    **Định hướng giải pháp (Chuyển giao ND 7):**
                    1. Đóng **vòng vây cừ bản thép** bao quanh bệ cọc, bơm bê tông dưới nước lấp đầy hàm ếch và tăng độ cứng ngang.
                    2. Xây dựng **ngưỡng chỉnh trị giữ đáy (bed-sill)** ở hạ lưu cầu 40–60 m để bồi trả cao trình đáy sông.
                    """
                )
            elif wtype == "Revetment":
                st.markdown(
                    """
                    **Định hướng giải pháp (Chuyển giao ND 7):**
                    1. **Hạ sâu chân khay** bằng tường cừ bản BTCT dự ứng lực (SW) sâu 4–6 m vượt qua hố xói dự báo.
                    2. Bố trí **thảm bê tông tự chèn liên kết mềm** hộ chân rộng 8–12 m và lắp **van thoát nước giảm áp một chiều** đặt thấp.
                    """
                )
            else:
                st.markdown(
                    """
                    **Định hướng giải pháp (Chuyển giao ND 8):**
                    1. Hạ thấp cao trình đáy bể hút thêm 1,2–2,0 m hoặc chuyển đổi sang **máy bơm chìm trục đứng/ngang** đặt ngập sâu.
                    2. Cập nhật ngưỡng mực nước bể hút vào **Quy trình vận hành liên hồ chứa thời gian thực** để kích hoạt xả bù mùa kiệt.
                    """
                )

            img_name = str(w_row.get("image_file") or "").strip()
            img_full = os.path.join("assets", "images", img_name) if img_name else ""
            if img_full and os.path.exists(img_full):
                st.image(img_full, caption=f"Ảnh khảo sát thực địa: {w_row['work_name']}", use_container_width=True)
            else:
                st.caption("📷 *Chưa gắn ảnh thực địa trong thư mục `assets/images/` cho mã công trình này.*")

# ---------------------------------------------------------
# TAB 3: MA TRẬN PHÂN CẤP CRI & XẾP HẠNG ƯU TIÊN
# ---------------------------------------------------------
with tab3:
    st.subheader("Bảng Xếp hạng Rủi ro Tổng hợp (CRI) & Lộ trình Ưu tiên Đầu tư")

    disp_cols = [
        "work_id",
        "work_name",
        "province",
        "basin",
        "work_type",
        "F_tuoi_tk_ha",
        "delta_Hh_sim",
        "delta_Zbed_sim",
        "I_TL_eff",
        "I_KC_eff",
        "I_VH_eff",
        "I_KTXH_eff",
        "CRI_eff",
        "risk_level_eff",
        "priority_phase",
        "damage_desc",
    ]
    df_table = df_filtered[disp_cols].sort_values("CRI_eff", ascending=False).reset_index(drop=True)
    df_table.index += 1

    st.dataframe(
        df_table.rename(
            columns={
                "work_id": "Mã CT",
                "work_name": "Tên công trình",
                "province": "Tỉnh",
                "basin": "Lưu vực",
                "work_type": "Loại hình",
                "F_tuoi_tk_ha": "F tưới TK (ha)",
                "delta_Hh_sim": "ΔHh (m)",
                "delta_Zbed_sim": "ΔZđáy (m)",
                "I_TL_eff": "I_TL",
                "I_KC_eff": "I_KC",
                "I_VH_eff": "I_VH",
                "I_KTXH_eff": "I_KTXH",
                "CRI_eff": "Điểm CRI",
                "risk_level_eff": "Phân cấp rủi ro",
                "priority_phase": "Phân kỳ ưu tiên",
                "damage_desc": "Vấn đề kỹ thuật cốt lõi",
            }
        ),
        use_container_width=True,
        height=460,
    )

    # Nút xuất Excel kết quả đánh giá
    out_buf = io.BytesIO()
    with pd.ExcelWriter(out_buf, engine="openpyxl") as writer:
        df_table.to_excel(writer, sheet_name="Ket_qua_Xep_hang_CRI", index_label="STT")
    st.download_button(
        label="📥 Tải xuống Bảng Xếp hạng CRI & Danh mục Ưu tiên (.xlsx)",
        data=out_buf.getvalue(),
        file_name="RiverCRI_Ket_qua_Phan_cap_Rui_ro.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

# ---------------------------------------------------------
# TAB 4: CƠ SỞ LÝ LUẬN & DỮ LIỆU BIÊN
# ---------------------------------------------------------
with tab4:
    st.subheader("Cơ sở Phương pháp luận & Cổng Chuyển giao Dữ liệu Biên (Nội dung 4, 6, 7, 8)")
    c_left, c_right = st.columns([1.2, 1.0])

    with c_left:
        st.markdown(
            """
            #### 1. Công thức Tổng hợp Chỉ số Rủi ro Mất an toàn Công trình (CRI)
            Chỉ số rủi ro tổng hợp **CRI** (thang điểm 0–100) tích hợp 04 nhóm nhân tố động lực học theo phương pháp phân tích thứ bậc đa tiêu chí (AHP):
            $$CRI = w_1 \cdot I_{TL} + w_2 \cdot I_{KC} + w_3 \cdot I_{VH} + w_4 \cdot I_{KT\text{-}XH}$$
            - **$I_{TL}$ ($w_1 = 0,30$):** Cường độ biến đổi thủy lực và hạ thấp mực nước ($\Delta H_h, \Delta Z_{\text{đáy}}, \sigma_j$).
            - **$I_{KC}$ ($w_2 = 0,35$):** Mức độ suy giảm an toàn kết cấu và nền móng ($d_s/h_{ck}, \Delta L_{\text{ngàm}}/L_0, K_{ot}, K_{\text{piping}}$).
            - **$I_{VH}$ ($w_3 = 0,20$):** Suy giảm năng lực vận hành, treo ống hút, xâm thực khí ($NPSH_a$) và nhiễm mặn.
            - **$I_{KT\text{-}XH}$ ($w_4 = 0,15$):** Cấp công trình, quy mô diện tích tưới/cấp nước sinh hoạt và mức độ uy hiếp dân sinh.

            #### 2. Thang Phân cấp Rủi ro Chuẩn hóa (Bảng 5.1 — Chuyên đề 3.4)
            - 🔴 **Cấp I — Rủi ro Rất cao ($CRI = 75 \div 100$):** Nguy cấp / Khẩn cấp (Ưu tiên xử lý 2026–2027 & Thí nghiệm mô hình vật lý).
            - 🟠 **Cấp II — Rủi ro Cao ($CRI = 50 \div 74$):** Nguy hiểm / Cảnh báo đỏ (Ưu tiên cải tạo nâng cấp 2027–2029).
            - 🟡 **Cấp III — Rủi ro Trung bình ($CRI = 25 \div 49$):** Tiềm ẩn / Cần cải tạo thích ứng (Giai đoạn 2028–2030).
            - 🟢 **Mức An toàn ($CRI < 25$):** Công trình làm việc trong giới hạn thiết kế cho phép.
            """
        )

    with c_right:
        st.markdown("#### 3. Cổng Xuất Dữ liệu Biên Chuyển giao Nội dung 4, 6, 7, 8")
        st.info(
            "Gói dữ liệu JSON chuẩn hóa bao gồm thông số biên thủy lực hiện trạng, kịch bản mô phỏng hiện tại "
            "và danh sách công trình Cấp I làm đầu vào trực tiếp cho:\n"
            "- **Nội dung 5:** Dự báo xu thế hạ thấp mực nước.\n"
            "- **Nội dung 6:** Thiết kế mô hình vật lý 1:100 đoạn sông 3 km đập Bảy Yển.\n"
            "- **Nội dung 7 & 8:** Thiết kế giải pháp công trình và phi công trình."
        )

        cap1_df = df_eval[df_eval["CRI_eff"] >= 75][
            ["work_id", "work_name", "province", "basin", "work_type", "delta_Hh_sim", "delta_Zbed_sim", "CRI_eff", "priority_phase"]
        ]
        boundary_payload = {
            "project": "KC08.15/21-30",
            "module": "Chuyen_de_3.4_RiverCRI",
            "scenario": {"extra_dHh_m": extra_dHh, "extra_dZ_m": extra_dZ},
            "weights_AHP": {"w1": weights[0], "w2": weights[1], "w3": weights[2], "w4": weights[3]},
            "total_works_evaluated": int(len(df_eval)),
            "critical_cap1_count": int(len(cap1_df)),
            "critical_works_list": cap1_df.to_dict(orient="records"),
        }

        st.download_button(
            label="📤 Xuất Gói Dữ liệu Biên Kỹ thuật (.json)",
            data=json.dumps(boundary_payload, ensure_ascii=False, indent=2),
            file_name="KC0815_RiverCRI_Boundary_Data.json",
            mime="application/json",
        )
