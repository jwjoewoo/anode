"""Web API bridge, mechanistic mass/energy/cost accounting, presets, and pitch optimization."""

from __future__ import annotations

from copy import deepcopy
import dataclasses
from dataclasses import asdict, dataclass, fields, is_dataclass
import math
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from .chain_runner import FullChainConfig, FullChainResult, run_full_chain
from .provenance import PARAMETER_PROVENANCE_LEDGER
from .distributions import (
    CorrelationPair,
    ParameterUncertainty,
    default_industrial_correlations,
    default_industrial_uncertainties,
)
from .stats_engine import (
    BatchSimulationReport,
    QCSamplingConfig,
    YS_285_BATCH_SPECS,
)


@dataclass
class EconomicConfig:
    """Economic & utility prices for Chinese prebaked carbon anode plants."""

    green_coke_price_rmb_t: float = 2150.0
    purchased_cpc_price_rmb_t: float = 3450.0
    pitch_price_rmb_t: float = 4700.0
    butts_price_rmb_t: float = 2850.0
    packing_coke_price_rmb_t: float = 2400.0
    natural_gas_price_rmb_nm3: float = 3.20
    electricity_price_rmb_kwh: float = 0.62
    steam_credit_rmb_t_steam: float = 160.0
    water_aux_rmb_t: float = 38.0
    labor_maintenance_rmb_t: float = 210.0
    depreciation_overhead_rmb_t: float = 260.0
    env_base_rmb_t: float = 75.0
    desulfurization_rmb_per_pct_s_t: float = 36.0
    reject_scrap_value_rmb_t: float = 2650.0
    annual_capacity_kt: float = 300.0
    smelter_base_voltage_drop_mv: float = 310.0
    smelter_electricity_rmb_kwh: float = 0.45
    smelter_butt_ratio_pct: float = 20.0
    smelter_current_density_A_cm2: float = 0.80
    anode_effective_conduction_length_m: float = 0.40


RISK_FLAG_GLOSSARY: Dict[str, Dict[str, str]] = {
    # Stage 01b: Crushing & Screening
    "LOW_SCREENING_EFFICIENCY_COARSE": {"level": "warn", "title": "粗粒级筛分效率偏低", "advice": "真实粗颗粒有较多进入了中仓/细仓，请检查筛网磨损、给料量是否超过筛分能力。"},
    "LOW_SCREENING_EFFICIENCY_MEDIUM": {"level": "warn", "title": "中粒级筛分效率偏低", "advice": "真实中颗粒有较多夹带在粗仓或落入细仓，配方中的中粒级实际含量会偏离设定。"},
    "LOW_SCREENING_EFFICIENCY_FINE": {"level": "warn", "title": "细粒级筛分效率偏低", "advice": "大量小于 d3 的细料混在粗仓/中仓里，请检查筛分时间与筛网堵孔。"},
    "HIGH_CRUSHER_CIRCULATING_LOAD": {"level": "warn", "title": "破碎循环负荷偏高", "advice": "筛上物返回量 n 超过新料 m 的 40%，请检查破碎机排料口间隙。"},
    "SCREEN_SUPPLY_DEFICIT_COARSE": {"level": "warn", "title": "粗仓供料不足", "advice": "配方对粗料的需求超过筛分产出的粗仓量（差额 > 1%），需调整破碎筛分或配方。"},
    "SCREEN_SUPPLY_DEFICIT_MEDIUM": {"level": "warn", "title": "中仓供料不足", "advice": "配方对中料的需求超过筛分产出的中仓量（差额 > 1%）。"},
    "SCREEN_SUPPLY_DEFICIT_FINE": {"level": "warn", "title": "细仓供料不足", "advice": "细仓产量不足以同时供应配方细料和磨粉给料（差额 > 1%）。"},
    "SCREEN_SHARES_NORMALIZED": {"level": "warn", "title": "筛分三仓占比合计不为 100%", "advice": "已按比例自动归一化，建议修正输入。"},
    "SCREEN_MATRIX_ROW_NORMALIZED": {"level": "warn", "title": "仓内粒级组成合计不为 100%", "advice": "某一仓的粗/中/细占比合计不是 100%，已自动归一化。"},
    # Stage 01: Calcination
    "CORE_UNDER_CALCINED": {"level": "fail", "title": "罐心焦严重欠烧", "advice": "适当降低单罐排料量或提高2/8火道温度，延长1200°C以上高温停留时间。"},
    "BIMODAL_SHRINKAGE_TRAP": {"level": "fail", "title": "双峰欠烧与后收缩陷阱", "advice": "罐壁与罐心真密度分化过大，入焙烧炉后会产生骨料二次后收缩微裂纹。"},
    "HIGH_S_PUFFING_ALERT": {"level": "warn", "title": "高硫焦脱硫爆米花膨胀", "advice": "高硫生焦热解暴胀导致微孔剧增与颗粒松散，建议混配低硫焦并提高沥青配比。"},
    "WALL_FOULING_SEVERE": {"level": "warn", "title": "冷却水套结垢热阻偏高", "advice": "排料温度偏高或水套软测量结垢热阻异常，需安排水套酸洗或阻垢巡检。"},
    "HOT_DISCHARGE_OXIDATION": {"level": "fail", "title": "排料过热导致空气烧损", "advice": "出罐温度过高易引起煅后焦二次烧损与皮带损伤，应加大冷却水流量。"},
    "HIGH_SHOT_COKE_CTE_RISK": {"level": "warn", "title": "原料弹丸焦含量偏高（高CTE预警）", "advice": "弹丸焦呈各向同性球状镶嵌结构，显著推高阳极热膨胀系数CTE并削弱沥青机械咬合，建议控制掺配比例 <15%。"},
    # Stage 02: Grinding
    "ULTRAFINE_OVERGRINDING_RISK": {"level": "warn", "title": "<10 μm 超细粉过磨风险", "advice": "过细粉体大幅推高糊料比表面积与沥青需用量，可略降选粉机转速或改用立磨。"},
    "NARROW_ANGULAR_PASTE_STIFFNESS": {"level": "warn", "title": "窄粒级多棱角糊料发僵", "advice": "立磨颗粒较尖锐且分布窄，需关注混捏剪切分散及适当上调成型激振力。"},
    "BALL_MILL_CHOKED_CUSHIONING": {"level": "warn", "title": "球磨机饱磨料垫缓冲", "advice": "循环负荷过高导致粉磨效率下降，建议降低喂料量或清理选粉机。"},
    "BALL_MILL_STARVED_IRON_WEAR": {"level": "warn", "title": "球磨空磨与铁污染偏高", "advice": "钢球磨损加剧引入Fe元素并诱发催化氧化，需检查钢球级配与补球周期。"},
    "VRM_BED_VIBRATION_RISK": {"level": "warn", "title": "立磨料床失稳振动预警", "advice": "检查磨盘挡料圈高度、液压压力及喷口环风速平衡。"},
    "SELECTIVE_MATRIX_CONTAMINATION": {"level": "warn", "title": "脆性高硫粉选择性富集", "advice": "易碎高硫焦优先富集于-10 μm基质粉，将放大阳极基质侧选择性脱落风险。"},
    # Stage 03: Baghouse
    "SEVERE_FLUSHING_PITCH_SHOCK": {"level": "fail", "title": "收尘灰冲仓导致沥青波动冲击", "advice": "刚性叶轮/脉冲直接下料引发收尘粉流量剧烈突变，建议改造为失重秤稳流喂料。"},
    "BUTT_SODIUM_MATRIX_POISONING": {"level": "fail", "title": "残极清灰钠富集毒化基质", "advice": "残极抛丸/清理粉尘含高冰晶石钠，将剧烈催化焙烧后CO₂选择性反应掉渣。"},
    "DRY_AGGLOMERATE_WHITE_SPOT_RISK": {"level": "warn", "title": "超细粉假团聚白点风险", "advice": "Geldart C类粉体屈服强度高、易形成包裹不透的干粉“白点”，需加强强力混捏分散。"},
    "PRE_SEPARATOR_COARSE_LEAK": {"level": "warn", "title": "旋风预分离器跑粗泄漏", "advice": "预分离器漏粗使粗粉混入收尘仓，扰乱粒度分布与沥青表面膜设计。"},
    "BAG_FILTER_TEAR_LOSS": {"level": "warn", "title": "布袋破损超细逃逸损失", "advice": "滤袋破损会损失-5 μm超细粉并影响环评排放，应排查压差与破袋室。"},
    # Stage 04: Proportioning
    "RECIPE_SUM_NON_UNITY": {"level": "warn", "title": "七路骨料配比合计偏离100%", "advice": "系统已自动按比例归一化计算，建议在配方中一键归一化至100.0%。"},
    "SEVERE_UNDER_PITCHING_DRY_PASTE": {"level": "fail", "title": "严重欠沥青（干糊风险）", "advice": "实际沥青低于40级CPM三维闭合需用量，将引起白点、成型孔隙高与蒸汽爆裂。"},
    "SEVERE_OVER_PITCHING_SLUMP_PUFF": {"level": "fail", "title": "严重过沥青（流淌与釉封裂）", "advice": "过量沥青在冷却后形成致密釉皮并引发焙烧挥发分内压涨裂与块体塌陷。"},
    "GAP_GRADING_HIGH_VOIDAGE": {"level": "warn", "title": "骨料断档级配高空隙率", "advice": "紧密度Φ偏低，建议补齐中间粒级（1–2 mm或2–5 mm）以降低孔隙和沥青单耗。"},
    "HIGH_MATRIX_SODIUM_CATALYSIS": {"level": "warn", "title": "基质钠催化CO₂氧化预警", "advice": "残极比例偏高或含Na过高，建议强化残极清理抛丸并监控电解阳极掉渣率。"},
    "HIGH_SHRINKAGE_CONFLICT_RISK": {"level": "warn", "title": "骨料与残极收缩不匹配冲突", "advice": "高配比刚性残极与欠烧焦混配将导致焙烧热胀冷缩拉裂。"},
    # Stage 05: Kneading & Cooling
    "PREHEATER_COLD_CORE_THERMAL_LAG": {"level": "warn", "title": "粗颗粒芯部预热滞后", "advice": "粗粒中心温度明显落后于细粉，建议延长预热时间或间歇混捏锅干混时间。"},
    "FALSE_OVERPITCHING_PORE_STARVATION": {"level": "warn", "title": "假自由沥青泛油与孔内饥饿", "advice": "沥青未有效渗入骨料开口气孔，游离在颗粒外造成表面泛油与黏结锚定不足。"},
    "QI_PORE_THROAT_CAKE_BLOCKING": {"level": "fail", "title": "高QI沥青滤饼堵孔", "advice": "原生QI或中间相偏高在开口孔隙表面形成滤饼阻滞渗透，导致浸润率与锚定率骤降。"},
    "LOW_BETA_RESIN_WEAK_BINDER": {"level": "warn", "title": "β-树脂偏低导致黏结润湿弱", "advice": "TI-QI 差值（β-树脂）偏低，焦粒界面润湿铺展与焙烧粘结碳架偏弱，建议复配高β树脂沥青。"},
    "BATCH_KNEADER_OVERFILL_DEAD_ZONE": {"level": "warn", "title": "间歇混捏锅装料过满出现死角", "advice": "装料系数超过 0.76，Σ桨叶有效剪切区受阻、白点分散不均且升温不足，建议控制装料系数在 0.60–0.70。"},
    "UNDISPERSED_FINES_WHITE_SPOT_DEFECT": {"level": "warn", "title": "混捏干粉团块白点分散不均", "advice": "有效剪切功或湿混时间不足，糊料残留未润湿白点，可延长干/湿混捏时间或提升桨叶转速。"},
    "OVER_KNEADING_AGGREGATE_CRUSHING_DRYOUT": {"level": "warn", "title": "过度混捏二次破碎吸干沥青", "advice": "机械能过强压碎多孔骨料，新增比表面积吸干游离沥青并导致糊料发僵。"},
    "RESIDUAL_STEAM_SPRINGBACK_CRACK_RISK": {"level": "fail", "title": "喷水冷却残留水分超标", "advice": "混捏冷却器抽风负压不足或喷水过量，残留水分入模/入炉会诱发蒸汽鼓包或剥落。"},
    "STIFF_PASTE_UNDERCOMPACTION_RISK": {"level": "warn", "title": "成型入模糊料塑性偏低（发僵）", "advice": "糊料屈服应力过高，振动液化不充分，需提高混捏夹套温度或核对沥青黏度。"},
    "SLUMPING_PASTE_DEFORMATION_RISK": {"level": "warn", "title": "成型入模糊料过软易塌块", "advice": "糊温偏高或自由沥青偏多，塑性指数过大，脱模后易发生自重塌陷与粘模。"},
    "PITCH_THERMAL_AGING_LIGHT_OIL_LOSS": {"level": "warn", "title": "混捏过热导致沥青轻组分挥发老化", "advice": "糊温或夹套温度偏高且混捏时间长，造成实际软化点上移、黏度攀升。"},
    # Stage 06: Vibro Forming
    "VACUUM_HOOD_SEAL_LEAK_DEGRADATION": {"level": "warn", "title": "抽真空密封罩泄漏降效", "advice": "抽真空绝对压力未达标，脱气残气量上升，请检查真空泵与压模密封圈。"},
    "NO_VACUUM_MISSING_PREVIB_DEGASSING": {"level": "warn", "title": "常压成型缺乏预抽真空脱气", "advice": "截留气体无法充分排出，绝热回弹层裂风险明显高于抽真空机组。"},
    "HORIZONTAL_LAMINATION_CRACK_DEFECT": {"level": "fail", "title": "水平回弹层裂缺陷（高危）", "advice": "闭孔夹气绝热压缩回弹应力超过糊料抗拉阈值，需降低振动末端压力或开启/改善抽真空。"},
    "LATENT_SPRINGBACK_MICROCRACK_RISK": {"level": "warn", "title": "潜伏性回弹微裂纹风险", "advice": "层裂应力比偏高，虽宏观未开裂但会劣化比电阻与抗折强度。"},
    "INCOMPLETE_VIBRO_LIQUEFACTION_CORE": {"level": "fail", "title": "糊料中部振动液化不足", "advice": "鞍形密度谷值偏低（中间疏），应适当提高激振频率/振幅或延长主振时间。"},
    "EXCESSIVE_VERTICAL_DENSITY_GRADIENT": {"level": "warn", "title": "上下垂直密度梯度过大", "advice": "底部过密而中部偏疏，建议优化预振-重锤压头配合与模具保温。"},
    "STUB_HOLE_COLLAR_SHEAR_CRACK_RISK": {"level": "warn", "title": "炭碗孔壁剪切拉裂预警", "advice": "脱模拔碗时糊料粘模或模壁温差大引起碗底环向微裂，请调整模具加热温度。"},
    "VIBRO_PITCH_BLEEDING_SEGREGATION": {"level": "warn", "title": "振动期冒油/沥青偏析", "advice": "重锤静压或主振时间过长挤出自由沥青，易在水冷时封堵表皮并造成粘模。"},
    "HOT_DEMOLD_CREEP_SLUMP_DEFORMATION": {"level": "warn", "title": "热态脱模自重塌陷变形", "advice": "脱模温度偏高、糊料屈服应力偏低，应快速推入冷水线或降低成型温度。"},
    "INSUFFICIENT_WATER_COOLING_STACK_CREEP": {"level": "warn", "title": "冷却偏短引发堆垛蠕变", "advice": "内部余热过高导致入库堆垛底层受压发生蠕变变形。"},
    # Stage 07: Green Cooling
    "QUENCH_THERMAL_SHOCK_SKIN_CRACK": {"level": "fail", "title": "水冷急冷热冲击表皮龟裂", "advice": "高温生块骤入低温水槽引起表面拉应力微裂纹，请适当提高冷却水温（35–42°C）。"},
    "EXCESSIVE_BAKING_MOISTURE_CARRYOVER": {"level": "fail", "title": "入炉残余水分超标（蒸汽爆裂险）", "advice": "水冷吸水多且库区余热自干时间/环境湿度不足以排湿，入焙烧炉将触发蒸汽剥落。"},
    "WATER_COOL_GLAZE_SEAL_TRAPPING": {"level": "warn", "title": "过沥青水冷表皮釉封效应", "advice": "析出在表面的沥青遇水急冷凝固成釉皮膜，将在焙烧挥发期阻碍焦油蒸汽外逸导致鼓包裂纹。"},
    "HIGH_COOLING_SALT_SKIN_DEPOSITION": {"level": "warn", "title": "高硬度冷却水表皮盐分沉积", "advice": "水中Na/Ca硬度偏高浓缩沉积在生坯表面，将诱发焙烧表皮氧化掉渣。"},
    "AIR_COOL_THERMAL_CREEP_SLUMP": {"level": "warn", "title": "空冷缓慢散热自重蠕变", "advice": "自然空冷或高气温条件下核心降温慢，生块底层受压坍塌尺寸超差。"},
    "HIGH_AIR_COOL_PAH_FUME_EMISSION": {"level": "warn", "title": "空冷期多环芳烃沥青烟超标", "advice": "开放空冷散发较高沥青烟PAH，需加强集气罩抽风及电捕焦油/RTO处理。"},
    # Stage 08: Ring Furnace Baking
    "PREHEAT_STEAM_EXPLOSION_SPALLING": {"level": "fail", "title": "预热段水蒸气内压爆裂剥落", "advice": "入炉水分过高且升温偏快，120–220°C蒸汽压突破糊料拉伸强度引发炸裂。"},
    "DEVOLATILIZATION_TAR_BURST_BLOATING": {"level": "fail", "title": "排挥发分期焦油蒸汽鼓包胀裂", "advice": "250–550°C升温速率过快或表面釉封阻气，生块内部发泡膨胀导致BABD暴跌、电阻飙升。"},
    "MACROSCOPIC_BAKING_CRACK_DEFECT": {"level": "fail", "title": "宏观焙烧裂纹超标报废风险", "advice": "综合热梯度、收缩冲突、蒸汽/焦油内压与前期层裂诱发宏观开裂，需全面优化曲线与上游配方。"},
    "TOP_LAYER_UNDERBAKING_AND_AIR_BURN": {"level": "fail", "title": "料箱顶层欠焙烧与氧化烧损", "advice": "顶层覆盖料过薄叠加火道负压漏冷风，使顶块实测EBT严重偏低且填充料大量氧化损耗。"},
    "LOW_DRAFT_TAR_FOULING_AND_FUEL_PENALTY": {"level": "fail", "title": "火道低负压焦油逃逸与燃气暴增", "advice": "排烟负压不足导致挥发分无法吸入火道自燃，既污染排烟系统又大幅推高天然气单耗。"},
    "SELECTIVE_MATRIX_DUSTING_HIGH_NET_CARBON": {"level": "warn", "title": "基质选择性掉渣推高吨铝净耗", "advice": "残极钠或硫/铁催化叠加基质过烧，CO₂反应掉了大量胶结基质导致掉渣率与吨铝炭耗飙升。"},
    "HIGH_CTE_THERMAL_SHOCK_CRACK_RISK": {"level": "warn", "title": "成品高CTE / 低抗热震因子风险", "advice": "阳极CTE偏高(>4.45×10⁻⁶/K)或抗热震参数R偏低(<330 W/m)，冷阳极下电解槽时易发生热震掉角或纵裂，建议降低弹丸焦比例。"},
}


def _to_json_safe(val: Any) -> Any:
    if is_dataclass(val):
        return {k: _to_json_safe(v) for k, v in asdict(val).items()}
    if isinstance(val, dict):
        return {str(k): _to_json_safe(v) for k, v in val.items()}
    if isinstance(val, (list, tuple)):
        return [_to_json_safe(v) for v in val]
    if isinstance(val, np.ndarray):
        return [_to_json_safe(v) for v in val.tolist()]
    if isinstance(val, (np.floating, float)):
        f = float(val)
        return 0.0 if (math.isnan(f) or math.isinf(f)) else f
    if isinstance(val, (np.integer, int)) and not isinstance(val, bool):
        return int(val)
    if isinstance(val, (np.bool_, bool)):
        return bool(val)
    return val


_OPTIONAL_NUMERIC_FIELDS = (
    "Q_air_m3_h",
    "OTI_index",
    "T_cw_out_C",
    "baghouse_instant_pct",
    "T_jacket_C",
    "tau_knead_min",
    "grinding_bond_wi_kWh_t",
    "bond_work_index_kWh_t",
    "rho_vbd_g_cm3",
    "coke_cte_1e6_K",
)


def _coerce_value(cur_val: Any, new_val: Any, field_name: str) -> Any:
    if new_val is None or (isinstance(new_val, str) and new_val.strip() == "" and field_name in _OPTIONAL_NUMERIC_FIELDS):
        if field_name in _OPTIONAL_NUMERIC_FIELDS or field_name == "T_flue_overrides":
            return None
        return cur_val
    if field_name == "T_flue_overrides":
        if isinstance(new_val, dict):
            return {int(k): float(v) for k, v in new_val.items()}
        return None
    if isinstance(cur_val, bool):
        if isinstance(new_val, str):
            return new_val.strip().lower() in ("1", "true", "yes", "on")
        return bool(new_val)
    if isinstance(cur_val, int):
        return int(round(float(new_val)))
    if isinstance(cur_val, float):
        return float(new_val)
    if isinstance(cur_val, str):
        return str(new_val)
    if cur_val is None:
        if field_name in _OPTIONAL_NUMERIC_FIELDS:
            return float(new_val)
    return new_val


def _merge_dataclass(obj: Any, payload: Optional[Dict[str, Any]]) -> Any:
    if not isinstance(payload, dict):
        return obj
    kwargs: Dict[str, Any] = {}
    for f in fields(obj):
        cur_val = getattr(obj, f.name)
        if f.name in payload:
            raw = payload[f.name]
            if is_dataclass(cur_val) and isinstance(raw, dict):
                kwargs[f.name] = _merge_dataclass(cur_val, raw)
            else:
                kwargs[f.name] = _coerce_value(cur_val, raw, f.name)
        else:
            kwargs[f.name] = deepcopy(cur_val)
    return type(obj)(**kwargs)


def full_chain_config_to_dict(cfg: FullChainConfig) -> Dict[str, Any]:
    return _to_json_safe(cfg)


def full_chain_config_from_dict(data: Optional[Dict[str, Any]]) -> FullChainConfig:
    return _merge_dataclass(FullChainConfig(), data)


def economic_config_from_dict(data: Optional[Dict[str, Any]]) -> EconomicConfig:
    return _merge_dataclass(EconomicConfig(), data)


def serialize_full_chain_result(res: FullChainResult) -> Dict[str, Any]:
    return _to_json_safe(res)


def serialize_batch_report(rep: BatchSimulationReport) -> Dict[str, Any]:
    return _to_json_safe(rep)


def uncertainties_from_list(items: Optional[List[Dict[str, Any]]]) -> List[ParameterUncertainty]:
    if not items:
        return default_industrial_uncertainties()
    out: List[ParameterUncertainty] = []
    for it in items:
        if not isinstance(it, dict):
            continue
        if it.get("enabled") is False:
            continue
        out.append(
            ParameterUncertainty(
                param_path=str(it["param_path"]),
                dist_type=str(it.get("dist_type", "normal")),  # type: ignore[arg-type]
                mean=float(it.get("mean", 0.0)),
                std=float(it.get("std", 0.0)),
                min_val=float(it.get("min_val", -1e9)),
                max_val=float(it.get("max_val", 1e9)),
                label=str(it.get("label", it["param_path"])),
            )
        )
    return out


def correlations_from_list(items: Optional[List[Dict[str, Any]]]) -> List[CorrelationPair]:
    if items is None:
        return default_industrial_correlations()
    out: List[CorrelationPair] = []
    for it in items:
        if isinstance(it, dict) and "path_a" in it and "path_b" in it:
            out.append(CorrelationPair(str(it["path_a"]), str(it["path_b"]), float(it.get("rho", 0.0))))
    return out


def qc_config_from_dict(data: Optional[Dict[str, Any]]) -> QCSamplingConfig:
    base = QCSamplingConfig()
    if not isinstance(data, dict):
        return base
    return QCSamplingConfig(
        sample_size_n=max(2, min(80, int(data.get("sample_size_n", base.sample_size_n)))),
        max_allowable_defects_c=max(0, min(10, int(data.get("max_allowable_defects_c", base.max_allowable_defects_c)))),
        lab_measurement_std=dict(data.get("lab_measurement_std", base.lab_measurement_std)),
        n_inspection_trials=max(100, min(1500, int(data.get("n_inspection_trials", base.n_inspection_trials)))),
        seed=int(data.get("seed", base.seed)),
    )


def _anode_carbon_drop_delta_mv(rho_uohm_m: float, econ: EconomicConfig, rho_ref_uohm_m: float = 54.0) -> float:
    """Ohmic carbon-body voltage-drop shift vs a 54 uOhm*m reference: dV = d(rho) * J * L_eff (mV)."""
    j_a_m2 = econ.smelter_current_density_A_cm2 * 1.0e4
    return (rho_uohm_m - rho_ref_uohm_m) * 1.0e-6 * j_a_m2 * econ.anode_effective_conduction_length_m * 1000.0


def compute_mechanistic_economics(
    cfg: FullChainConfig,
    res: FullChainResult,
    econ: Optional[EconomicConfig] = None,
) -> Dict[str, Any]:
    """Compute exact steady-state mass closure (1.000 t qualified anode), energy ledger, cost & smelter impact."""
    econ = econ or EconomicConfig()
    s01 = res.stage01_calciner
    s02 = res.stage02_grinding
    s04 = res.stage04_proportioning
    s05 = res.stage05_kneading
    s06 = res.stage06_forming
    s07 = res.stage07_cooling
    s08 = res.stage08_baking

    # Mechanistic reject rates driven by crack index, density shortfall, lamination & dimensional slump
    baked_reject_pct = min(
        35.0,
        1.8
        + max(0.0, s08.baking_crack_damage_index - 0.60) * 14.0
        + max(0.0, 1.50 - s08.babd_g_cm3) * 80.0,
    )
    green_reject_pct = min(
        30.0,
        2.2
        + max(0.0, s06.lamination_stress_ratio - 0.85) * 18.0
        + max(0.0, s07.total_dimensional_slump_mm - 5.0) * 1.2,
    )

    m_baked_gross_t = 1.0 / max(1.0 - baked_reject_pct / 100.0, 0.50)
    m_baked_reject_t = m_baked_gross_t - 1.0
    m_green_dry_t = m_baked_gross_t / max(1.0 - s08.dry_mass_loss_pct / 100.0, 0.50)
    m_green_wet_into_baking_t = m_green_dry_t / max(1.0 - s07.moisture_into_baking_wt_pct / 100.0, 0.80)

    w_p_new = cfg.pitch.actual_new_pitch_paste_wt_pct / 100.0
    rw = cfg.recipe_weights
    sum_w = max(
        rw.wt_coarse_coke_pct
        + rw.wt_medium_coke_pct
        + rw.wt_fine_coke_pct
        + rw.wt_mill_fines_pct
        + rw.wt_baghouse_dust_pct
        + rw.wt_green_scrap_pct
        + rw.wt_baked_scrap_pct,
        1e-6,
    )
    f_gs = rw.wt_green_scrap_pct / sum_w
    f_bs = rw.wt_baked_scrap_pct / sum_w
    f_cpc_agg = max(0.0, 1.0 - f_gs - f_bs)
    f_mill = rw.wt_mill_fines_pct / sum_w
    f_bh = rw.wt_baghouse_dust_pct / sum_w

    # Steady-state green-scrap internal recycle loop closure:
    # m_green_dry_t == m_paste_gross_t * (1 - (1 - w_p_new) * f_gs)
    m_paste_gross_t = m_green_dry_t / max(1.0 - (1.0 - w_p_new) * f_gs, 0.50)
    m_ext_cpc_t = m_paste_gross_t * (1.0 - w_p_new) * f_cpc_agg
    m_ext_butts_t = m_paste_gross_t * (1.0 - w_p_new) * f_bs
    m_ext_pitch_t = m_paste_gross_t * w_p_new
    m_recycled_green_scrap_t = m_paste_gross_t * (1.0 - w_p_new) * f_gs

    m_mill_fines_t = m_paste_gross_t * (1.0 - w_p_new) * f_mill
    m_baghouse_dust_t = m_paste_gross_t * (1.0 - w_p_new) * f_bh
    m_green_before_reject_t = m_green_dry_t / max(1.0 - green_reject_pct / 100.0, 0.50)

    if cfg.coke_source_mode == "green_coke_calcination":
        m_green_coke_wet_t = m_ext_cpc_t / max(s01.yield_wet_pct / 100.0, 0.50)
        coke_cost = m_green_coke_wet_t * econ.green_coke_price_rmb_t
        coke_item_name = "生石油焦采购 (含煅烧损耗)"
        coke_qty_str = f"{m_green_coke_wet_t:.4f} t"
        coke_unit_str = f"{econ.green_coke_price_rmb_t:.0f} 元/t"
    else:
        m_green_coke_wet_t = 0.0
        coke_cost = m_ext_cpc_t * econ.purchased_cpc_price_rmb_t
        coke_item_name = "外购煅后石油焦"
        coke_qty_str = f"{m_ext_cpc_t:.4f} t"
        coke_unit_str = f"{econ.purchased_cpc_price_rmb_t:.0f} 元/t"

    butts_cost = m_ext_butts_t * econ.butts_price_rmb_t
    pitch_cost = m_ext_pitch_t * econ.pitch_price_rmb_t
    m_packing_coke_loss_t = (s08.packing_coke_loss_kg_per_t / 1000.0) * m_baked_gross_t
    packing_cost = m_packing_coke_loss_t * econ.packing_coke_price_rmb_t
    raw_materials_rmb_t = coke_cost + butts_cost + pitch_cost + packing_cost

    # Mechanistic energy consumption
    elec_calciner_kwh = 22.0 * m_ext_cpc_t if cfg.coke_source_mode == "green_coke_calcination" else 0.0
    elec_grinding_kwh = s02.specific_energy_kWh_t * m_mill_fines_t + 28.0 * m_paste_gross_t
    elec_kneading_kwh = s05.specific_mixing_energy_kWh_t * m_paste_gross_t
    elec_forming_kwh = (12.0 if cfg.vibro_op.vacuum_enabled else 7.5) * m_paste_gross_t
    elec_baking_kwh = 42.0 * m_baked_gross_t
    total_elec_kwh = elec_calciner_kwh + elec_grinding_kwh + elec_kneading_kwh + elec_forming_kwh + elec_baking_kwh
    elec_cost = total_elec_kwh * econ.electricity_price_rmb_kwh

    gas_baking_nm3 = s08.natural_gas_Nm3_per_t * m_baked_gross_t
    gas_preheat_nm3 = 8.5 * m_paste_gross_t
    total_gas_nm3 = gas_baking_nm3 + gas_preheat_nm3
    gas_cost = total_gas_nm3 * econ.natural_gas_price_rmb_nm3

    if cfg.coke_source_mode == "green_coke_calcination":
        steam_factor = min(
            1.35,
            max(
                0.35,
                0.65
                + 0.03 * (cfg.green_coke.VM_db_wt_pct - 8.0)
                + 0.002 * max(0.0, s01.Q_cw_per_pot_kW - 30.0),
            ),
        )
        steam_credit_t = m_ext_cpc_t * steam_factor
        steam_credit_rmb = -steam_credit_t * econ.steam_credit_rmb_t_steam
    else:
        steam_credit_t = 0.0
        steam_credit_rmb = 0.0

    water_aux_cost = econ.water_aux_rmb_t + (12.0 if cfg.green_cooling.cooling_mode == "water_immersion" else 0.0)
    energy_rmb_t = gas_cost + elec_cost + water_aux_cost + steam_credit_rmb

    labor_cost = econ.labor_maintenance_rmb_t
    depreciation_cost = econ.depreciation_overhead_rmb_t - (55.0 if cfg.coke_source_mode == "purchased_cpc" else 0.0)

    eff_s_load = s04.S_blend_wt_pct + (
        0.45 * cfg.green_coke.S_db_wt_pct * (s01.desulfurization_pct / 100.0)
        if cfg.coke_source_mode == "green_coke_calcination"
        else 0.0
    )
    desulf_cost = eff_s_load * econ.desulfurization_rmb_per_pct_s_t
    tar_pah_surcharge = (
        max(0.0, s08.unburned_tar_slip_kg_per_t - 10.0) * 3.5
        + max(0.0, s07.pah_fume_emission_g_t - 25.0) * 0.4
    )
    environmental_rmb_t = econ.env_base_rmb_t + desulf_cost + tar_pah_surcharge

    scrap_credit_rmb = -m_baked_reject_t * econ.reject_scrap_value_rmb_t
    manufacturing_rmb_t = labor_cost + depreciation_cost

    total_cost_rmb_t = raw_materials_rmb_t + energy_rmb_t + manufacturing_rmb_t + environmental_rmb_t + scrap_credit_rmb
    cash_variable_cost_rmb_t = total_cost_rmb_t - depreciation_cost
    annual_kt = max(10.0, econ.annual_capacity_kt)
    annual_total_cost_wan_rmb = annual_kt * 0.1 * total_cost_rmb_t

    items = [
        {"category": "原料", "name": coke_item_name, "quantity": coke_qty_str, "unit_price": coke_unit_str, "cost_rmb_t": round(coke_cost, 2)},
        {"category": "原料", "name": "残极回配料", "quantity": f"{m_ext_butts_t:.4f} t", "unit_price": f"{econ.butts_price_rmb_t:.0f} 元/t", "cost_rmb_t": round(butts_cost, 2)},
        {"category": "原料", "name": "改质煤沥青", "quantity": f"{m_ext_pitch_t:.4f} t", "unit_price": f"{econ.pitch_price_rmb_t:.0f} 元/t", "cost_rmb_t": round(pitch_cost, 2)},
        {"category": "原料", "name": "焙烧填充料烧损", "quantity": f"{m_packing_coke_loss_t * 1000.0:.1f} kg", "unit_price": f"{econ.packing_coke_price_rmb_t:.0f} 元/t", "cost_rmb_t": round(packing_cost, 2)},
        {"category": "能源", "name": "天然气 (焙烧+导热油)", "quantity": f"{total_gas_nm3:.2f} Nm³", "unit_price": f"{econ.natural_gas_price_rmb_nm3:.2f} 元/Nm³", "cost_rmb_t": round(gas_cost, 2)},
        {"category": "能源", "name": "全厂动力电耗", "quantity": f"{total_elec_kwh:.1f} kWh", "unit_price": f"{econ.electricity_price_rmb_kwh:.2f} 元/kWh", "cost_rmb_t": round(elec_cost, 2)},
        {"category": "能源", "name": "水风辅材与水槽补水", "quantity": "1 项", "unit_price": f"{water_aux_cost:.0f} 元/t", "cost_rmb_t": round(water_aux_cost, 2)},
        {"category": "制造", "name": "人工与设备维检", "quantity": "1 项", "unit_price": f"{labor_cost:.0f} 元/t", "cost_rmb_t": round(labor_cost, 2)},
        {"category": "制造", "name": "折旧与固定管理费", "quantity": "1 项", "unit_price": f"{depreciation_cost:.0f} 元/t", "cost_rmb_t": round(depreciation_cost, 2)},
        {"category": "环保", "name": "烟气除尘脱硝运维", "quantity": "1 项", "unit_price": f"{econ.env_base_rmb_t:.0f} 元/t", "cost_rmb_t": round(econ.env_base_rmb_t, 2)},
        {"category": "环保", "name": f"动态脱硫成本 (S负荷 {eff_s_load:.2f}%)", "quantity": f"{eff_s_load:.2f} %S", "unit_price": f"{econ.desulfurization_rmb_per_pct_s_t:.0f} 元/%S·t", "cost_rmb_t": round(desulf_cost, 2)},
        {"category": "环保", "name": "焦油逃逸/PAH治理附加", "quantity": f"{s08.unburned_tar_slip_kg_per_t:.1f} kg/t", "unit_price": "超排阶梯计费", "cost_rmb_t": round(tar_pah_surcharge, 2)},
        {"category": "冲减", "name": "罐式炉余热蒸汽抵扣", "quantity": f"-{steam_credit_t:.3f} t", "unit_price": f"{econ.steam_credit_rmb_t_steam:.0f} 元/t", "cost_rmb_t": round(steam_credit_rmb, 2)},
        {"category": "冲减", "name": "焙烧废品残极回收冲减", "quantity": f"-{m_baked_reject_t:.4f} t", "unit_price": f"{econ.reject_scrap_value_rmb_t:.0f} 元/t", "cost_rmb_t": round(scrap_credit_rmb, 2)},
    ]

    denom = max(total_cost_rmb_t, 1.0)
    for it in items:
        it["share_pct"] = round(100.0 * it["cost_rmb_t"] / denom, 2)

    # Smelter comprehensive cost per t-Al
    net_c = s08.net_carbon_kg_t_Al
    anode_cost_per_t_al = (net_c / 1000.0) * total_cost_rmb_t
    delta_mv = _anode_carbon_drop_delta_mv(s08.electrical_resistivity_uOhm_m, econ)
    delta_kwh_t_al = 3.17 * delta_mv
    voltage_penalty_rmb_t_al = delta_kwh_t_al * econ.smelter_electricity_rmb_kwh
    comprehensive_cost_rmb_t_al = anode_cost_per_t_al + voltage_penalty_rmb_t_al

    closure_diff = (m_ext_cpc_t + m_ext_butts_t + m_ext_pitch_t) - m_green_dry_t

    return {
        "mass_balance": {
            "qualified_baked_t": 1.0,
            "baked_reject_pct": round(baked_reject_pct, 2),
            "green_reject_pct": round(green_reject_pct, 2),
            "m_baked_gross_t": round(m_baked_gross_t, 5),
            "m_baked_reject_t": round(m_baked_reject_t, 5),
            "m_green_wet_into_baking_t": round(m_green_wet_into_baking_t, 5),
            "m_green_dry_t": round(m_green_dry_t, 5),
            "m_green_before_reject_t": round(m_green_before_reject_t, 5),
            "m_paste_gross_t": round(m_paste_gross_t, 5),
            "m_recycled_green_scrap_t": round(m_recycled_green_scrap_t, 5),
            "m_ext_cpc_t": round(m_ext_cpc_t, 5),
            "m_ext_butts_t": round(m_ext_butts_t, 5),
            "m_ext_pitch_t": round(m_ext_pitch_t, 5),
            "m_green_coke_wet_t": round(m_green_coke_wet_t, 5),
            "m_mill_fines_t": round(m_mill_fines_t, 5),
            "m_baghouse_dust_t": round(m_baghouse_dust_t, 5),
            "m_packing_coke_loss_t": round(m_packing_coke_loss_t, 5),
            "external_closure_error_t": round(closure_diff, 8),
        },
        "energy_balance": {
            "elec_calciner_kwh": round(elec_calciner_kwh, 2),
            "elec_grinding_kwh": round(elec_grinding_kwh, 2),
            "elec_kneading_kwh": round(elec_kneading_kwh, 2),
            "elec_forming_kwh": round(elec_forming_kwh, 2),
            "elec_baking_kwh": round(elec_baking_kwh, 2),
            "total_elec_kwh": round(total_elec_kwh, 2),
            "gas_baking_nm3": round(gas_baking_nm3, 2),
            "gas_preheat_nm3": round(gas_preheat_nm3, 2),
            "total_gas_nm3": round(total_gas_nm3, 2),
            "steam_credit_t": round(steam_credit_t, 3),
        },
        "total_cost_rmb_t": round(total_cost_rmb_t, 2),
        "cash_variable_cost_rmb_t": round(cash_variable_cost_rmb_t, 2),
        "annual_capacity_kt": round(annual_kt, 1),
        "annual_total_cost_wan_rmb": round(annual_total_cost_wan_rmb, 1),
        "subtotals": {
            "raw_materials_rmb_t": round(raw_materials_rmb_t, 2),
            "energy_rmb_t": round(gas_cost + elec_cost + water_aux_cost, 2),
            "manufacturing_rmb_t": round(manufacturing_rmb_t, 2),
            "environmental_rmb_t": round(environmental_rmb_t, 2),
            "credits_rmb_t": round(steam_credit_rmb + scrap_credit_rmb, 2),
        },
        "items": items,
        "smelter_impact": {
            "net_carbon_kg_t_Al": round(net_c, 2),
            "anode_cost_per_t_al_rmb": round(anode_cost_per_t_al, 1),
            "delta_voltage_mv": round(delta_mv, 1),
            "delta_kwh_per_t_al": round(delta_kwh_t_al, 1),
            "voltage_penalty_rmb_t_al": round(voltage_penalty_rmb_t_al, 1),
            "comprehensive_cost_rmb_t_al": round(comprehensive_cost_rmb_t_al, 1),
            "gross_anode_consumption_kg_t_Al": round(net_c / max(1.0 - econ.smelter_butt_ratio_pct / 100.0, 0.05), 1),
            "butt_return_kg_t_Al": round(net_c / max(1.0 - econ.smelter_butt_ratio_pct / 100.0, 0.05) - net_c, 1),
        },
    }


def compare_mechanistic_scenarios(
    cur_res: FullChainResult,
    cur_econ: Dict[str, Any],
    base_res: FullChainResult,
    base_econ: Dict[str, Any],
) -> Dict[str, Any]:
    """Compute exact What-if deltas between current and baseline scenarios."""
    deltas = {
        "total_cost_rmb_t": round(cur_econ["total_cost_rmb_t"] - base_econ["total_cost_rmb_t"], 2),
        "comprehensive_cost_rmb_t_al": round(
            cur_econ["smelter_impact"]["comprehensive_cost_rmb_t_al"]
            - base_econ["smelter_impact"]["comprehensive_cost_rmb_t_al"],
            1,
        ),
        "babd_g_cm3": round(cur_res.kpis["babd_g_cm3"] - base_res.kpis["babd_g_cm3"], 4),
        "gabd_g_cm3": round(cur_res.kpis["gabd_g_cm3"] - base_res.kpis["gabd_g_cm3"], 4),
        "electrical_resistivity_uOhm_m": round(
            cur_res.kpis["electrical_resistivity_uOhm_m"] - base_res.kpis["electrical_resistivity_uOhm_m"], 2
        ),
        "compressive_strength_MPa": round(
            cur_res.kpis["compressive_strength_MPa"] - base_res.kpis["compressive_strength_MPa"], 2
        ),
        "co2_reactivity_residue_pct": round(
            cur_res.kpis["co2_reactivity_residue_pct"] - base_res.kpis["co2_reactivity_residue_pct"], 2
        ),
        "air_reactivity_residue_pct": round(
            cur_res.kpis["air_reactivity_residue_pct"] - base_res.kpis["air_reactivity_residue_pct"], 2
        ),
        "baking_crack_damage_index": round(
            cur_res.kpis["baking_crack_damage_index"] - base_res.kpis["baking_crack_damage_index"], 3
        ),
        "net_carbon_kg_t_Al": round(cur_res.kpis["net_carbon_kg_t_Al"] - base_res.kpis["net_carbon_kg_t_Al"], 2),
        "natural_gas_Nm3_per_t": round(
            cur_res.kpis["natural_gas_Nm3_per_t"] - base_res.kpis["natural_gas_Nm3_per_t"], 2
        ),
    }
    return {"deltas": deltas}


def _use_batch_kneader(cfg: FullChainConfig) -> FullChainConfig:
    cfg.kneader_cooler.kneader_type = "batch_sigma_kneader"
    cfg.kneader_cooler.batch_charge_kg = 2500.0
    cfg.kneader_cooler.t_dry_mix_min = 8.0
    cfg.kneader_cooler.t_wet_knead_min = 35.0
    cfg.kneader_cooler.N_blade_fast_rpm = 24.0
    cfg.kneader_cooler.fill_degree = 0.65
    cfg.kneader_cooler.T_jacket_C = 176.0
    return cfg


def _build_presets() -> Dict[str, Dict[str, Any]]:
    # 1. Standard Healthy
    c1 = _use_batch_kneader(FullChainConfig())
    c1.baghouse_dosing.dosing_mode = "loss_in_weight_feeder"
    c1.pitch.actual_new_pitch_paste_wt_pct = 14.95
    c1.preheater.T_preheat_meas_C = 158.0
    e1 = EconomicConfig()

    # 2. Purchased CPC + VRM + Loss-in-weight
    c2 = _use_batch_kneader(FullChainConfig(coke_source_mode="purchased_cpc"))
    c2.grinding_op.mill_type = "vertical_roller_mill"
    c2.grinding_op.Q_air_m3_h = 28000.0
    c2.baghouse_dosing.dosing_mode = "loss_in_weight_feeder"
    c2.pitch.actual_new_pitch_paste_wt_pct = 14.70
    e2 = EconomicConfig()

    # 3. Bimodal Under-Calcined Trap + High-Na Dirty Butt
    c3 = _use_batch_kneader(FullChainConfig())
    c3.green_coke.moisture_wt_pct = 8.5
    c3.green_coke.d_p_mean_mm = 6.2
    c3.green_coke.fines_lt_1mm_pct = 18.0
    c3.calciner_op.M_dis_kg_h = 132.0
    c3.calciner_op.T_flue_2_C = 1310.0
    c3.calciner_op.T_flue_8_C = 1100.0
    c3.calciner_geom.R_fouling = 0.008
    c3.calciner_geom.wall_slip_factor = 0.30
    c3.baghouse_streams.butt_stream_enabled = True
    c3.baghouse_streams.Na_butt_dust_ppm = 2400.0
    c3.scrap_props.Na_butt_ppm = 1350.0
    c3.scrap_props.spent_butt_ratio = 0.5
    c3.pitch.actual_new_pitch_paste_wt_pct = 14.85
    e3 = EconomicConfig(green_coke_price_rmb_t=2050.0, butts_price_rmb_t=2750.0)

    # 4. High Sulfur Puffing + Rotary Valve Flushing Spike
    c4 = _use_batch_kneader(FullChainConfig())
    c4.green_coke.S_db_wt_pct = 3.8
    c4.green_coke.V_ppm = 520.0
    c4.green_coke.Ni_ppm = 260.0
    c4.baghouse_dosing.dosing_mode = "rotary_valve_silo"
    c4.baghouse_state_mode = "flushing_spike"
    c4.pitch.actual_new_pitch_paste_wt_pct = 15.10
    e4 = EconomicConfig(green_coke_price_rmb_t=1820.0)

    # 5. Atmospheric Forming + Over-Pitch Water Glaze Burst
    c5 = _use_batch_kneader(FullChainConfig())
    c5.baghouse_dosing.dosing_mode = "loss_in_weight_feeder"
    c5.pitch.actual_new_pitch_paste_wt_pct = 16.35
    c5.vibro_op.vacuum_enabled = False
    c5.vibro_op.target_vacuum_abs_kPa = 101.3
    c5.green_cooling.cooling_mode = "water_immersion"
    c5.green_cooling.T_water_C = 22.0
    c5.baking_op.ramp_250_550_C_h = 14.5
    e5 = EconomicConfig()

    # 6. Summer Natural Air Cooling + Top Layer Thin Cover + High Leakage
    c6 = _use_batch_kneader(FullChainConfig())
    c6.baghouse_dosing.dosing_mode = "loss_in_weight_feeder"
    c6.pitch.actual_new_pitch_paste_wt_pct = 14.90
    c6.green_cooling.cooling_mode = "air_cooling"
    c6.green_cooling.air_cooling_type = "natural_yard"
    c6.green_cooling.T_ambient_air_C = 36.0
    c6.green_cooling.T_yard_ambient_C = 38.0
    c6.green_cooling.t_air_cool_h = 10.0
    c6.baking_op.pit_layer_position = "top"
    c6.baking_op.top_cover_thickness_mm = 110.0
    c6.baking_op.air_leakage_pct = 26.0
    e6 = EconomicConfig()

    return {
        "standard_healthy": {
            "name": "标准罐式炉稳产基线 (抽真空+水冷+1200°C)",
            "description": "生焦罐式炉稳定煅烧 + 失重秤稳流 + 40级CPM闭环最佳沥青 + 抽真空成型 + 规范水冷。",
            "config": full_chain_config_to_dict(c1),
            "economics": _to_json_safe(e1),
        },
        "purchased_cpc_vrm": {
            "name": "外购煅后焦直投方案",
            "description": "跳过罐式炉煅烧，直接录入外购煅后焦检斤指标；立磨制粉 + 失重秤稳流给料。",
            "config": full_chain_config_to_dict(c2),
            "economics": _to_json_safe(e2),
        },
        "bimodal_undercalc_trap": {
            "name": "低价过拉罐（罐心欠烧双峰 + 高钠残极陷阱）",
            "description": "高排料过拉罐导致罐心真密度双峰与后收缩，叠加未清理残极钠富集毒化基质。",
            "config": full_chain_config_to_dict(c3),
            "economics": _to_json_safe(e3),
        },
        "high_sulfur_puffing_flushing": {
            "name": "经济高硫焦爆米花 + 叶轮冲仓风险方案",
            "description": "3.8%高硫生焦热解膨胀，叠加刚性叶轮收尘冲仓波峰引发的配料失稳与高脱硫负荷。",
            "config": full_chain_config_to_dict(c4),
            "economics": _to_json_safe(e4),
        },
        "atm_forming_overpitch_glaze": {
            "name": "常压成型 + 过沥青水冷釉封涨裂工况",
            "description": "取消抽真空并过量配入16.35%沥青，遇冷水槽釉封并在14.5°C/h快升温焙烧期鼓包裂纹。",
            "config": full_chain_config_to_dict(c5),
            "economics": _to_json_safe(e5),
        },
        "summer_air_cooling_top_pit": {
            "name": "夏季自然空冷 + 焙烧顶层薄覆盖漏风工况",
            "description": "36°C夏季空冷引发堆垛蠕变与PAH逸散，同时焙烧顶层110mm薄覆盖+26%漏风造成欠焙烧。",
            "config": full_chain_config_to_dict(c6),
            "economics": _to_json_safe(e6),
        },
    }


MECHANISTIC_PRESETS: Dict[str, Dict[str, Any]] = _build_presets()


def get_default_mechanistic_config() -> FullChainConfig:
    return full_chain_config_from_dict(MECHANISTIC_PRESETS["standard_healthy"]["config"])


def optimize_mechanistic_pitch(
    cfg: FullChainConfig,
    econ: Optional[EconomicConfig] = None,
) -> Dict[str, Any]:
    """Sweep pitch ratio around Stage 04 3D CPM closure to minimize smelter comprehensive cost subject to YS/T 285."""
    econ = econ or EconomicConfig()
    stage_cache: Dict[Any, Any] = {}
    base_res = run_full_chain(cfg, stage_cache=stage_cache)
    cpm_opt = base_res.stage04_proportioning.optimal_new_pitch_paste_wt_pct

    lo = max(11.5, cpm_opt - 0.80)
    hi = min(18.0, cpm_opt + 0.80)
    grid = [round(lo + (hi - lo) * i / 16.0, 2) for i in range(17)]
    if round(cpm_opt, 2) not in grid:
        grid.append(round(cpm_opt, 2))

    best_score = 1e18
    best_cfg = cfg
    best_res = base_res
    best_econ: Optional[Dict[str, Any]] = None
    best_feasible = False

    for p_val in grid:
        cand = deepcopy(cfg)
        cand.pitch.actual_new_pitch_paste_wt_pct = float(p_val)
        res = run_full_chain(cand, stage_cache=stage_cache)
        econ_res = compute_mechanistic_economics(cand, res, econ)

        penalty = 0.0
        for spec in YS_285_BATCH_SPECS:
            v = res.kpis[spec.key]
            if spec.min_val is not None and v < spec.min_val:
                penalty += 2500.0 * ((spec.min_val - v) / max(abs(spec.min_val), 1.0)) + 200.0
            if spec.max_val is not None and v > spec.max_val:
                penalty += 2500.0 * ((v - spec.max_val) / max(abs(spec.max_val), 1.0)) + 200.0

        score = econ_res["smelter_impact"]["comprehensive_cost_rmb_t_al"] + penalty
        if score < best_score:
            best_score = score
            best_cfg = cand
            best_res = res
            best_econ = econ_res
            best_feasible = penalty == 0.0

    rec_pitch = best_cfg.pitch.actual_new_pitch_paste_wt_pct
    msg = (
        f"40级CPM理论最佳需用量 {cpm_opt:.2f}%，全链路寻优推荐新沥青配比 {rec_pitch:.2f}%（"
        + ("满足全部YS/T 285质量底线，电解综合成本最优）。" if best_feasible else "已取综合惩罚最小折中点，请同时关注上游配料或焙烧风险灯）。")
    )
    return {
        "recommended_pitch_pct": round(rec_pitch, 2),
        "optimal_cpm_pitch_pct": round(cpm_opt, 2),
        "feasible": best_feasible,
        "config": full_chain_config_to_dict(best_cfg),
        "result": serialize_full_chain_result(best_res),
        "economics": best_econ,
        "message": msg,
    }


def compute_batch_economics_summary(
    cfg: FullChainConfig,
    rep: BatchSimulationReport,
    econ: Optional[EconomicConfig] = None,
) -> Dict[str, Any]:
    """Summarize economic impact of batch yield and mean/P95 resistivity/net-C degradation."""
    econ = econ or EconomicConfig()
    nom_econ = compute_mechanistic_economics(cfg, rep.nominal_result, econ)
    nom_cost = nom_econ["total_cost_rmb_t"]

    yield_pct = max(50.0, rep.batch_qualified_yield_pct)
    # Extra scrap downgrade penalty when true batch yield drops below 98%
    batch_defect_frac = max(0.0, (100.0 - yield_pct) / 100.0)
    extra_reject_penalty = batch_defect_frac * max(0.0, nom_cost - econ.reject_scrap_value_rmb_t) * 0.65

    net_c_mean = rep.metric_stats["net_carbon_kg_t_Al"].mean
    res_mean = rep.metric_stats["electrical_resistivity_uOhm_m"].mean
    batch_anode_cost_t = nom_cost + extra_reject_penalty

    anode_cost_t_al = (net_c_mean / 1000.0) * batch_anode_cost_t
    delta_mv = _anode_carbon_drop_delta_mv(res_mean, econ)
    volt_pen = 3.17 * delta_mv * econ.smelter_electricity_rmb_kwh
    batch_smelter_cost = anode_cost_t_al + volt_pen
    nom_smelter_cost = nom_econ["smelter_impact"]["comprehensive_cost_rmb_t_al"]

    return {
        "nominal_anode_cost_rmb_t": round(nom_cost, 2),
        "batch_effective_anode_cost_rmb_t": round(batch_anode_cost_t, 2),
        "extra_reject_cost_rmb_t": round(extra_reject_penalty, 2),
        "nominal_smelter_cost_rmb_t_al": round(nom_smelter_cost, 1),
        "batch_mean_smelter_cost_rmb_t_al": round(batch_smelter_cost, 1),
        "smelter_cost_drift_rmb_t_al": round(batch_smelter_cost - nom_smelter_cost, 1),
    }
