import {
  renderMechanisticPFD,
  renderQualityRadar,
  renderCalcinerRadialProfile,
  renderPsd40Chart,
  renderPitchViscosityCurve,
  renderVerticalDensitySaddle,
  renderBakingThermalCurve,
  renderCostWaterfall,
  renderBatchHistogram,
  renderVariancePareto,
} from "/charts.js";
import { KB_CHAPTERS } from "/kb_data.js";

const state = {
  presets: {},
  specs: [],
  defaultSpecs: [],
  provenanceLedger: [],
  riskGlossary: {},
  config: null,
  economicsConfig: null,
  result: null,
  economics: null,
  baselineConfig: null,
  baselineEconomicsConfig: null,
  baselineResult: null,
  baselineEconomics: null,
  uncertainties: [],
  correlations: [],
  qcConfig: null,
  sigmaReport: null,
  lhsReport: null,
  batchEconSummary: null,
  kbCategory: "all",
  kbQuery: "",
  kbActiveId: "kb-00",
  debounceTimer: null,
};

function getByPath(obj, path) {
  return path.split(".").reduce((acc, k) => (acc !== undefined && acc !== null ? acc[k] : undefined), obj);
}

function setByPath(obj, path, value) {
  const keys = path.split(".");
  let cur = obj;
  for (let i = 0; i < keys.length - 1; i++) {
    cur = cur[keys[i]];
  }
  cur[keys[keys.length - 1]] = value;
}

function cloneJson(obj) {
  return JSON.parse(JSON.stringify(obj));
}

function showBanner(text, isWarn = false) {
  const el = document.getElementById("statusBanner");
  el.textContent = text;
  el.classList.remove("hidden", "warn");
  if (isWarn) el.classList.add("warn");
}

function hideBanner() {
  document.getElementById("statusBanner").classList.add("hidden");
}

function switchTab(navId, tabName) {
  const nav = document.getElementById(navId);
  const panel = nav.closest(".panel");
  nav.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === tabName);
  });
  panel.querySelectorAll(".tab-pane").forEach((pane) => {
    pane.classList.toggle("active", pane.id === `tab-${tabName}`);
  });
}

function updateDynamicSectionVisibility() {
  const isPurchased = state.config.coke_source_mode === "purchased_cpc";
  document.getElementById("greenCokePane").classList.toggle("hidden", isPurchased);
  document.getElementById("purchasedCpcPane").classList.toggle("hidden", !isPurchased);
  document.getElementById("cokeModeHint").textContent = isPurchased
    ? "当前跳过 Stage 01 罐式煅烧，直接使用外购煅后焦检斤真密度、气孔率、微晶 Lc 与微量元素指标。"
    : "生石油焦经罐式煅烧炉 2D 移动床多相热解后直接输出真密度、微晶 Lc、气孔率与电化学活性。";

  const isAir = state.config.green_cooling.cooling_mode === "air_cooling";
  document.getElementById("waterCoolingFields").classList.toggle("hidden", isAir);
  document.getElementById("airCoolingFields").classList.toggle("hidden", !isAir);

  const isLabVisc = state.config.pitch.viscosity_mode === "lab_two_point";
  document.getElementById("labViscosityFields").classList.toggle("hidden", !isLabVisc);

  const isBatchKneader = state.config.kneader_cooler.kneader_type === "batch_sigma_kneader";
  document.getElementById("batchKneaderFields").classList.toggle("hidden", !isBatchKneader);
  const contEl = document.getElementById("contKneaderFields");
  if (contEl) contEl.classList.toggle("hidden", isBatchKneader);
}

function updateRecipeLabels() {
  const rw = state.config.recipe_weights;
  const sum =
    Number(rw.wt_coarse_coke_pct) +
    Number(rw.wt_medium_coke_pct) +
    Number(rw.wt_fine_coke_pct) +
    Number(rw.wt_mill_fines_pct) +
    Number(rw.wt_baghouse_dust_pct) +
    Number(rw.wt_green_scrap_pct) +
    Number(rw.wt_baked_scrap_pct);
  const note = document.getElementById("recipeSumNote");
  if (Math.abs(sum - 100.0) > 0.15) {
    note.textContent = `当前七路骨料合计: ${sum.toFixed(1)}%（模拟时按比例自动归一化，建议点击右侧按钮归一化）`;
    note.classList.add("warn");
  } else {
    note.textContent = `当前七路骨料合计: ${sum.toFixed(1)}%（已归一化闭合）`;
    note.classList.remove("warn");
  }
  document.getElementById("lbl_pitch_ratio").textContent = `${Number(state.config.pitch.actual_new_pitch_paste_wt_pct).toFixed(2)}%`;
}

function syncInputsFromState() {
  document.querySelectorAll("[data-path]").forEach((el) => {
    const val = getByPath(state.config, el.dataset.path);
    if (val === undefined) return;
    if (el.type === "checkbox") {
      el.checked = Boolean(val);
    } else {
      el.value = val === null ? "" : val;
    }
  });
  document.querySelectorAll("[data-econ]").forEach((el) => {
    const val = state.economicsConfig[el.dataset.econ];
    if (val !== undefined && val !== null) el.value = val;
  });
  updateDynamicSectionVisibility();
  updateRecipeLabels();
}

function formatDelta(delta, unit, betterDir, decimals = 2) {
  if (delta === undefined || delta === null) return { text: "", cls: "" };
  if (Math.abs(delta) < 1e-6) return { text: `较基线持平 (0 ${unit})`, cls: "" };
  const sign = delta > 0 ? "+" : "";
  const isGood = betterDir === "higher" ? delta > 0 : delta < 0;
  return {
    text: `较基线 ${sign}${delta.toFixed(decimals)} ${unit}`,
    cls: isGood ? "delta-good" : "delta-bad",
  };
}

function checkSpecStatus(key, val) {
  const sp = state.specs.find((s) => s.key === key);
  if (!sp) return "pass";
  if (sp.min_val !== null && sp.min_val !== undefined && val < sp.min_val) return "fail";
  if (sp.max_val !== null && sp.max_val !== undefined && val > sp.max_val) return "fail";
  return "pass";
}

function renderAllSingle(res, econ, comparison, elapsedMs) {
  state.result = res;
  state.economics = econ;

  const k = res.kpis;
  const s01 = res.stage01_calciner;
  const s02 = res.stage02_grinding;
  const s03 = res.stage03_baghouse;
  const s04 = res.stage04_proportioning;
  const s05 = res.stage05_kneading;
  const s06 = res.stage06_forming;
  const s07 = res.stage07_cooling;
  const s08 = res.stage08_baking;
  const mb = econ.mass_balance;
  const eb = econ.energy_balance;

  if (elapsedMs !== undefined && elapsedMs !== null) {
    document.getElementById("simElapsedMs").textContent = elapsedMs.toFixed(1);
  }

  // Pitch beta-resin & multi-temperature viscosity summary + Batch Kneader cycle
  const betaNote = document.getElementById("pitchBetaViscNote");
  const viscModeTag = s05.viscosity_model_label || (s05.viscosity_is_estimated ? "估算（仅软化点单点经验式）" : "标定（三点VFT）");
  betaNote.innerHTML = `β-树脂 (TI-QI): <strong>${s05.beta_resin_wt_pct.toFixed(1)}%</strong> · 黏度 160/180/200°C: <strong>${s05.pitch_visc_160C_mPa_s.toFixed(0)} / ${s05.pitch_visc_180C_mPa_s.toFixed(0)} / ${s05.pitch_visc_200C_mPa_s.toFixed(0)} mPa·s</strong> · <span>${viscModeTag}</span>`;
  betaNote.classList.toggle("warn", s05.beta_resin_wt_pct < 16.0);

  // Stage 02 Grinding summary: geometric vs Blaine SSA + Bond Wi
  const grindNote = document.getElementById("grindingSummaryNote");
  if (grindNote) {
    const wiSrc = s02.bond_wi_source === "measured" ? "实测Wi" : "由HGI换算";
    const geomSsa = s02.geometric_ssa_cm2_g ? Math.round(s02.geometric_ssa_cm2_g) : "--";
    grindNote.innerHTML = `Blaine比表 <strong>${Math.round(s02.blaine_ssa_cm2_g)} cm²/g</strong>（几何外比表 ${geomSsa} cm²/g）· D90 ${s02.D90_um.toFixed(1)} μm · RR均匀度 n=${s02.rosin_rammler_n.toFixed(3)}<br/>` +
      `Bond功指数 Wi=<strong>${(s02.bond_wi_kWh_t || 0).toFixed(2)} kWh/t</strong> (${wiSrc}, F80=${(s02.F80_um || 0).toFixed(0)}→P80=${(s02.P80_um || 0).toFixed(1)} μm) · 总比电耗 <strong>${s02.specific_energy_kWh_t.toFixed(2)} kWh/t</strong> · 铁磨损 +${s02.delta_Fe_wear_ppm.toFixed(1)} ppm`;
  }

  const bkNote = document.getElementById("batchKneaderThroughputNote");
  if (s05.kneader_type_used === "batch_sigma_kneader") {
    bkNote.innerHTML = `单锅周期: <strong>${s05.batch_cycle_time_min.toFixed(1)} min</strong> (干+湿+加排料) · 单锅产能: <strong>${s05.kneader_throughput_t_h.toFixed(2)} t/h</strong> · 填充率 ${(state.config.kneader_cooler.fill_degree * 100).toFixed(0)}%`;
    bkNote.classList.toggle("warn", state.config.kneader_cooler.fill_degree > 0.76);
  }

  // Pitch Advice Box
  const adviceBox = document.getElementById("pitchAdviceBox");
  const ex = s04.pitch_excess_wt_pct;
  adviceBox.innerHTML = `40级CPM三维最佳新沥青需用量: <strong>${s04.optimal_new_pitch_paste_wt_pct.toFixed(2)}%</strong>（当前余量 ${ex >= 0 ? "+" : ""}${ex.toFixed(2)}%，浸润渗透率 ${s05.pore_infiltration_efficiency_pct.toFixed(1)}%）`;
  adviceBox.classList.toggle("warn", Math.abs(ex) > 0.35);

  // KPI Strip
  document.getElementById("kpiCost").textContent = `${econ.total_cost_rmb_t.toFixed(1)} 元/t`;
  document.getElementById("kpiCostSub").textContent = `现金成本 ${econ.cash_variable_cost_rmb_t.toFixed(1)} 元/t · 年产值成本 ${(econ.annual_total_cost_wan_rmb / 10000).toFixed(2)} 亿元`;

  document.getElementById("kpiBabd").textContent = `${k.babd_g_cm3.toFixed(4)} / ${k.gabd_g_cm3.toFixed(4)}`;
  document.getElementById("kpiBabdSub").textContent = `体缩 ${s08.vol_shrinkage_pct >= 0 ? "+" : ""}${s08.vol_shrinkage_pct.toFixed(2)}% · 总气孔 ${s08.baked_total_porosity_pct.toFixed(1)}%`;

  document.getElementById("kpiRes").textContent = `${k.electrical_resistivity_uOhm_m.toFixed(1)} μΩ·m`;
  document.getElementById("kpiResSub").textContent = `抗压 ${k.compressive_strength_MPa.toFixed(1)} MPa · 透气度 ${k.air_permeability_nPm.toFixed(2)} nPm`;

  document.getElementById("kpiReact").textContent = `${k.co2_reactivity_residue_pct.toFixed(1)}% / ${k.air_reactivity_residue_pct.toFixed(1)}%`;
  document.getElementById("kpiReactSub").textContent = `CO₂掉渣率 ${s08.co2_dusting_pct.toFixed(2)}% · 熟块Na ${res.baked_chemistry ? Math.round(res.baked_chemistry.Na_ppm) : "--"} ppm`;

  // Screening result summary
  const scr = res.stage00_screening;
  const sup = res.screening_supply || {};
  const scrBox = document.getElementById("screenResultBox");
  if (scr) {
    const sgn = (v) => (v >= 0 ? "+" : "") + Number(v).toFixed(2);
    scrBox.innerHTML = `筛分给料 ${scr.screen_feed_t.toFixed(1)} t · 循环负荷 ${scr.circulating_load_pct.toFixed(1)}% · 产品 ${scr.product_total_t.toFixed(1)} t（粉尘进收尘 ${scr.dust_to_baghouse_t.toFixed(2)} t）<br/>` +
      `筛分效率：粗 <strong>${scr.screening_efficiency_pct.coarse.toFixed(1)}%</strong> / 中 <strong>${scr.screening_efficiency_pct.medium.toFixed(1)}%</strong> / 细 <strong>${scr.screening_efficiency_pct.fine.toFixed(1)}%</strong> · 细仓 d50 ${scr.fine_bin_d50_um.toFixed(0)} μm<br/>` +
      `供需差额 (t)：粗仓 ${sgn(sup.surplus_a_t)} / 中仓 ${sgn(sup.surplus_b_t)} / 细仓 ${sgn(sup.surplus_c_t)} · 磨粉给料从细仓抽取 <strong>${Number(sup.mill_draw_from_c_pct).toFixed(1)}%</strong>`;
    const deficit = [sup.surplus_a_t, sup.surplus_b_t, sup.surplus_c_t].some((v) => v < -0.01 * scr.product_total_t);
    scrBox.classList.toggle("warn", deficit);
  }

  const nFlags = res.all_risk_flags.length;
  document.getElementById("kpiCrack").textContent = `${k.baking_crack_damage_index.toFixed(2)} (${nFlags}项告警)`;
  document.getElementById("kpiCrackSub").textContent = `层裂比 ${k.lamination_stress_ratio.toFixed(3)} · 蒸汽/焦油压 ${s08.max_steam_pressure_kPa.toFixed(0)}/${s08.max_tar_pressure_kPa.toFixed(0)} kPa`;

  document.getElementById("kpiNetC").textContent = `${k.net_carbon_kg_t_Al.toFixed(1)} kg/t-Al`;
  document.getElementById("kpiNetCSub").textContent = `电解综合成本 ${econ.smelter_impact.comprehensive_cost_rmb_t_al.toFixed(0)} 元/t-Al`;

  // Deltas
  const dMap = comparison ? comparison.deltas : null;
  const applyDelta = (id, key, unit, dir, dec) => {
    const el = document.getElementById(id);
    if (!dMap || dMap[key] === undefined) {
      el.textContent = "";
      el.className = "kpi-delta";
      return;
    }
    const fmt = formatDelta(dMap[key], unit, dir, dec);
    el.textContent = fmt.text;
    el.className = `kpi-delta ${fmt.cls}`;
  };
  applyDelta("kpiCostDelta", "total_cost_rmb_t", "元/t", "lower", 1);
  applyDelta("kpiBabdDelta", "babd_g_cm3", "g/cm³", "higher", 4);
  applyDelta("kpiResDelta", "electrical_resistivity_uOhm_m", "μΩ·m", "lower", 1);
  applyDelta("kpiReactDelta", "co2_reactivity_residue_pct", "%", "higher", 2);
  applyDelta("kpiCrackDelta", "baking_crack_damage_index", "", "lower", 3);
  applyDelta("kpiNetCDelta", "comprehensive_cost_rmb_t_al", "元/t-Al", "lower", 1);

  // Overall Spec Badge
  const failedSpecs = state.specs.filter((sp) => checkSpecStatus(sp.key, k[sp.key]) === "fail");
  const badgeEl = document.getElementById("overallGradeBadge");
  if (failedSpecs.length === 0 && nFlags === 0) {
    badgeEl.textContent = "YS/T 285 全项达标 · 8工序全绿灯";
    badgeEl.className = "overall-badge badge-pass";
  } else if (failedSpecs.length === 0) {
    badgeEl.textContent = `YS/T 285 达标 · 工艺风险提示 (${nFlags})`;
    badgeEl.className = "overall-badge badge-warn";
  } else {
    badgeEl.textContent = `质量超标 (${failedSpecs.length}项) · 风险告警 (${nFlags})`;
    badgeEl.className = "overall-badge badge-fail";
  }

  // PFD
  renderMechanisticPFD(document.getElementById("pfdContainer"), res, econ, state.riskGlossary, (tab, sec) => {
    switchTab("paramTabsNav", tab);
    if (sec) {
      const target = document.getElementById(sec);
      if (target) target.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  });

  // Tab 1: Diagnostics & Specs
  renderQualityRadar(document.getElementById("radarChartContainer"), res);

  const chem = res.baked_chemistry || {};
  const fmtC = (v, d) => (v === undefined || v === null ? "--" : Number(v).toFixed(d));
  const chemItems = [
    ["熟块灰分", `${fmtC(chem.Ash_wt_pct, 3)}%`],
    ["熟块硫 S", `${fmtC(chem.S_wt_pct, 2)}%`],
    ["熟块 Na", `${fmtC(chem.Na_ppm, 0)} ppm`],
    ["熟块 Ca", `${fmtC(chem.Ca_ppm, 0)} ppm`],
    ["熟块 V", `${fmtC(chem.V_ppm, 0)} ppm`],
    ["熟块 Ni", `${fmtC(chem.Ni_ppm, 0)} ppm`],
    ["熟块 Fe", `${fmtC(chem.Fe_ppm, 0)} ppm`],
    ["熟块 Si", `${fmtC(chem.Si_ppm, 0)} ppm`],
    ["熟块 F", `${fmtC(chem.F_ppm, 0)} ppm`],
    ["入炉残余水", `${s07.moisture_into_baking_wt_pct.toFixed(3)}%`],
  ];
  document.getElementById("chemistryGrid").innerHTML = chemItems
    .map(([ck, cv]) => `<div class="chem-item"><div class="ck">${ck}</div><div class="cv">${cv}</div></div>`)
    .join("");

  const diagList = document.getElementById("diagnosticsList");
  if (res.all_risk_flags.length === 0) {
    diagList.innerHTML = `<div class="diag-item diag-pass"><strong>全厂 8 工序均无风险告警</strong>工艺曲线、粒子堆积与热质传递处于受控稳态窗口。</div>`;
  } else {
    diagList.innerHTML = res.all_risk_flags
      .map((full) => {
        const [stName, code] = full.split(":");
        const g = state.riskGlossary[code] || { level: "warn", title: code, advice: "请核查对应工段运行参数。" };
        const cls = g.level === "fail" ? "diag-fail" : "diag-warn";
        return `<div class="diag-item ${cls}"><strong>[${stName}] ${g.title}</strong>${g.advice}</div>`;
      })
      .join("");
  }

  const ciMap = res.output_confidence || {};
  const specTbody = document.querySelector("#qualitySpecTable tbody");
  specTbody.innerHTML = state.specs
    .map((sp, idx) => {
      const val = k[sp.key];
      const st = checkSpecStatus(sp.key, val);
      const dec = sp.key.includes("babd") || sp.key.includes("lamination") ? 4 : 2;
      const ci = ciMap[sp.key];
      const ciHtml = ci
        ? `<span class="ci-band">[${Number(ci.ci_low).toFixed(dec)} ~ ${Number(ci.ci_high).toFixed(dec)}]</span>`
        : "";
      const provHtml = ci
        ? `<span class="prov-tag" title="来源: ${escapeHtml(ci.source)}">${escapeHtml(ci.nature)} · 置信:${escapeHtml(ci.confidence)}</span>`
        : "--";
      let limInputHtml = "--";
      if (sp.min_val !== null && sp.min_val !== undefined) {
        limInputHtml = `<span class="spec-lim-wrap">≥ <input type="number" step="any" class="spec-lim-input" data-spec-idx="${idx}" data-spec-dir="min" value="${sp.min_val}" /></span>`;
      } else if (sp.max_val !== null && sp.max_val !== undefined) {
        limInputHtml = `<span class="spec-lim-wrap">≤ <input type="number" step="any" class="spec-lim-input" data-spec-idx="${idx}" data-spec-dir="max" value="${sp.max_val}" /></span>`;
      }
      let dCell = "--";
      if (dMap && dMap[sp.key] !== undefined) {
        const dv = dMap[sp.key];
        const sign = dv > 0 ? "+" : "";
        dCell = `${sign}${dv}`;
      }
      return `<tr>
        <td>${sp.name}</td>
        <td class="num"><strong>${Number(val).toFixed(dec)}</strong>${ciHtml}</td>
        <td>${sp.unit}</td>
        <td>${provHtml}</td>
        <td>${limInputHtml}</td>
        <td><span class="status-tag ${st === "pass" ? "tag-pass" : "tag-fail"}">${st === "pass" ? "合格" : "超标"}</span></td>
        <td class="num">${dCell}</td>
      </tr>`;
    })
    .join("");

  specTbody.querySelectorAll(".spec-lim-input").forEach((inp) => {
    inp.addEventListener("change", (e) => {
      const idx = Number(e.target.dataset.specIdx);
      const dir = e.target.dataset.specDir;
      const num = Number(e.target.value);
      if (Number.isNaN(num)) return;
      if (dir === "min") state.specs[idx].min_val = num;
      else state.specs[idx].max_val = num;
      renderAllSingle(state.result, state.economics, comparison, null);
    });
  });

  // P3 Thermomechanical & Crystallite Performance Grid with 90% CIs
  const tmEl = document.getElementById("thermoMechGrid");
  if (tmEl) {
    const fmtCi = (key, val, dec, unit) => {
      const ci = ciMap[key];
      const band = ci ? `<span class="ci-band">90%区间 [${Number(ci.ci_low).toFixed(dec)}–${Number(ci.ci_high).toFixed(dec)}] · ${ci.nature}(${ci.confidence})</span>` : "";
      return `${Number(val).toFixed(dec)} ${unit}${band}`;
    };
    const tmItems = [
      ["热膨胀系数 CTE (20–300°C)", fmtCi("cte_20_300C_1e6_K", s08.cte_20_300C_1e6_K ?? 3.85, 2, "×10⁻⁶/K")],
      ["室温热导率 k", fmtCi("thermal_conductivity_W_mK", s08.thermal_conductivity_W_mK ?? 4.3, 2, "W/(m·K)")],
      ["静态弹性模量 E", fmtCi("elastic_modulus_GPa", s08.elastic_modulus_GPa ?? 10.9, 2, "GPa")],
      ["抗热震参数 R", fmtCi("thermal_shock_R_W_m", s08.thermal_shock_R_W_m ?? 490, 0, "W/m")],
      ["熟块平均微晶 Lc", fmtCi("baked_Lc_nm", s08.baked_Lc_nm ?? 2.63, 3, "nm")],
      ["煅后焦 VBD / 弹丸焦", `${s01.rho_vbd_g_cm3.toFixed(3)} g/cm³ / ${(s01.shot_coke_pct || 0).toFixed(1)}%<span class="ci-band">煅后焦 CTE ${(s01.coke_cte_1e6_K || 3.75).toFixed(2)}×10⁻⁶/K</span>`],
    ];
    tmEl.innerHTML = tmItems
      .map(([ck, cv]) => `<div class="chem-item"><div class="ck">${ck}</div><div class="cv">${cv}</div></div>`)
      .join("");
  }

  // Tab 2: Profiles
  const isPurchased = res.coke_source_mode === "purchased_cpc";
  const tCoreShow = s01.T_peak_core_C !== undefined ? s01.T_peak_core_C : s01.T_heat_exit_core_C;
  document.getElementById("calcinerProfilePill").textContent = isPurchased
    ? "外购跳过"
    : `罐心峰值 ${tCoreShow.toFixed(0)}°C | 欠烧 ${s01.under_calcined_pct.toFixed(1)}%`;
  renderCalcinerRadialProfile(document.getElementById("calcinerRadialContainer"), s01, isPurchased);

  document.getElementById("psd40Pill").textContent = `紧密度 Φ=${s04.packing_fraction_Phi.toFixed(4)} | 白点 ${s05.white_spot_defect_pct.toFixed(2)}%`;
  renderPsd40Chart(document.getElementById("psd40ChartContainer"), s04, s05);

  document.getElementById("pitchViscPill").textContent = `TI ${state.config.pitch.TI_wt_pct.toFixed(1)}% | QI ${state.config.pitch.QI_wt_pct.toFixed(1)}% | β ${s05.beta_resin_wt_pct.toFixed(1)}%`;
  renderPitchViscosityCurve(document.getElementById("pitchViscCurveContainer"), s05, state.config.pitch);

  const interPor = s06.green_interparticle_porosity_pct !== undefined ? s06.green_interparticle_porosity_pct.toFixed(2) : "--";
  document.getElementById("formingProfilePill").textContent = `底 ${s06.density_bottom_g_cm3.toFixed(4)} / 谷 ${s06.density_saddle_min_g_cm3.toFixed(4)} / 顶 ${s06.density_top_g_cm3.toFixed(4)} | 总孔 ${s06.green_total_porosity_pct.toFixed(1)}% (粒间 ${interPor}%)`;
  renderVerticalDensitySaddle(document.getElementById("saddleChartContainer"), s06);

  const gabdPt = s07.gabd_measurement_point_used === "post_cooling"
    ? `冷却后测量 (自动扣水 ${(s07.water_deducted_for_gabd_kg || 0).toFixed(2)} kg/块 → 干基 ${(s07.gabd_dry_post_cool_g_cm3 || s07.gabd_measured_pre_cool_g_cm3).toFixed(4)} g/cm³)`
    : `入冷却前干态实测 (${s07.gabd_measured_pre_cool_g_cm3.toFixed(4)} g/cm³)`;
  document.getElementById("coolingDiagnosticBox").innerHTML = `
    <div class="smelter-row"><span>生坯 GABD 测量工位与采用值</span><strong>${gabdPt}</strong></div>
    <div class="smelter-row"><span>生坯总孔隙率(真密度) / 颗粒间孔隙率(表观密度)</span><strong>${s06.green_total_porosity_pct.toFixed(2)}% / ${interPor}%</strong></div>
    <div class="smelter-row"><span>冷却介质与模式</span><strong>${s07.cooling_mode === "water_immersion" ? "水槽浸泡水冷" : "空气冷却"}</strong></div>
    <div class="smelter-row"><span>玻璃化温度以下峰值热拉应力 / 急冷冲击指数</span><strong>${(s07.max_quench_stress_MPa || 0).toFixed(2)} MPa / ${s07.quench_thermal_shock_index.toFixed(3)}</strong></div>
    <div class="smelter-row"><span>开孔连通气孔率</span><strong>${s07.open_connected_porosity_pct.toFixed(2)} %</strong></div>
    <div class="smelter-row"><span>冷却槽毛细+冷缩生块吸水增量</span><strong>+${s07.raw_water_uptake_wt_pct.toFixed(3)} % (${s07.raw_water_uptake_kg_per_block.toFixed(2)} kg/块)</strong></div>
    <div class="smelter-row"><span>库区余热自干蒸发效率</span><strong>${s07.self_drying_efficiency_pct.toFixed(1)} %</strong></div>
    <div class="smelter-row"><span>最终带入焙烧炉残余水分</span><strong>${s07.moisture_into_baking_wt_pct.toFixed(3)} %</strong></div>
    <div class="smelter-row"><span>表皮过沥青釉封指数 / 盐分沉积</span><strong>${s07.surface_glaze_seal_index.toFixed(2)} / ${s07.skin_salt_enrichment_ppm.toFixed(1)} ppm</strong></div>
    <div class="smelter-row"><span>冷却+堆垛蠕变总变形</span><strong>${s07.total_dimensional_slump_mm.toFixed(2)} mm</strong></div>
  `;

  // Tab 3: Baking
  document.getElementById("bakingCurvePill").textContent = `全周期 ${s08.total_cycle_hours.toFixed(0)}h | 卸炉芯温 ${s08.T_unload_core_C.toFixed(0)}°C`;
  renderBakingThermalCurve(document.getElementById("bakingThermalContainer"), s08);

  document.getElementById("bakingPressureBox").innerHTML = `
    <div class="smelter-row"><span>有效等温焙烧温度 (EBT) / 芯部峰值</span><strong>${s08.EBT_C.toFixed(1)}°C / ${s08.T_core_peak_C.toFixed(1)}°C</strong></div>
    <div class="smelter-row"><span>250–550°C 排挥发分最大表面-芯部温差</span><strong>${s08.max_dT_devol_C.toFixed(1)} °C</strong></div>
    <div class="smelter-row"><span>预热期内部水蒸气峰值压力</span><strong>${s08.max_steam_pressure_kPa.toFixed(1)} kPa</strong></div>
    <div class="smelter-row"><span>排挥发分期焦油蒸汽内压峰值</span><strong>${s08.max_tar_pressure_kPa.toFixed(1)} kPa</strong></div>
    <div class="smelter-row"><span>焙烧原位有效结焦值 / 干基失重率</span><strong>${s08.effective_coking_value_pct.toFixed(2)}% / ${s08.dry_mass_loss_pct.toFixed(2)}%</strong></div>
    <div class="smelter-row"><span>失重四分项 (热解/残挥/氧化 + 水分)</span><strong>${(s08.loss_pitch_pyrolysis_pct || 0).toFixed(2)} / ${(s08.loss_coke_residual_vm_pct || 0).toFixed(2)} / ${(s08.loss_oxidation_burnoff_pct || 0).toFixed(2)} + ${(s08.loss_moisture_evap_pct || 0).toFixed(2)}%</strong></div>
    <div class="smelter-row"><span>两相固相基质 ρ_s / 粘结焦微晶 Lc</span><strong>${(s08.rho_solid_matrix_uOhm_m || 0).toFixed(1)} μΩ·m / ${(s08.Lc_binder_coke_nm || 0).toFixed(2)} nm</strong></div>
    <div class="smelter-row"><span>冷却/出炉峰值热拉应力 / 裂纹指数 D_crack</span><strong>${(s08.max_baking_thermal_stress_MPa || 0).toFixed(2)} MPa / ${s08.baking_crack_damage_index.toFixed(3)}</strong></div>
  `;

  document.getElementById("bakingEnergyBox").innerHTML = `
    <div class="smelter-row"><span>环式炉净天然气单耗</span><strong>${s08.natural_gas_Nm3_per_t.toFixed(2)} Nm³/t</strong></div>
    <div class="smelter-row"><span>排烟系统未燃焦油逃逸量</span><strong>${s08.unburned_tar_slip_kg_per_t.toFixed(2)} kg/t</strong></div>
    <div class="smelter-row"><span>填充料高温氧化烧损</span><strong>${s08.packing_coke_loss_kg_per_t.toFixed(2)} kg/t</strong></div>
    <div class="smelter-row"><span>阳极体积收缩率 (负值为鼓包膨胀)</span><strong>${s08.vol_shrinkage_pct >= 0 ? "+" : ""}${s08.vol_shrinkage_pct.toFixed(2)} %</strong></div>
    <div class="smelter-row"><span>熟阳极真密度 / 抗折强度 / 熟块 Lc</span><strong>${s08.baked_real_density_g_cm3.toFixed(4)} g/cm³ / ${s08.flexural_strength_MPa.toFixed(2)} MPa / ${(s08.baked_Lc_nm || 0).toFixed(3)} nm</strong></div>
    <div class="smelter-row"><span>CTE / 热导率 k / 抗热震 R</span><strong>${(s08.cte_20_300C_1e6_K || 0).toFixed(2)}×10⁻⁶/K / ${(s08.thermal_conductivity_W_mK || 0).toFixed(2)} W/(m·K) / ${(s08.thermal_shock_R_W_m || 0).toFixed(0)} W/m</strong></div>
    <div class="smelter-row"><span>下游铝电解槽估算吨铝净炭耗</span><strong>${s08.net_carbon_kg_t_Al.toFixed(1)} kg-C/t-Al</strong></div>
  `;

  // Tab 4: Mass & Stage Ledger
  const annKt = econ.annual_capacity_kt;
  document.getElementById("massClosurePill").textContent = `外购原料守恒闭合误差: ${mb.external_closure_error_t.toExponential(1)} t`;
  const mbRows = [
    ["生石油焦采购 (含煅烧挥发与烧损)", mb.m_green_coke_wet_t, "进入01罐式炉（外购模式为0）"],
    ["净煅后焦骨料与细粉消耗 (外购口径)", mb.m_ext_cpc_t, "粗/中1/中2/球磨粉/收尘粉之和"],
    ["外部残极回配投入", mb.m_ext_butts_t, "电解废残极清理破碎回配"],
    ["新改质煤沥青投入", mb.m_ext_pitch_t, "扣减生碎回熔旧沥青后的净新沥青"],
    ["生碎内部循环返料", mb.m_recycled_green_scrap_t, "稳态内循环回配，不计外部采购"],
    ["混捏机毛糊料总吞吐", mb.m_paste_gross_t, "净外购焦+残极+新沥青+内部生碎"],
    ["生阳极入焙烧炉干基总量", mb.m_green_dry_t, `含水入炉湿重 ${mb.m_green_wet_into_baking_t.toFixed(4)} t`],
    ["焙烧废品回收残极", mb.m_baked_reject_t, `焙烧废品率 ${mb.baked_reject_pct.toFixed(2)}%`],
    ["合格熟阳极成品输出", mb.qualified_baked_t, "平台计算基准 (1.000 t)"],
    ["焙烧填充料高温烧损", mb.m_packing_coke_loss_t, "环式炉料箱表面氧化损耗"],
  ];
  document.querySelector("#massBalanceTable tbody").innerHTML = mbRows
    .map(([name, tVal, desc]) => `<tr>
      <td>${name}</td>
      <td class="num">${tVal.toFixed(4)}</td>
      <td class="num">${(tVal * annKt).toFixed(2)}</td>
      <td>${desc}</td>
    </tr>`)
    .join("");

  const stageRows = [
    ["01 煅烧", isPurchased ? "外购煅后焦直投" : `排料 ${state.config.calciner_op.M_dis_kg_h} kg/h`, `RD ${s01.rho_true_mean_g_cm3.toFixed(4)} / 欠烧 ${s01.under_calcined_pct.toFixed(1)}%`, `${eb.elec_calciner_kwh.toFixed(1)} kWh | 蒸汽-${eb.steam_credit_t.toFixed(2)}t`, s01.risk_flags],
    ["01b 筛分", scr ? `m=${state.config.screening.m_fresh_t} t, n=${state.config.screening.n_oversize_return_t} t` : "--", scr ? `筛效 ${scr.screening_efficiency_pct.coarse.toFixed(0)}/${scr.screening_efficiency_pct.medium.toFixed(0)}/${scr.screening_efficiency_pct.fine.toFixed(0)}%` : "--", scr ? `循环负荷 ${scr.circulating_load_pct.toFixed(1)}%` : "--", (res.stage_risk_flags && res.stage_risk_flags.stage01b_screening) || []],
    ["02 磨粉", `${state.config.grinding_op.mill_type === "ball_mill" ? "球磨机" : "立磨VRM"}`, `-75μm ${s02.minus_75um_pct.toFixed(1)}% / 比表 ${Math.round(s02.blaine_ssa_cm2_g)}`, `${eb.elec_grinding_kwh.toFixed(1)} kWh/t`, s02.risk_flags],
    ["03 收尘", `${state.config.baghouse_dosing.dosing_mode}`, `扬尘 ${s03.total_dust_generation_kg_h.toFixed(0)} kg/h / Na ${Math.round(s03.Na_dust_ppm)} ppm`, `沥青冲击 ±${s03.pitch_demand_swing_wt_pct.toFixed(2)}%`, s03.risk_flags],
    ["04 配料", `Φ=${s04.packing_fraction_Phi.toFixed(4)}`, `最佳沥青 ${s04.optimal_new_pitch_paste_wt_pct.toFixed(2)}%`, `过/欠量 ${s04.pitch_excess_wt_pct >= 0 ? "+" : ""}${s04.pitch_excess_wt_pct.toFixed(2)}%`, s04.risk_flags],
    ["05 混捏", s05.kneader_type_used === "batch_sigma_kneader" ? `间歇锅 (干${state.config.kneader_cooler.t_dry_mix_min}+湿${state.config.kneader_cooler.t_wet_knead_min}min)` : (s05.kneader_type_used === "intensive_mixer" ? "强力逆流混捏" : "双轴连续混捏"), `渗透 ${s05.pore_infiltration_efficiency_pct.toFixed(1)}% / 白点 ${s05.white_spot_defect_pct.toFixed(2)}%`, `电耗 ${eb.elec_kneading_kwh.toFixed(1)} kWh/t`, s05.risk_flags],
    ["06 成型", s06.vacuum_enabled ? "抽真空振动" : "常压振动", `GABD ${s06.green_bulk_density_avg_g_cm3.toFixed(4)} / 层裂比 ${s06.lamination_stress_ratio.toFixed(3)}`, `电耗 ${eb.elec_forming_kwh.toFixed(1)} kWh/t`, s06.risk_flags],
    ["07 冷却", s07.cooling_mode === "water_immersion" ? "水槽浸水" : "空气冷却", `入炉水 ${s07.moisture_into_baking_wt_pct.toFixed(3)}% / 釉封 ${s07.surface_glaze_seal_index.toFixed(2)}`, `蠕变 ${s07.total_dimensional_slump_mm.toFixed(2)} mm`, s07.risk_flags],
    ["08 焙烧", `目标 ${state.config.baking_op.T_flue_target_C}°C (${state.config.baking_op.pit_layer_position})`, `EBT ${s08.EBT_C.toFixed(0)}°C / BABD ${s08.babd_g_cm3.toFixed(4)}`, `燃气 ${eb.total_gas_nm3.toFixed(1)} Nm³ / 电 ${eb.elec_baking_kwh.toFixed(1)} kWh`, s08.risk_flags],
  ];
  document.querySelector("#stageLedgerTable tbody").innerHTML = stageRows
    .map(([st, inp, out, ene, flgs]) => {
      const tag = flgs.length === 0 ? `<span class="status-tag tag-pass">正常</span>` : `<span class="status-tag tag-warn">${flgs.length}项预警</span>`;
      return `<tr><td><strong>${st}</strong></td><td>${inp}</td><td>${out}</td><td>${ene}</td><td>${tag}</td></tr>`;
    })
    .join("");

  // Tab 5: Cost Accounting
  renderCostWaterfall(document.getElementById("costChartContainer"), econ);

  const sm = econ.smelter_impact;
  document.getElementById("smelterImpactBox").innerHTML = `
    <div class="smelter-row"><span>估算铝电解净炭耗</span><strong>${sm.net_carbon_kg_t_Al.toFixed(1)} kg-C/t-Al</strong></div>
    <div class="smelter-row"><span>吨铝摊销阳极采购成本</span><strong>${sm.anode_cost_per_t_al_rmb.toFixed(1)} 元/t-Al</strong></div>
    <div class="smelter-row"><span>电阻率引发阳极炭块压降偏移 (ΔV = Δρ·J·L，vs 54 μΩ·m)</span><strong>${sm.delta_voltage_mv >= 0 ? "+" : ""}${sm.delta_voltage_mv.toFixed(1)} mV (${sm.delta_kwh_per_t_al >= 0 ? "+" : ""}${sm.delta_kwh_per_t_al.toFixed(1)} kWh/t-Al)</strong></div>
    <div class="smelter-row"><span>吨铝毛耗 (净耗 + 残极)</span><strong>${sm.gross_anode_consumption_kg_t_Al !== undefined ? sm.gross_anode_consumption_kg_t_Al.toFixed(1) : "--"} kg/t-Al（残极 ${sm.butt_return_kg_t_Al !== undefined ? sm.butt_return_kg_t_Al.toFixed(1) : "--"}）</strong></div>
    <div class="smelter-row"><span>吨铝电耗溢价/节约</span><strong>${sm.voltage_penalty_rmb_t_al >= 0 ? "+" : ""}${sm.voltage_penalty_rmb_t_al.toFixed(1)} 元/t-Al</strong></div>
    <div class="smelter-row"><span>电解铝厂吨铝综合阳极成本</span><strong>${sm.comprehensive_cost_rmb_t_al.toFixed(1)} 元/t-Al</strong></div>
  `;

  document.querySelector("#costTable tbody").innerHTML =
    econ.items
      .map(
        (it) => `<tr>
        <td>${it.category}</td>
        <td>${it.name}</td>
        <td>${it.quantity}</td>
        <td>${it.unit_price}</td>
        <td class="num">${it.cost_rmb_t.toFixed(2)}</td>
        <td class="num">${it.share_pct.toFixed(1)}%</td>
      </tr>`
      )
      .join("") +
    `<tr class="total-row">
      <td colspan="4">吨合格熟阳极完全生产成本 (含折旧、脱硫与蒸汽/残极冲减)</td>
      <td class="num">${econ.total_cost_rmb_t.toFixed(2)}</td>
      <td class="num">100.0%</td>
    </tr>`;

  const whatIfBox = document.getElementById("whatIfBox");
  const whatIfCard = document.getElementById("whatIfTableCard");
  if (!state.baselineResult || !state.baselineEconomics || !dMap) {
    whatIfBox.innerHTML = "尚未锁定基线。点击顶部「设为基线 (What-if)」后，任意修改工艺或配方即可直观对比吨成本与电解净耗变化。";
    whatIfCard.classList.add("hidden");
  } else {
    const dc = dMap.total_cost_rmb_t;
    const dAl = dMap.comprehensive_cost_rmb_t_al;
    whatIfBox.innerHTML = `<strong>What-if 基线已锁定</strong>：当前吨阳极成本较基线 <strong>${dc >= 0 ? "+" : ""}${dc.toFixed(1)} 元/t</strong>，吨铝综合成本 <strong>${dAl >= 0 ? "+" : ""}${dAl.toFixed(1)} 元/t-Al</strong>。`;
    whatIfCard.classList.remove("hidden");

    const br = state.baselineResult;
    const be = state.baselineEconomics;
    const cmpRows = [
      ["吨阳极完全成本 (元/t)", be.total_cost_rmb_t.toFixed(1), econ.total_cost_rmb_t.toFixed(1), dMap.total_cost_rmb_t],
      ["吨铝综合阳极成本 (元/t-Al)", be.smelter_impact.comprehensive_cost_rmb_t_al.toFixed(1), sm.comprehensive_cost_rmb_t_al.toFixed(1), dMap.comprehensive_cost_rmb_t_al],
      ["焙烧体积密度 BABD (g/cm³)", br.kpis.babd_g_cm3.toFixed(4), k.babd_g_cm3.toFixed(4), dMap.babd_g_cm3],
      ["比电阻 (μΩ·m)", br.kpis.electrical_resistivity_uOhm_m.toFixed(1), k.electrical_resistivity_uOhm_m.toFixed(1), dMap.electrical_resistivity_uOhm_m],
      ["抗压强度 (MPa)", br.kpis.compressive_strength_MPa.toFixed(1), k.compressive_strength_MPa.toFixed(1), dMap.compressive_strength_MPa],
      ["CO₂反应性残余率 (%)", br.kpis.co2_reactivity_residue_pct.toFixed(2), k.co2_reactivity_residue_pct.toFixed(2), dMap.co2_reactivity_residue_pct],
      ["环式炉燃气单耗 (Nm³/t)", br.kpis.natural_gas_Nm3_per_t.toFixed(2), k.natural_gas_Nm3_per_t.toFixed(2), dMap.natural_gas_Nm3_per_t],
      ["估算吨铝净炭耗 (kg-C/t-Al)", br.kpis.net_carbon_kg_t_Al.toFixed(1), k.net_carbon_kg_t_Al.toFixed(1), dMap.net_carbon_kg_t_Al],
    ];
    document.querySelector("#whatIfTable tbody").innerHTML = cmpRows
      .map(([lbl, bv, cv, dv]) => `<tr><td>${lbl}</td><td class="num">${bv}</td><td class="num">${cv}</td><td class="num">${dv >= 0 ? "+" : ""}${dv}</td></tr>`)
      .join("");
  }
}

async function runSingleSimulation() {
  const payload = {
    config: state.config,
    economics: state.economicsConfig,
    baseline_config: state.baselineConfig,
    baseline_economics: state.baselineEconomicsConfig,
  };
  const resp = await fetch("/api/mechanistic/simulate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await resp.json();
  if (!resp.ok) {
    showBanner(`模拟错误: ${data.error || resp.statusText}`, true);
    return;
  }
  hideBanner();
  renderAllSingle(data.result, data.economics, data.comparison, data.elapsed_ms);
}

function scheduleSingleSimulation() {
  clearTimeout(state.debounceTimer);
  state.debounceTimer = setTimeout(runSingleSimulation, 150);
}

function renderUncertaintyTable() {
  const tbody = document.querySelector("#uncertaintyTable tbody");
  tbody.innerHTML = state.uncertainties
    .map(
      (u, idx) => `<tr>
      <td><input type="checkbox" class="unc-en" data-idx="${idx}" ${u.enabled !== false ? "checked" : ""} /></td>
      <td>${u.label}</td>
      <td>${u.dist_type}</td>
      <td class="num"><input type="number" step="any" class="unc-std" data-idx="${idx}" value="${u.std}" /></td>
    </tr>`
    )
    .join("");

  tbody.querySelectorAll(".unc-en").forEach((cb) => {
    cb.addEventListener("change", (e) => {
      state.uncertainties[Number(e.target.dataset.idx)].enabled = e.target.checked;
    });
  });
  tbody.querySelectorAll(".unc-std").forEach((inp) => {
    inp.addEventListener("change", (e) => {
      state.uncertainties[Number(e.target.dataset.idx)].std = Math.max(0.0, Number(e.target.value) || 0.0);
    });
  });
}

function buildEffectiveUncertainties() {
  return state.uncertainties
    .filter((u) => u.enabled !== false)
    .map((u) => {
      const copy = cloneJson(u);
      if (copy.param_path !== "dynamic_baghouse_flushing" && copy.param_path !== "pit_layer_stratification") {
        const cur = getByPath(state.config, copy.param_path);
        if (cur !== undefined && cur !== null) {
          copy.mean = Math.min(copy.max_val, Math.max(copy.min_val, Number(cur)));
        }
      }
      return copy;
    });
}

function renderBatchDashboard() {
  const rep = state.lhsReport || state.sigmaReport;
  const sig = state.sigmaReport;
  if (!rep) return;

  const econSum = state.batchEconSummary;
  document.getElementById("bKpiYield").textContent = `${rep.batch_qualified_yield_pct.toFixed(1)}%`;
  document.getElementById("bKpiYieldSub").textContent = `模拟总块数 ${rep.n_blocks} (${rep.mode})`;

  if (rep.qc_sampling) {
    const qc = rep.qc_sampling;
    document.getElementById("bKpiAccept").textContent = `${qc.lot_acceptance_prob_pct.toFixed(1)}%`;
    document.getElementById("bKpiAcceptSub").textContent = `每批抽 n=${qc.sample_size_n} 块, 允收 c≤${qc.max_allowable_defects_c}`;
    document.getElementById("bKpiFalsePass").textContent = `${qc.false_pass_risk_pct.toFixed(1)}%`;
    document.getElementById("bKpiFalsePassSub").textContent = qc.false_pass_risk_pct > 10 ? "抽检样本过小，存在较高放行风险" : "抽检判别力稳健";
  } else {
    document.getElementById("bKpiAccept").textContent = "待运行 LHS";
    document.getElementById("bKpiAcceptSub").textContent = "Sigma-Point 模式仅做方差归因";
    document.getElementById("bKpiFalsePass").textContent = "--";
    document.getElementById("bKpiFalsePassSub").textContent = "请点击按钮 2 运行虚拟钻芯抽检";
  }

  if (econSum) {
    document.getElementById("bKpiEconDrift").textContent = `+${econSum.extra_reject_cost_rmb_t.toFixed(1)} 元/t`;
    document.getElementById("bKpiEconDriftSub").textContent = `电解均值成本漂移 ${econSum.smelter_cost_drift_rmb_t_al >= 0 ? "+" : ""}${econSum.smelter_cost_drift_rmb_t_al.toFixed(1)} 元/t-Al`;
  }

  // Metric Selector + 16-bin Histogram
  const sel = document.getElementById("histMetricSelect");
  const keys = Object.keys(rep.metric_stats);
  if (sel.options.length === 0) {
    sel.innerHTML = keys.map((k) => `<option value="${k}">${rep.metric_stats[k].name}</option>`).join("");
  }
  const activeKey = sel.value || "babd_g_cm3";
  const mStat = rep.metric_stats[activeKey];
  const spLim = state.specs.find((s) => s.key === activeKey);
  renderBatchHistogram(document.getElementById("batchHistContainer"), mStat, spLim);

  // Pareto
  const drivers = (sig && sig.variance_drivers && sig.variance_drivers.length > 0) ? sig.variance_drivers : rep.variance_drivers;
  renderVariancePareto(document.getElementById("varianceParetoContainer"), drivers);

  // Batch Stats Table
  const qc = rep.qc_sampling;
  document.querySelector("#batchStatsTable tbody").innerHTML = keys
    .map((k) => {
      const st = rep.metric_stats[k];
      let ciText = "--";
      if (qc && qc.ci95_low[k] !== undefined) {
        ciText = `[${qc.ci95_low[k]}, ${qc.ci95_high[k]}]`;
      }
      return `<tr>
        <td>${st.name} (${st.unit})</td>
        <td class="num">${st.nominal}</td>
        <td class="num">${st.mean} (${st.jensen_shift >= 0 ? "+" : ""}${st.jensen_shift})</td>
        <td class="num">${st.p05} – ${st.p95}</td>
        <td class="num">${st.cpk !== null ? st.cpk : "--"}</td>
        <td class="num">${st.spec_pass_rate_pct}%</td>
        <td class="num">${ciText}</td>
      </tr>`;
    })
    .join("");
}

async function runBatchMode(mode) {
  const isLhs = mode === "lhs_monte_carlo";
  showBanner(isLhs ? "正在执行整批 LHS 蒙特卡洛与 YS/T 285 虚拟钻芯抽检（约 2–4 秒）..." : "正在执行 Sigma-Point 快速方差归因...", false);

  const uncs = buildEffectiveUncertainties();
  const svRho = Number(document.getElementById("batch_sv_rho").value) || 0.72;
  const corrs = [{ path_a: "green_coke.S_db_wt_pct", path_b: "green_coke.V_ppm", rho: svRho }];
  const nBlocks = Number(document.getElementById("batch_n_blocks").value) || 160;
  const seed = Number(document.getElementById("batch_seed").value) || 42;
  const qcCfg = {
    sample_size_n: Number(document.getElementById("qc_sample_n").value) || 12,
    max_allowable_defects_c: Number(document.getElementById("qc_max_defects").value) || 0,
    seed,
  };

  try {
    if (isLhs) {
      // Run fast sigma_point alongside LHS so variance Pareto is always up-to-date
      const spResp = await fetch("/api/mechanistic/batch_stats", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ config: state.config, economics: state.economicsConfig, mode: "sigma_point", uncertainties: uncs, correlations: corrs }),
      });
      if (spResp.ok) {
        const spData = await spResp.json();
        state.sigmaReport = spData.report;
      }
    }

    const resp = await fetch("/api/mechanistic/batch_stats", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        config: state.config,
        economics: state.economicsConfig,
        mode,
        n_blocks: nBlocks,
        uncertainties: uncs,
        correlations: corrs,
        qc_config: qcCfg,
        seed,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      showBanner(`批次模拟失败: ${data.error || resp.statusText}`, true);
      return;
    }
    if (mode === "sigma_point") {
      state.sigmaReport = data.report;
    } else {
      state.lhsReport = data.report;
    }
    state.batchEconSummary = data.batch_economics_summary;
    showBanner(`${isLhs ? "整批蒙特卡洛" : "Sigma-Point方差归因"}计算完成（耗时 ${data.elapsed_ms} ms）。`, false);
    renderBatchDashboard();
  } catch (err) {
    showBanner(`请求异常: ${err.message}`, true);
  }
}

function setWorkbenchMode(mode) {
  document.querySelectorAll("#workbenchModeSwitch .mode-btn").forEach((b) => b.classList.toggle("active", b.dataset.mode === mode));
  const isKb = mode === "kb";
  document.getElementById("kpiStrip").classList.toggle("hidden", isKb);
  document.getElementById("pfdPanel").classList.toggle("hidden", isKb);
  document.getElementById("singleWorkspace").classList.toggle("hidden", mode !== "single");
  document.getElementById("batchWorkspace").classList.toggle("hidden", mode !== "batch");
  document.getElementById("kbWorkspace").classList.toggle("hidden", !isKb);
}

function escapeHtml(s) {
  return String(s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function getFilteredKbChapters() {
  const q = state.kbQuery.trim().toLowerCase();
  return KB_CHAPTERS.filter((ch) => {
    if (state.kbCategory !== "all" && ch.category !== state.kbCategory) return false;
    if (!q) return true;
    const hay = [
      ch.title,
      ch.module,
      ch.summary,
      ...ch.tags,
      ...ch.equations.map((e) => `${e.name} ${e.formula} ${e.note}`),
      ...ch.parameters.map((p) => `${p.field} ${p.name} ${p.effect}`),
      ...ch.outputs.map((o) => `${o.name} ${o.meaning}`),
    ]
      .join(" ")
      .toLowerCase();
    return hay.includes(q);
  });
}

function renderKbSidebar() {
  const list = getFilteredKbChapters();
  const nav = document.getElementById("kbNavList");
  if (list.length === 0) {
    nav.innerHTML = `<div class="empty-chart-box" style="padding:14px;">未找到匹配的模型条目，请尝试调整关键词。</div>`;
    return;
  }
  if (!list.some((c) => c.id === state.kbActiveId)) {
    state.kbActiveId = list[0].id;
  }
  nav.innerHTML = list
    .map(
      (ch) => `<button class="kb-nav-item ${ch.id === state.kbActiveId ? "active" : ""}" data-kb-id="${ch.id}">
        <div class="kb-nav-top">
          <span class="kb-nav-code">${escapeHtml(ch.code)}</span>
          <span class="kb-nav-mod">${escapeHtml(ch.module)}</span>
        </div>
        <div class="kb-nav-title">${escapeHtml(ch.title)}</div>
      </button>`
    )
    .join("");

  nav.querySelectorAll(".kb-nav-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.kbActiveId = btn.dataset.kbId;
      renderKbSidebar();
      renderKbArticle();
    });
  });
}

function renderKbArticle() {
  const ch = KB_CHAPTERS.find((c) => c.id === state.kbActiveId) || KB_CHAPTERS[0];
  const container = document.getElementById("kbArticleContainer");
  const natureCls = (nat) => (nat.includes("守恒") ? "kb-nature-cons" : nat.includes("经验") ? "kb-nature-emp" : "kb-nature-kin");

  const jumpBtn = ch.jumpMode
    ? `<button id="btnKbJump" class="btn btn-primary">${ch.jumpMode === "batch" ? "跳转到批次波动与抽检工作台" : "跳转到对应调参面板"}</button>`
    : "";

  const ledgerBlock = ch.provenanceRows
    ? `<h3 class="kb-section-title">全平台关键参数与关联式溯源台账 (性质 · 来源 · 置信等级)</h3>
       <div class="table-wrap">
         <table class="data-table">
           <thead>
             <tr><th>工序</th><th>参数 / 关联式名称</th><th>单位</th><th>典型范围</th><th>默认值</th><th>来源</th><th>性质</th><th>置信度</th><th>工程说明</th></tr>
           </thead>
           <tbody>
             ${ch.provenanceRows
               .map(
                 (r) => `<tr>
                 <td><strong>${escapeHtml(r.stage)}</strong></td>
                 <td>${escapeHtml(r.name)}</td>
                 <td>${escapeHtml(r.unit)}</td>
                 <td>${escapeHtml(r.typical_range)}</td>
                 <td><code>${escapeHtml(r.default_val)}</code></td>
                 <td>${escapeHtml(r.source)}</td>
                 <td><span class="kb-nature-badge ${natureCls(r.nature)}">${escapeHtml(r.nature)}</span></td>
                 <td><strong>${escapeHtml(r.confidence)}</strong></td>
                 <td>${escapeHtml(r.notes)}</td>
               </tr>`
               )
               .join("")}
           </tbody>
         </table>
       </div>`
    : "";

  container.innerHTML = `
    <div class="kb-header">
      <div>
        <h2>${escapeHtml(ch.title)}</h2>
        <div class="kb-meta-row">
          <span class="kb-nav-code">模块 ${escapeHtml(ch.module)}</span>
          ${ch.tags.map((t) => `<span class="kb-tag">${escapeHtml(t)}</span>`).join("")}
        </div>
      </div>
      ${jumpBtn}
    </div>

    <div class="kb-summary">${escapeHtml(ch.summary)}</div>

    <div class="kb-flow-strip">
      <div class="kb-flow-box"><strong>上游输入依赖 (Upstream)</strong>${escapeHtml(ch.upstream)}</div>
      <div class="kb-flow-box"><strong>下游状态输出 (Downstream)</strong>${escapeHtml(ch.downstream)}</div>
    </div>

    ${ledgerBlock}

    <h3 class="kb-section-title">核心控制方程与物理/本构关系</h3>
    ${ch.equations
      .map(
        (eq) => `<div class="kb-eq-card">
        <div class="kb-eq-head">
          <strong>${escapeHtml(eq.name)}</strong>
          <span class="kb-nature-badge ${natureCls(eq.nature)}">${escapeHtml(eq.nature)}</span>
        </div>
        <pre class="kb-formula">${escapeHtml(eq.formula)}</pre>
        <div class="kb-eq-note">${escapeHtml(eq.note)}</div>
      </div>`
      )
      .join("")}

    <h3 class="kb-section-title">关键工艺与输入参数词典</h3>
    <div class="table-wrap">
      <table class="data-table">
        <thead>
          <tr><th>代码字段</th><th>参数名称</th><th>单位</th><th>合理范围</th><th>工程物理影响</th></tr>
        </thead>
        <tbody>
          ${ch.parameters
            .map(
              (p) => `<tr>
              <td><code>${escapeHtml(p.field)}</code></td>
              <td><strong>${escapeHtml(p.name)}</strong></td>
              <td>${escapeHtml(p.unit)}</td>
              <td>${escapeHtml(p.range)}</td>
              <td>${escapeHtml(p.effect)}</td>
            </tr>`
            )
            .join("")}
        </tbody>
      </table>
    </div>

    <h3 class="kb-section-title">关键输出指标与 YS/T 285 判定阈值</h3>
    <div class="table-wrap">
      <table class="data-table">
        <thead>
          <tr><th>输出指标</th><th>单位</th><th>参考阈值</th><th>物理意义</th></tr>
        </thead>
        <tbody>
          ${ch.outputs
            .map(
              (o) => `<tr>
              <td><strong>${escapeHtml(o.name)}</strong></td>
              <td>${escapeHtml(o.unit)}</td>
              <td>${escapeHtml(o.threshold)}</td>
              <td>${escapeHtml(o.meaning)}</td>
            </tr>`
            )
            .join("")}
        </tbody>
      </table>
    </div>

    <h3 class="kb-section-title">现场工程注意事项与常见陷阱</h3>
    <ul class="kb-pitfall-list">
      ${ch.pitfalls.map((pf) => `<li>${escapeHtml(pf)}</li>`).join("")}
    </ul>
  `;

  const btnEl = document.getElementById("btnKbJump");
  if (btnEl && ch.jumpMode) {
    btnEl.addEventListener("click", () => {
      setWorkbenchMode(ch.jumpMode);
      if (ch.jumpMode === "single" && ch.jumpTab) {
        switchTab("paramTabsNav", ch.jumpTab);
        if (ch.jumpSection) {
          const sec = document.getElementById(ch.jumpSection);
          if (sec) sec.scrollIntoView({ behavior: "smooth", block: "nearest" });
        }
      }
    });
  }
}

function bindEvents() {
  // Workbench mode switcher
  document.querySelectorAll("#workbenchModeSwitch .mode-btn").forEach((btn) => {
    btn.addEventListener("click", () => setWorkbenchMode(btn.dataset.mode));
  });

  // Knowledge Base search & category filter
  document.getElementById("kbSearchInput").addEventListener("input", (e) => {
    state.kbQuery = e.target.value;
    renderKbSidebar();
    renderKbArticle();
  });
  document.querySelectorAll("#kbFilterRow .kb-filter-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.kbCategory = btn.dataset.cat;
      document.querySelectorAll("#kbFilterRow .kb-filter-btn").forEach((b) => b.classList.toggle("active", b === btn));
      renderKbSidebar();
      renderKbArticle();
    });
  });

  // Tab switchers
  ["paramTabsNav", "analysisTabsNav"].forEach((navId) => {
    const nav = document.getElementById(navId);
    nav.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(navId, btn.dataset.tab));
    });
  });

  // Config input bindings
  document.querySelectorAll("[data-path]").forEach((el) => {
    const evt = el.type === "range" ? "input" : "change";
    el.addEventListener(evt, () => {
      const path = el.dataset.path;
      let val;
      if (el.type === "checkbox") {
        val = el.checked;
      } else if (el.tagName === "SELECT") {
        val = el.value;
      } else if (
        el.value === "" &&
        (path.endsWith(".T_jacket_C") ||
          path.endsWith(".tau_knead_min") ||
          path === "grinding_bond_wi_kWh_t" ||
          path.endsWith(".rho_vbd_g_cm3") ||
          path.endsWith(".coke_cte_1e6_K"))
      ) {
        val = null;
      } else {
        val = Number(el.value);
        if (Number.isNaN(val)) return;
      }
      setByPath(state.config, path, val);
      updateDynamicSectionVisibility();
      updateRecipeLabels();
      scheduleSingleSimulation();
    });
  });

  // Economics bindings
  document.querySelectorAll("[data-econ]").forEach((el) => {
    el.addEventListener("change", () => {
      const val = Number(el.value);
      if (Number.isNaN(val)) return;
      state.economicsConfig[el.dataset.econ] = val;
      scheduleSingleSimulation();
    });
  });

  // Preset switch
  document.getElementById("presetSelect").addEventListener("change", async (e) => {
    const preset = state.presets[e.target.value];
    if (!preset) return;
    state.config = cloneJson(preset.config);
    state.economicsConfig = cloneJson(preset.economics);
    syncInputsFromState();
    await runSingleSimulation();
    showBanner(`已加载工业预设「${preset.name}」— ${preset.description}`, false);
  });

  // Normalize 7-stream recipe to 100%
  document.getElementById("btnNormalizeRecipe").addEventListener("click", () => {
    const rw = state.config.recipe_weights;
    const keys = [
      "wt_coarse_coke_pct",
      "wt_medium_coke_pct",
      "wt_fine_coke_pct",
      "wt_mill_fines_pct",
      "wt_baghouse_dust_pct",
      "wt_green_scrap_pct",
      "wt_baked_scrap_pct",
    ];
    const sum = keys.reduce((acc, k) => acc + Number(rw[k]), 0);
    if (sum > 0) {
      keys.forEach((k) => {
        rw[k] = Number(((Number(rw[k]) / sum) * 100).toFixed(2));
      });
      syncInputsFromState();
      runSingleSimulation();
    }
  });

  // Reset editable spec table to defaults
  const btnResetSpecs = document.getElementById("btnResetSpecs");
  if (btnResetSpecs) {
    btnResetSpecs.addEventListener("click", () => {
      state.specs = cloneJson(state.defaultSpecs);
      if (state.result && state.economics) {
        renderAllSingle(state.result, state.economics, null, null);
      }
      showBanner("已恢复默认质量判定限值。", false);
    });
  }

  // Baseline lock/unlock
  document.getElementById("btnBaseline").addEventListener("click", (e) => {
    const btn = e.currentTarget;
    if (!state.baselineResult) {
      state.baselineConfig = cloneJson(state.config);
      state.baselineEconomicsConfig = cloneJson(state.economicsConfig);
      state.baselineResult = cloneJson(state.result);
      state.baselineEconomics = cloneJson(state.economics);
      btn.classList.add("active");
      btn.textContent = "清除对比基线";
      showBanner("已锁定当前工况为 What-if 基线，可切换预设或调整参数对比成本与指标变化。", false);
    } else {
      state.baselineConfig = null;
      state.baselineEconomicsConfig = null;
      state.baselineResult = null;
      state.baselineEconomics = null;
      btn.classList.remove("active");
      btn.textContent = "设为基线 (What-if)";
      hideBanner();
    }
    runSingleSimulation();
  });

  // Mechanistic Pitch Optimizer
  document.getElementById("btnOptPitch").addEventListener("click", async () => {
    showBanner("正在执行 40级CPM + 8工序全链路最佳沥青配比寻优...", false);
    const resp = await fetch("/api/mechanistic/optimize_pitch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ config: state.config, economics: state.economicsConfig }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      showBanner(`寻优失败: ${data.error}`, true);
      return;
    }
    state.config = data.config;
    syncInputsFromState();
    await runSingleSimulation();
    showBanner(data.message, !data.feasible);
  });

  // Batch Buttons & Histogram metric selector
  document.getElementById("btnRunSigmaPoint").addEventListener("click", () => runBatchMode("sigma_point"));
  document.getElementById("btnRunBatchLhs").addEventListener("click", () => runBatchMode("lhs_monte_carlo"));
  document.getElementById("histMetricSelect").addEventListener("change", () => renderBatchDashboard());

  // Export JSON
  document.getElementById("btnExportJson").addEventListener("click", () => {
    const blob = new Blob(
      [JSON.stringify({ config: state.config, economics_config: state.economicsConfig, result: state.result, economics: state.economics, batch_report: state.lhsReport || state.sigmaReport }, null, 2)],
      { type: "application/json" }
    );
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `anode_mechanistic_sim_${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
  });

  // Export CSV
  document.getElementById("btnExportCsv").addEventListener("click", () => {
    const lines = ["类别,名称,单耗/数值,单价/单位,金额(元/t)或状态"];
    state.economics.items.forEach((it) => {
      lines.push(`${it.category},${it.name},${it.quantity},${it.unit_price},${it.cost_rmb_t}`);
    });
    lines.push(`汇总,吨阳极完全成本,1.000 t,元/t,${state.economics.total_cost_rmb_t}`);
    lines.push(`汇总,吨铝综合阳极成本,${state.economics.smelter_impact.net_carbon_kg_t_Al} kg-C/t-Al,元/t-Al,${state.economics.smelter_impact.comprehensive_cost_rmb_t_al}`);
    Object.entries(state.result.kpis).forEach(([k, v]) => {
      lines.push(`KPI,${k},${v},-,机理输出`);
    });
    const blob = new Blob(["\uFEFF" + lines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `anode_mechanistic_report_${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
  });
}

async function init() {
  const resp = await fetch("/api/mechanistic/defaults");
  const data = await resp.json();
  state.presets = data.presets;
  state.specs = data.specs;
  state.defaultSpecs = cloneJson(data.specs);
  state.provenanceLedger = data.provenance_ledger || [];
  state.riskGlossary = data.risk_glossary;
  state.config = data.default_config;
  state.economicsConfig = data.default_economics;
  state.uncertainties = data.default_uncertainties.map((u) => ({ ...u, enabled: true }));
  state.correlations = data.default_correlations;
  state.qcConfig = data.default_qc_config;

  const pSel = document.getElementById("presetSelect");
  pSel.innerHTML = Object.entries(state.presets)
    .map(([k, p]) => `<option value="${k}">${p.name}</option>`)
    .join("");

  renderUncertaintyTable();
  syncInputsFromState();
  bindEvents();
  renderKbSidebar();
  renderKbArticle();
  renderAllSingle(data.initial_result, data.initial_economics, null, 0);
}

init().catch((err) => {
  showBanner(`平台初始化失败: ${err.message}`, true);
});
