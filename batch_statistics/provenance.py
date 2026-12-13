"""Parameter & correlation provenance ledger and 90% epistemic confidence intervals for empirical outputs."""

from __future__ import annotations

from typing import Any, Dict, List


PARAMETER_PROVENANCE_LEDGER: List[Dict[str, str]] = [
    {
        "stage": "01 煅烧",
        "name": "五组分挥发分/固定硫碳骨架拆分",
        "unit": "wt%",
        "typical_range": "VM 8–14%, S 0.8–5.0%",
        "default_val": "VM=10.5%, S=2.2%",
        "source": "文献",
        "nature": "守恒",
        "confidence": "高",
        "notes": "碳骨架质量流 G_skel 沿炉高严格守恒",
    },
    {
        "stage": "01 煅烧",
        "name": "Fischbach HTT 主控微晶 Lc 与真密度关系",
        "unit": "nm / g·cm⁻³",
        "typical_range": "Lc 2.2–3.1 nm, RD 2.02–2.09",
        "default_val": "T_mid=1169°C, ΔT_τ=15 K",
        "source": "文献",
        "nature": "经验",
        "confidence": "中",
        "notes": "最高处理温度主控，高温等效停留时间仅作对数级修正 (Fischbach 1971)",
    },
    {
        "stage": "01/外购",
        "name": "煅后焦振实密度 VBD 与弹丸焦含量",
        "unit": "g·cm⁻³ / %",
        "typical_range": "VBD 0.82–0.92, 弹丸焦 0–35%",
        "default_val": "VBD=0.881, 弹丸焦=0%",
        "source": "标准",
        "nature": "经验",
        "confidence": "中",
        "notes": "YS/T 587.5 振实密度反映气孔与颗粒堆积形貌；弹丸焦推高 CTE、削弱抗热震 R",
    },
    {
        "stage": "01b 筛分",
        "name": "闭路中碎筛分与 3×3 仓内混料矩阵 P_kj",
        "unit": "t / mm / %",
        "typical_range": "d1/d2/d3 = 8/5/2 或 10/6/2 mm",
        "default_val": "8/5/2 mm, 粗88/9/3, 中0/88/12",
        "source": "厂内数据",
        "nature": "守恒",
        "confidence": "高",
        "notes": "纯质量守恒 a+b+c = m(1-损失率)，无经验常数",
    },
    {
        "stage": "02 制粉",
        "name": "立磨多循环料床剪切 PBM 与动态笼式分级",
        "unit": "% / μm",
        "typical_range": "-75μm 58–72%, ψ 0.74–0.79",
        "default_val": "立磨 VRM, -75μm=65%",
        "source": "厂内数据",
        "nature": "机理",
        "confidence": "中",
        "notes": "立磨与球磨体密持平，D90 粗尾切割更陡且变频选粉批次均匀性更优",
    },
    {
        "stage": "02 制粉",
        "name": "Bond 功指数粉碎能耗定律",
        "unit": "kWh/t",
        "typical_range": "Wi 16–26 kWh/t, 电耗 24–48 kWh/t",
        "default_val": "Wi=20.8 (由 HGI=50 换算)",
        "source": "文献",
        "nature": "经验",
        "confidence": "中",
        "notes": "W = 10·Wi·(1/√P80 - 1/√F80)；输入实测 Wi 时置信度升为高",
    },
    {
        "stage": "02/04 比表",
        "name": "几何外比表面积 vs. Blaine 透气比表面积",
        "unit": "cm²/g",
        "typical_range": "Blaine 3300–4500 cm²/g",
        "default_val": "粗糙度因子 k_rough=1.28",
        "source": "标准",
        "nature": "机理",
        "confidence": "高",
        "notes": "二者严格分开定义，沥青包覆液膜厚度仅与 Blaine 比表面积绑定",
    },
    {
        "stage": "04 配料",
        "name": "40 级 De Larrard CPM 可压缩堆积与三维沥青闭合",
        "unit": "- / wt%",
        "typical_range": "Φ 0.77–0.83, 新沥青 13.8–15.8%",
        "default_val": "K_cpm=9.0, 残极占比 β=0",
        "source": "文献",
        "nature": "机理",
        "confidence": "中",
        "notes": "De Larrard (1999) 松动/边壁效应方程 + 孔渗/空隙/Blaine 液膜体积守恒",
    },
    {
        "stage": "04/08 化学",
        "name": "九项化学成分平衡 (Ash, S, V, Ni, Fe, Na, Ca, Si, F)",
        "unit": "% / ppm",
        "typical_range": "Ash 0.3–0.8%, Na 100–500 ppm, F 0–400 ppm",
        "default_val": "F 焙烧保留率=1.0 (上限)",
        "source": "标准",
        "nature": "守恒",
        "confidence": "高",
        "notes": "骨料+熟碎(含残极β)+沥青输入质量加权并扣除焙烧失重浓缩",
    },
    {
        "stage": "05 混捏",
        "name": "煤沥青三点 VFT 黏温方程与单点估算标注",
        "unit": "mPa·s / °C",
        "typical_range": "SP 105–115°C, β树脂 18–25%",
        "default_val": "η_SP=1000 Pa·s + 160/180°C 实测",
        "source": "标准",
        "nature": "机理",
        "confidence": "高",
        "notes": "三点标定置信度为高；仅软化点输入时降为估算（置信度低）",
    },
    {
        "stage": "06/07 生块",
        "name": "生块总孔隙率/粒间孔隙率与 GABD 测量点切换",
        "unit": "% / g·cm⁻³",
        "typical_range": "GABD 1.57–1.63, 总孔 13–18%, 粒间孔 5–9%",
        "default_val": "入冷却前干态测 GABD",
        "source": "厂内数据",
        "nature": "守恒",
        "confidence": "高",
        "notes": "切至冷却后测量时自动扣除残余吸水量，严防吸水虚增体密",
    },
    {
        "stage": "07/08 热应力",
        "name": "玻璃化温度 Tg 以下及刚性炭化冷却热弹性应力",
        "unit": "MPa",
        "typical_range": "水冷拉应力 1.0–3.2 MPa",
        "default_val": "Tg = SP_eff - 30°C, C_geom=0.71",
        "source": "文献",
        "nature": "机理",
        "confidence": "中",
        "notes": "T > Tg 粘弹松弛为零；T < Tg 采用随温度变化的 E(T)、α(T)、σ_t(T)",
    },
    {
        "stage": "08 焙烧",
        "name": "原位结焦修正系数与四分项失重拆分",
        "unit": "- / wt%",
        "typical_range": "k_in_situ 1.03–1.12, 干基失重 5.2–7.5%",
        "default_val": "k_in_situ = 1.07 (康氏残炭基准)",
        "source": "文献",
        "nature": "守恒",
        "confidence": "高",
        "notes": "失重拆为沥青热解、残余挥发分、氧化烧损、水分蒸发四项",
    },
    {
        "stage": "08 焙烧",
        "name": "两相固相体积混合 + Bruggeman 比电阻模型",
        "unit": "μΩ·m",
        "typical_range": "48–65 μΩ·m",
        "default_val": "ρ_el = ρ_s / (1 - ε)^(3/2) · f_crack",
        "source": "文献",
        "nature": "机理",
        "confidence": "中",
        "notes": "结构为机理有效介质理论，固相基值建议用厂内钻芯样标定",
    },
    {
        "stage": "08 成品热力",
        "name": "成品 CTE、热导率 k、弹性模量 E 与抗热震参数 R",
        "unit": "10⁻⁶/K · W/(m·K) · GPa · W/m",
        "typical_range": "CTE 3.6–4.4, k 3.5–5.0, E 8.5–12.5, R 380–620",
        "default_val": "E0=20.5 GPa, n=2.15",
        "source": "文献",
        "nature": "经验",
        "confidence": "中",
        "notes": "R = σ_t(1-ν)k/(Eα) 为 Hasselman 第一抗热震因子，经验项显示 90% 置信区间",
    },
    {
        "stage": "10 电解经济",
        "name": "几何欧姆炭块压降 ΔV = Δρ·J·L_eff 与吨铝毛耗/净耗",
        "unit": "mV / kg·t-Al⁻¹",
        "typical_range": "J 0.72–0.90 A/cm², 残极率 16–24%",
        "default_val": "J=0.80 A/cm², L_eff=0.40 m, 残极率=20%",
        "source": "机理/守恒",
        "nature": "机理",
        "confidence": "高",
        "notes": "毛耗 = 净耗 / (1 - 残极率)，欧姆压降严格按电流密度与导电长度计算",
    },
]


def compute_output_confidence_intervals(cfg: Any, res: Any) -> Dict[str, Dict[str, Any]]:
    """Build 90% model epistemic confidence intervals and provenance tags for single-case outputs."""
    k = res.kpis
    s02 = res.stage02_grinding
    s05 = res.stage05_kneading
    s08 = res.stage08_baking
    chem = res.baked_chemistry

    visc_pen = 1.20 if getattr(s05, "viscosity_is_estimated", True) else 1.00
    wi_meas = getattr(s02, "bond_wi_source", "estimated_from_hgi") == "measured"

    def _band(
        val: float,
        half_w: float,
        nature: str,
        source: str,
        confidence: str,
        is_empirical: bool,
        lo_clip: float = -1e9,
        hi_clip: float = 1e9,
        digits: int = 2,
    ) -> Dict[str, Any]:
        lo = max(lo_clip, val - half_w)
        hi = min(hi_clip, val + half_w)
        return {
            "point": round(val, digits),
            "ci_low": round(lo, digits),
            "ci_high": round(hi, digits),
            "nature": nature,
            "source": source,
            "confidence": confidence,
            "is_empirical": is_empirical,
        }

    babd = float(k["babd_g_cm3"])
    gabd = float(k["gabd_g_cm3"])
    res_el = float(k["electrical_resistivity_uOhm_m"])
    comp = float(k["compressive_strength_MPa"])
    flex = float(k["flexural_strength_MPa"])
    co2_r = float(k["co2_reactivity_residue_pct"])
    air_r = float(k["air_reactivity_residue_pct"])
    perm = float(k["air_permeability_nPm"])
    crack = float(k["baking_crack_damage_index"])
    lam = float(k["lamination_stress_ratio"])
    cte = float(s08.cte_20_300C_1e6_K)
    k_th = float(s08.thermal_conductivity_W_mK)
    e_mod = float(s08.elastic_modulus_GPa)
    r_shk = float(s08.thermal_shock_R_W_m)
    lc_bk = float(s08.baked_Lc_nm)
    net_c = float(k["net_carbon_kg_t_Al"])
    e_grind = float(s02.specific_energy_kWh_t)

    return {
        "gabd_g_cm3": _band(gabd, 0.009 * visc_pen, "机理", "CPM+液化脱气", "中", False, 1.30, 1.75, 4),
        "babd_g_cm3": _band(babd, 0.011 * visc_pen, "机理", "质量失重+体缩闭合", "中", False, 1.25, 1.70, 4),
        "electrical_resistivity_uOhm_m": _band(res_el, 0.048 * res_el, "机理", "两相Bruggeman(待标定基值)", "中", True, 35.0, 150.0, 1),
        "compressive_strength_MPa": _band(comp, 0.10 * comp, "经验", "孔隙-碳键幂律关联", "中", True, 8.0, 80.0, 1),
        "flexural_strength_MPa": _band(flex, 0.11 * flex, "经验", "抗弯-裂纹经验关联", "中", True, 2.0, 22.0, 2),
        "co2_reactivity_residue_pct": _band(co2_r, 2.2, "经验", "Na/Ca催化与ΔLc失配式", "中", True, 40.0, 99.5, 1),
        "air_reactivity_residue_pct": _band(air_r, 3.0, "经验", "V/Ni/Fe催化与EBT关联式", "中", True, 30.0, 99.0, 1),
        "air_permeability_nPm": _band(perm, 0.18 * perm, "经验", "Carman-Kozeny孔裂纹关联", "低", True, 0.15, 20.0, 2),
        "baking_crack_damage_index": _band(crack, 0.15 * max(crack, 0.2), "经验", "蒸汽/焦油/收缩/热应力合成", "中", True, 0.0, 5.0, 3),
        "lamination_stress_ratio": _band(lam, 0.12 * max(lam, 0.1), "机理", "达西脱气绝热回弹判据", "中", True, 0.0, 5.0, 3),
        "cte_20_300C_1e6_K": _band(cte, 0.22, "经验", "骨料/粘结焦体积混合+弹丸焦修正", "中", True, 2.4, 7.0, 2),
        "thermal_conductivity_W_mK": _band(k_th, 0.08 * k_th, "经验", "炭材料电-热导反比关联", "中", True, 1.2, 9.5, 2),
        "elastic_modulus_GPa": _band(e_mod, 0.12 * e_mod, "经验", "Phani-Niyogi孔隙幂律 E0(1-ε)^n", "中", True, 2.0, 25.0, 2),
        "thermal_shock_R_W_m": _band(r_shk, 0.15 * r_shk, "机理", "Hasselman R=σt(1-ν)k/(Eα)", "中", True, 80.0, 1200.0, 0),
        "baked_Lc_nm": _band(lc_bk, 0.08, "半经验", "Fischbach HTT微晶叠加", "中", True, 1.2, 3.6, 3),
        "net_carbon_kg_t_Al": _band(net_c, 7.5, "经验", "法拉第当量334+过量反应掉渣式", "中", True, 350.0, 520.0, 1),
        "grinding_specific_energy_kWh_t": _band(
            e_grind,
            (0.06 if wi_meas else 0.14) * e_grind,
            "经验",
            "Bond定律(实测Wi)" if wi_meas else "Bond定律(由HGI估算Wi)",
            "高" if wi_meas else "中",
            True,
            8.0,
            95.0,
            2,
        ),
        "baked_ash_wt_pct": _band(float(chem.get("Ash_wt_pct", 0.0)), 0.0, "守恒", "全流程非挥发灰分质量守恒", "高", False, 0.0, 10.0, 4),
        "baked_S_wt_pct": _band(float(chem.get("S_wt_pct", 0.0)), 0.03, "守恒", "骨料硫+沥青结焦留硫平衡", "高", False, 0.0, 10.0, 3),
        "baked_Na_ppm": _band(float(chem.get("Na_ppm", 0.0)), 0.0, "守恒", "非挥发碱金属质量守恒", "高", False, 0.0, 5000.0, 1),
    }
