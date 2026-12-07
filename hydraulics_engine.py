"""
hydraulics_engine.py
Lõi tính toán Thủy lực - Địa kỹ thuật & Chỉ số Rủi ro Tổng hợp (CRI)
Đề tài KHCN cấp Quốc gia KC08.15/21-30 — Chuyên đề Nội dung 3.4
Cơ quan chủ trì: Phòng TNTĐ Quốc gia về Động lực học Sông Biển (KLORCE)
"""

import math
import numpy as np
import pandas as pd

G = 9.81


def clamp(val, low=0.0, high=100.0):
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return 0.0
    return max(low, min(high, float(val)))


def piecewise_score(val, breakpoints):
    """
    Quy đổi giá trị vật lý sang thang điểm 0-100 theo ma trận Bảng 5.1 Báo cáo 3.4.
    breakpoints: list of (value, score) sorted by value ascending.
    """
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return 50.0
    if val <= breakpoints[0][0]:
        return float(breakpoints[0][1])
    if val >= breakpoints[-1][0]:
        return float(breakpoints[-1][1])
    for i in range(len(breakpoints) - 1):
        x0, y0 = breakpoints[i]
        x1, y1 = breakpoints[i + 1]
        if x0 <= val <= x1:
            if x1 == x0:
                return float(y1)
            return round(y0 + (val - x0) / (x1 - x0) * (y1 - y0), 1)
    return 50.0


def classify_cri(cri_score):
    if cri_score >= 75.0:
        return "Cấp I - Rất cao", "#DC2626", "Nguy cấp / Khẩn cấp"
    elif cri_score >= 50.0:
        return "Cấp II - Cao", "#EA580C", "Nguy hiểm / Cảnh báo đỏ"
    elif cri_score >= 25.0:
        return "Cấp III - Trung bình", "#CA8A04", "Tiềm ẩn / Cần cải tạo thích ứng"
    else:
        return "An toàn", "#16A34A", "Chấp nhận được"


def calc_weir_sluice(row, extra_dHh=0.0, extra_dZ=0.0):
    """
    Tính toán nối tiếp tiêu năng hạ lưu đập dâng / cống điều tiết (Công thức 1.1 - 1.3).
    extra_dHh <= 0: mức độ hạ thấp mực nước bổ sung (m)
    extra_dZ <= 0: mức độ xói sâu đáy sông bổ sung (m)
    """
    B = float(row.get("B_total_m") or 50.0)
    B = max(B, 1.0)
    Z_crest = float(row.get("Z_crest_m") or 10.0)
    Z_basin = float(row.get("Z_basin_m") or (Z_crest - 3.0))
    L_basin = float(row.get("L_basin_m") or 12.0)
    h_cutoff = float(row.get("h_cutoff_m") or 2.0)
    Q_des = float(row.get("Q_design_m3s") or (B * 6.0))
    Z_tl = float(row.get("Z_tl_design_m") or (Z_crest + 1.5))
    Z_hl_0 = float(row.get("Z_hl_design_m") or (Z_crest - 1.5))
    Z_hl_ht = float(row.get("Z_hl_current_m") or (Z_hl_0 - 1.2))
    d50 = float(row.get("d50_bed_mm") or 1.0)
    d50 = max(d50, 0.1)
    phi = float(row.get("phi_vel") or 0.90)

    # Kịch bản mô phỏng
    Z_hl_sim = Z_hl_ht + extra_dHh  # extra_dHh is negative
    Z_bed_sim = Z_basin + extra_dZ  # extra_dZ is negative

    q = Q_des / B
    T0 = max(0.5, Z_tl - Z_basin)
    dZ_head = max(0.2, Z_tl - Z_hl_sim)

    # Lưu tốc co hẹp vc, độ sâu co hẹp hc, số Froude Fr1 (Công thức 1.1)
    vc = phi * math.sqrt(2.0 * G * T0)
    hc = max(0.05, q / max(vc, 0.1))
    Fr1 = vc / math.sqrt(G * hc)

    # Độ sâu liên hiệp thứ 2 h'' (Công thức 1.2 - Belanger)
    h2_conj = (hc / 2.0) * (math.sqrt(1.0 + 8.0 * Fr1 ** 2) - 1.0)

    # Độ sâu nước hạ lưu thực tế hh & Hệ số ngập sigma_j
    hh = max(0.05, Z_hl_sim - Z_basin)
    sigma_j = hh / max(h2_conj, 0.05)

    # Chiều dài nước nhảy Lj
    Lj = 6.0 * (h2_conj - hc)

    # Chiều sâu hố xói cục bộ sau sân ds (Công thức 1.3 - Veronese-Schoklitsch)
    Kx = 1.60
    ds_total = Kx * (q ** 0.60) * (dZ_head ** 0.22) / (d50 ** 0.20)
    dz_scour = max(0.2, ds_total - hh + abs(extra_dZ))

    # Phân loại trạng thái nối tiếp thủy lực (4 pha trong Mục 3.1.1)
    if sigma_j >= 1.05:
        jump_state = "Nước nhảy ngập trong bể (An toàn thiết kế)"
    elif sigma_j >= 0.95:
        jump_state = "Nước nhảy dịch chuyển ra sát ngưỡng cuối bể"
    elif sigma_j >= 0.80:
        jump_state = "Nước nhảy thứ cấp qua tường tiêu năng"
    elif sigma_j >= 0.65:
        jump_state = "Nước nhảy phóng xa hoàn toàn khỏi bể tiêu năng"
    else:
        jump_state = "Dòng chảy xiết kéo dài siêu tới hạn (Nguy cấp)"

    # Tính điểm thành phần động I_TL và I_KC theo ma trận Bảng 5.1
    dHh_abs = abs(Z_hl_sim - Z_hl_0)
    s_dHh = piecewise_score(dHh_abs, [(0.0, 10), (0.5, 35), (1.0, 62), (1.5, 82), (2.2, 98)])
    # sigma_j càng nhỏ rủi ro càng cao -> đảo trục bằng (1.2 - sigma_j)
    s_sigma = piecewise_score(1.20 - sigma_j, [(0.05, 10), (0.15, 35), (0.25, 60), (0.40, 82), (0.60, 98)])
    I_TL_new = round(0.45 * s_dHh + 0.55 * s_sigma, 1)

    s_ds = piecewise_score(dz_scour, [(0.8, 12), (1.5, 38), (2.5, 65), (3.5, 82), (5.0, 98)])
    ratio_ck = dz_scour / max(h_cutoff, 0.5)
    s_ck = piecewise_score(ratio_ck, [(0.5, 15), (1.0, 45), (1.5, 72), (2.0, 88), (2.8, 98)])
    I_KC_new = round(0.50 * s_ds + 0.50 * s_ck, 1)

    return {
        "q_unit": round(q, 2),
        "dZ_head": round(dZ_head, 2),
        "vc": round(vc, 2),
        "hc": round(hc, 2),
        "Fr1": round(Fr1, 2),
        "h2_conj": round(h2_conj, 2),
        "hh": round(hh, 2),
        "sigma_j": round(sigma_j, 2),
        "Lj": round(Lj, 1),
        "L_basin": round(L_basin, 1),
        "dz_scour": round(dz_scour, 2),
        "h_cutoff": round(h_cutoff, 2),
        "jump_state": jump_state,
        "I_TL_sim": I_TL_new,
        "I_KC_sim": I_KC_new,
    }


def calc_bridge_scour(row, extra_dHh=0.0, extra_dZ=0.0):
    """
    Tính toán xói tổng hợp và ổn định móng cọc cầu vượt sông (Công thức 1.4, 1.5, 3.1).
    """
    b_pier = float(row.get("b_pier_m") or 1.8)
    B_cap = float(row.get("B_cap_m") or 6.8)
    Z_cap_top = float(row.get("Z_cap_top_m") or 4.0)
    Z_cap_bot = float(row.get("Z_cap_bot_m") or 2.6)
    L_pile_0 = float(row.get("L_pile_0_m") or 16.0)
    Z_bed_0 = float(row.get("Z_bed_design_m") or 4.5)
    Z_bed_ht = float(row.get("Z_bed_current_m") or 2.5)
    h_sc_0 = float(row.get("h_sc_local_m") or 1.3)
    FSv_0 = float(row.get("FSv_design") or 2.40)

    Z_bed_sim = Z_bed_ht + extra_dZ  # extra_dZ <= 0
    dZ_ch = max(0.0, Z_bed_0 - Z_bed_sim)

    # Nếu bệ cọc lộ trơ -> bề rộng cản nước hữu hiệu b* tăng -> khuếch đại xói cục bộ h_sc
    cap_exposed = max(0.0, Z_cap_top - Z_bed_sim)
    if cap_exposed > 0:
        b_eff_ratio = min(3.8, 1.0 + 1.8 * (cap_exposed / max(Z_cap_top - Z_cap_bot, 0.5)))
        h_sc_sim = h_sc_0 * (b_eff_ratio ** 0.45)
    else:
        b_eff_ratio = 1.0
        h_sc_sim = h_sc_0

    dZ_total = dZ_ch + h_sc_sim
    L_exposed_pile = max(0.0, Z_cap_bot - (Z_bed_sim - h_sc_sim))
    L_embed_rem = max(1.0, L_pile_0 - L_exposed_pile)
    pct_embed_loss = min(100.0, (L_exposed_pile / max(L_pile_0, 1.0)) * 100.0)

    # Suy giảm sức chịu tải dọc trục Qu và hệ số an toàn FSv (Công thức 3.1)
    qu_loss_pct = min(75.0, pct_embed_loss * 1.35)
    FSv_sim = max(0.65, FSv_0 * (1.0 - qu_loss_pct / 100.0))

    # Hệ số gia tăng mô men uốn ngang Mmax / M0 (lf = L_exposed_pile + z0, z0=2.0m)
    lf_0 = 2.0
    lf_sim = L_exposed_pile + 2.0
    moment_mult = lf_sim / lf_0

    if L_exposed_pile > 1.5 or pct_embed_loss > 25.0 or FSv_sim < 1.40:
        bridge_state = "Nguy cấp (Cấp I) - Lộ thân cọc móng & Mất >25% chiều sâu ngàm"
    elif L_exposed_pile > 0.3 or pct_embed_loss > 15.0 or FSv_sim < 1.80:
        bridge_state = "Nguy hiểm (Cấp II) - Lộ toàn bộ bệ cọc & Đỉnh cọc móng"
    elif cap_exposed > 0:
        bridge_state = "Cảnh báo (Cấp III) - Lộ thân bệ cọc trong dòng chảy"
    else:
        bridge_state = "An toàn - Bệ cọc vẫn nằm dưới đáy sông"

    I_TL_new = piecewise_score(dZ_ch, [(0.5, 15), (1.2, 42), (2.0, 68), (2.8, 86), (3.8, 98)])
    I_KC_new = piecewise_score(pct_embed_loss, [(3.0, 12), (10.0, 40), (18.0, 66), (26.0, 85), (38.0, 98)])

    return {
        "dZ_ch": round(dZ_ch, 2),
        "h_sc_sim": round(h_sc_sim, 2),
        "dZ_total": round(dZ_total, 2),
        "cap_exposed": round(cap_exposed, 2),
        "L_exposed_pile": round(L_exposed_pile, 2),
        "L_embed_rem": round(L_embed_rem, 2),
        "pct_embed_loss": round(pct_embed_loss, 1),
        "FSv_sim": round(FSv_sim, 2),
        "moment_mult": round(moment_mult, 2),
        "b_eff_ratio": round(b_eff_ratio, 2),
        "bridge_state": bridge_state,
        "I_TL_sim": round(I_TL_new, 1),
        "I_KC_sim": round(I_KC_new, 1),
    }


def calc_revetment_bank(row, extra_dHh=0.0, extra_dZ=0.0):
    """
    Tính toán ổn định trượt mái bờ kè và áp lực thấm ngược khi rút nước (Công thức 1.6).
    """
    Z_toe_top = float(row.get("Z_toe_top_m") or 3.0)
    Z_toe_bot = float(row.get("Z_toe_bot_m") or 2.4)
    H_low_0 = float(row.get("H_low_design_m") or 3.5)
    H_low_ht = float(row.get("H_low_current_m") or 2.0)
    v_draw = float(row.get("v_drawdown_mday") or 2.8)
    i_cr = float(row.get("i_critical") or 0.90)
    Kot_0 = float(row.get("Kot_design") or 1.32)
    Kot_ht = float(row.get("Kot_current") or 0.96)

    H_low_sim = H_low_ht + extra_dHh
    toe_exposed = max(0.0, Z_toe_top - H_low_sim)
    below_toe_bot = max(0.0, Z_toe_bot - H_low_sim)

    # Tốc độ rút nước tăng thêm khi biên độ hạ thấp lớn
    v_draw_sim = v_draw + 0.45 * abs(extra_dHh)
    i_seep = 0.32 * v_draw_sim
    K_piping = i_cr / max(i_seep, 0.05)

    # Hệ số ổn định trượt mái giảm thêm khi mất phản áp & xói chân
    Kot_sim = max(0.65, Kot_ht - 0.08 * abs(extra_dHh) - 0.06 * abs(extra_dZ))

    if below_toe_bot > 0.8 or Kot_sim < 0.95 or i_seep > i_cr:
        rev_state = "Nguy cấp (Cấp I) - Treo chân khay & Xói ngầm mạch sủi gây trượt sập"
    elif below_toe_bot > 0.2 or Kot_sim < 1.08 or i_seep > 0.75 * i_cr:
        rev_state = "Nguy hiểm (Cấp II) - Mất phản áp chân mái, cân bằng giới hạn"
    elif toe_exposed > 0:
        rev_state = "Cảnh báo (Cấp III) - Lộ đỉnh chân khay mùa kiệt"
    else:
        rev_state = "An toàn - Chân khay ngập nước ổn định"

    I_TL_new = piecewise_score(abs(H_low_sim - H_low_0), [(0.3, 15), (0.8, 42), (1.3, 68), (1.8, 85), (2.4, 98)])
    I_KC_new = piecewise_score(1.40 - Kot_sim, [(0.10, 12), (0.25, 42), (0.38, 68), (0.48, 86), (0.60, 98)])

    return {
        "H_low_sim": round(H_low_sim, 2),
        "toe_exposed": round(toe_exposed, 2),
        "below_toe_bot": round(below_toe_bot, 2),
        "v_draw_sim": round(v_draw_sim, 2),
        "i_seep": round(i_seep, 2),
        "i_cr": round(i_cr, 2),
        "K_piping": round(K_piping, 2),
        "Kot_sim": round(Kot_sim, 2),
        "rev_state": rev_state,
        "I_TL_sim": round(I_TL_new, 1),
        "I_KC_sim": round(I_KC_new, 1),
    }


def calc_pump_intake(row, extra_dHh=0.0, extra_dZ=0.0):
    """
    Tính toán thủy lực hút, dự trữ chống xâm thực NPSHa và độ ngập ống hút trạm bơm (Công thức 1.7).
    """
    Hs_0 = float(row.get("Hs_design_m") or 4.5)
    NPSHr = float(row.get("NPSHr_m") or 3.3)
    H_sump_0 = float(row.get("H_sump_design_m") or 5.0)
    H_sump_ht = float(row.get("H_sump_current_m") or 3.6)
    S_sal = float(row.get("S_max_salinity_mgl") or 300.0)
    S_lim = float(row.get("S_limit_mgl") or 1000.0)

    H_sump_sim = H_sump_ht + extra_dHh
    dH_sump = H_sump_sim - H_sump_0  # negative
    Hs_sim = Hs_0 - dH_sump

    # Pa/gamma - Pv/gamma - hw_hut ~ 10.10 - 0.36 - 0.55 = 9.19 m
    NPSHa_sim = 9.19 - Hs_sim
    npsha_margin = NPSHa_sim - NPSHr

    # Độ ngập miệng loa ống hút S (giả định thiết kế S0 = 1.2 m)
    S_submerge = 1.20 + dH_sump

    if S_submerge < 0.0 or Hs_sim > 6.5 or npsha_margin < 0.0:
        pump_state = "Nguy cấp (Cấp I) - Treo ống hút / Xâm thực khí phá hủy cánh bơm"
    elif S_submerge < 0.45 or npsha_margin < 0.5 or S_sal > S_lim:
        pump_state = "Nguy hiểm (Cấp II) - Xoáy hút khí / Nhiễm mặn vượt ngưỡng vận hành"
    elif Hs_sim > 5.0:
        pump_state = "Cảnh báo (Cấp III) - Tăng chiều cao hút, giảm hiệu suất bơm"
    else:
        pump_state = "An toàn - Đảm bảo cột nước hút và chống xâm thực"

    I_TL_new = piecewise_score(abs(dH_sump), [(0.3, 15), (0.7, 42), (1.1, 68), (1.5, 86), (2.0, 98)])
    I_VH_new = piecewise_score(6.8 - NPSHa_sim, [(0.5, 12), (2.0, 40), (3.2, 68), (4.2, 86), (5.5, 98)])

    return {
        "H_sump_sim": round(H_sump_sim, 2),
        "dH_sump": round(dH_sump, 2),
        "Hs_sim": round(Hs_sim, 2),
        "NPSHa_sim": round(NPSHa_sim, 2),
        "NPSHr": round(NPSHr, 2),
        "npsha_margin": round(npsha_margin, 2),
        "S_submerge": round(S_submerge, 2),
        "S_sal": round(S_sal, 1),
        "S_lim": round(S_lim, 1),
        "pump_state": pump_state,
        "I_TL_sim": round(I_TL_new, 1),
        "I_VH_sim": round(I_VH_new, 1),
    }


def evaluate_all_works(df_master, df_weirs, df_bridges, df_revs, df_pumps,
                       extra_dHh=0.0, extra_dZ=0.0, weights=(0.30, 0.35, 0.20, 0.15)):
    """
    Tính toán đồng bộ toàn bộ 459 công trình theo kịch bản (extra_dHh, extra_dZ) và trọng số AHP.
    """
    w1, w2, w3, w4 = weights
    w_map = df_weirs.set_index("work_id").to_dict(orient="index")
    b_map = df_bridges.set_index("work_id").to_dict(orient="index")
    r_map = df_revs.set_index("work_id").to_dict(orient="index")
    p_map = df_pumps.set_index("work_id").to_dict(orient="index")

    records = []
    for _, row in df_master.iterrows():
        wid = row["work_id"]
        wtype = row["work_type"]
        i_tl = float(row["I_TL"])
        i_kc = float(row["I_KC"])
        i_vh = float(row["I_VH"])
        i_ktxh = float(row["I_KTXH"])

        # Nếu người dùng kéo thanh trượt kịch bản (extra_dHh != 0 hoặc extra_dZ != 0), cập nhật động
        if extra_dHh != 0.0 or extra_dZ != 0.0:
            if wtype in ("Weir", "Sluice") and wid in w_map:
                res = calc_weir_sluice(w_map[wid], extra_dHh, extra_dZ)
                i_tl = max(i_tl, res["I_TL_sim"])
                i_kc = max(i_kc, res["I_KC_sim"])
            elif wtype == "Bridge" and wid in b_map:
                res = calc_bridge_scour(b_map[wid], extra_dHh, extra_dZ)
                i_tl = max(i_tl, res["I_TL_sim"])
                i_kc = max(i_kc, res["I_KC_sim"])
            elif wtype == "Revetment" and wid in r_map:
                res = calc_revetment_bank(r_map[wid], extra_dHh, extra_dZ)
                i_tl = max(i_tl, res["I_TL_sim"])
                i_kc = max(i_kc, res["I_KC_sim"])
            elif wtype == "PumpStation" and wid in p_map:
                res = calc_pump_intake(p_map[wid], extra_dHh, extra_dZ)
                i_tl = max(i_tl, res["I_TL_sim"])
                i_vh = max(i_vh, res["I_VH_sim"])

        cri = round(w1 * i_tl + w2 * i_kc + w3 * i_vh + w4 * i_ktxh, 1)
        level_label, color_hex, status_short = classify_cri(cri)

        rec = row.to_dict()
        rec["I_TL_eff"] = round(i_tl, 1)
        rec["I_KC_eff"] = round(i_kc, 1)
        rec["I_VH_eff"] = round(i_vh, 1)
        rec["I_KTXH_eff"] = round(i_ktxh, 1)
        rec["CRI_eff"] = cri
        rec["risk_level_eff"] = level_label
        rec["color_hex"] = color_hex
        rec["status_short"] = status_short
        rec["delta_Hh_sim"] = round(float(row["delta_Hh_m"]) + extra_dHh, 2)
        rec["delta_Zbed_sim"] = round(float(row["delta_Zbed_m"]) + extra_dZ, 2)
        records.append(rec)

    return pd.DataFrame(records)
