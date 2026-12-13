/**
 * Zero-dependency SVG chart renderers for the 8-Stage Mechanistic & Batch Statistics Platform.
 */

const NS = "http://www.w3.org/2000/svg";

function esc(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function stageBadgeStatus(flags, riskGlossary) {
  if (!flags || flags.length === 0) return "normal";
  let hasFail = false;
  for (const f of flags) {
    const g = riskGlossary ? riskGlossary[f] : null;
    if (g && g.level === "fail") hasFail = true;
  }
  return hasFail ? "fail" : "warn";
}

export function renderMechanisticPFD(container, result, economics, riskGlossary, onStageClick) {
  const s01 = result.stage01_calciner;
  const s02 = result.stage02_grinding;
  const s03 = result.stage03_baghouse;
  const s04 = result.stage04_proportioning;
  const s05 = result.stage05_kneading;
  const s06 = result.stage06_forming;
  const s07 = result.stage07_cooling;
  const s08 = result.stage08_baking;
  const mb = economics.mass_balance;
  const isPurchased = result.coke_source_mode === "purchased_cpc";
  const scr = result.stage00_screening;
  const scrFlags = (result.stage_risk_flags && result.stage_risk_flags.stage01b_screening) || [];
  const s02MillTitle = "02 磨粉分级";

  const statusColors = {
    normal: { fill: "#f8fafc", stroke: "#2563eb", badge: "#dcfce7", badgeText: "#15803d", label: "正常" },
    warn: { fill: "#fffbeb", stroke: "#d97706", badge: "#fef3c7", badgeText: "#b45309", label: "预警" },
    fail: { fill: "#fef2f2", stroke: "#dc2626", badge: "#fee2e2", badgeText: "#b91c1c", label: "高危" },
    skipped: { fill: "#f1f5f9", stroke: "#94a3b8", badge: "#e2e8f0", badgeText: "#475569", label: "外购直投" },
  };

  const nodes = [
    {
      tab: "stage01",
      section: "sec-stage01",
      title: isPurchased ? "01 外购煅后焦" : "01 罐式炉煅烧",
      line1: isPurchased ? `直投 ${mb.m_ext_cpc_t.toFixed(3)} t` : `生焦 ${mb.m_green_coke_wet_t.toFixed(3)} → 实收 ${s01.yield_wet_pct.toFixed(1)}%`,
      line2: `RD ${s01.rho_true_mean_g_cm3.toFixed(4)} | S ${s01.S_out_wt_pct.toFixed(2)}%`,
      status: isPurchased ? "skipped" : stageBadgeStatus(s01.risk_flags, riskGlossary),
      flagCount: s01.risk_flags.length,
    },
    {
      tab: "stage02_04",
      section: "sec-stage01b",
      title: "01b 中碎筛分",
      line1: scr ? `循环 ${scr.circulating_load_pct.toFixed(0)}% | a/b/c ${scr.bin_share_pct.a.toFixed(0)}/${scr.bin_share_pct.b.toFixed(0)}/${scr.bin_share_pct.c.toFixed(0)}` : "--",
      line2: scr ? `筛效 粗${scr.screening_efficiency_pct.coarse.toFixed(0)} 中${scr.screening_efficiency_pct.medium.toFixed(0)} 细${scr.screening_efficiency_pct.fine.toFixed(0)}%` : "--",
      status: stageBadgeStatus(scrFlags, riskGlossary),
      flagCount: scrFlags.length,
    },
    {
      tab: "stage02_04",
      section: "sec-stage02",
      title: s02MillTitle,
      line1: `-75μm ${s02.minus_75um_pct.toFixed(1)}% | 比表 ${Math.round(s02.blaine_ssa_cm2_g)}`,
      line2: `电耗 ${s02.specific_energy_kWh_t.toFixed(1)} kWh/t | +Fe ${s02.delta_Fe_wear_ppm.toFixed(0)}`,
      status: stageBadgeStatus(s02.risk_flags, riskGlossary),
      flagCount: s02.risk_flags.length,
    },
    {
      tab: "stage02_04",
      section: "sec-stage03",
      title: "03 收尘与给料",
      line1: `扬尘 ${s03.total_dust_generation_kg_h.toFixed(0)} kg/h | 配方 ${s03.blend_nominal.r_recipe_pct.toFixed(1)}%`,
      line2: `波动 ±${s03.pitch_demand_swing_wt_pct.toFixed(2)}%沥青 | Na ${Math.round(s03.Na_dust_ppm)}`,
      status: stageBadgeStatus(s03.risk_flags, riskGlossary),
      flagCount: s03.risk_flags.length,
    },
    {
      tab: "stage02_04",
      section: "sec-stage04",
      title: "04 七路配料CPM",
      line1: `紧密度Φ ${s04.packing_fraction_Phi.toFixed(4)} | 干密 ${s04.rho_dry_packed_g_cm3.toFixed(3)}`,
      line2: `最佳沥青 ${s04.optimal_new_pitch_paste_wt_pct.toFixed(2)}% (Δ${s04.pitch_excess_wt_pct >= 0 ? "+" : ""}${s04.pitch_excess_wt_pct.toFixed(2)}%)`,
      status: stageBadgeStatus(s04.risk_flags, riskGlossary),
      flagCount: s04.risk_flags.length,
    },
    {
      tab: "stage05_07",
      section: "sec-stage05",
      title: s05.kneader_type_used === "batch_sigma_kneader" ? "05 间歇混捏锅" : (s05.kneader_type_used === "intensive_mixer" ? "05 强力混捏机" : "05 连续混捏机"),
      line1: `渗透 ${s05.pore_infiltration_efficiency_pct.toFixed(1)}% | 白点 ${s05.white_spot_defect_pct.toFixed(2)}%`,
      line2: `β树脂 ${s05.beta_resin_wt_pct.toFixed(1)}% | 糊温 ${s05.T_forming_inlet_C.toFixed(1)}°C`,
      status: stageBadgeStatus(s05.risk_flags, riskGlossary),
      flagCount: s05.risk_flags.length,
    },
    {
      tab: "stage05_07",
      section: "sec-stage06",
      title: s06.vacuum_enabled ? "06 真空振动成型" : "06 常压振动成型",
      line1: `GABD ${s06.green_bulk_density_avg_g_cm3.toFixed(4)} | 鞍谷 ${s06.density_saddle_min_g_cm3.toFixed(4)}`,
      line2: `层裂比 ${s06.lamination_stress_ratio.toFixed(3)} | 回弹 ${s06.height_springback_pct.toFixed(2)}%`,
      status: stageBadgeStatus(s06.risk_flags, riskGlossary),
      flagCount: s06.risk_flags.length,
    },
    {
      tab: "stage05_07",
      section: "sec-stage07",
      title: s07.cooling_mode === "water_immersion" ? "07 水槽冷却自干" : "07 空气冷却堆垛",
      line1: `吸水 ${s07.raw_water_uptake_wt_pct.toFixed(2)}% → 入炉 ${s07.moisture_into_baking_wt_pct.toFixed(2)}%`,
      line2: `釉封 ${s07.surface_glaze_seal_index.toFixed(2)} | 蠕变 ${s07.total_dimensional_slump_mm.toFixed(2)} mm`,
      status: stageBadgeStatus(s07.risk_flags, riskGlossary),
      flagCount: s07.risk_flags.length,
    },
    {
      tab: "stage08",
      section: "sec-stage08",
      title: "08 环式炉焙烧",
      line1: `EBT ${s08.EBT_C.toFixed(0)}°C | BABD ${s08.babd_g_cm3.toFixed(4)}`,
      line2: `电阻 ${s08.electrical_resistivity_uOhm_m.toFixed(1)} | 裂纹 ${s08.baking_crack_damage_index.toFixed(2)}`,
      status: stageBadgeStatus(s08.risk_flags, riskGlossary),
      flagCount: s08.risk_flags.length,
    },
  ];

  const boxW = 166;
  const boxH = 74;
  const gap = 18;
  const padX = 8;
  const totalW = padX * 2 + nodes.length * boxW + (nodes.length - 1) * gap;
  const totalH = 96;

  let svg = `<svg viewBox="0 0 ${totalW} ${totalH}" width="100%" height="96" style="min-width:${totalW}px; display:block;" xmlns="${NS}">`;
  svg += `<defs><marker id="pfdArrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#64748b"/></marker></defs>`;

  nodes.forEach((n, idx) => {
    const x = padX + idx * (boxW + gap);
    const y = 11;
    const st = statusColors[n.status] || statusColors.normal;
    const badgeLabel = n.flagCount > 0 ? `${st.label}(${n.flagCount})` : st.label;

    if (idx < nodes.length - 1) {
      const x1 = x + boxW;
      const x2 = x1 + gap - 3;
      const ym = y + boxH / 2;
      svg += `<line x1="${x1}" y1="${ym}" x2="${x2}" y2="${ym}" stroke="#64748b" stroke-width="1.6" marker-end="url(#pfdArrow)" />`;
    }

    svg += `<g class="pfd-node" data-tab="${n.tab}" data-sec="${n.section}" style="cursor:pointer;">`;
    svg += `<rect x="${x}" y="${y}" width="${boxW}" height="${boxH}" rx="7" fill="${st.fill}" stroke="${st.stroke}" stroke-width="1.6" />`;
    svg += `<rect x="${x + boxW - 48}" y="${y + 6}" width="42" height="16" rx="4" fill="${st.badge}" />`;
    svg += `<text x="${x + boxW - 27}" y="${y + 17.2}" text-anchor="middle" font-size="9.5" font-weight="600" fill="${st.badgeText}">${esc(badgeLabel)}</text>`;
    svg += `<text x="${x + 8}" y="${y + 19.5}" font-size="11" font-weight="700" fill="#0f172a">${esc(n.title)}</text>`;
    svg += `<text x="${x + 8}" y="${y + 40}" font-size="9.8" font-family="monospace" fill="#334155">${esc(n.line1)}</text>`;
    svg += `<text x="${x + 8}" y="${y + 58}" font-size="9.6" fill="#475569">${esc(n.line2)}</text>`;
    svg += `</g>`;
  });

  svg += `</svg>`;
  container.innerHTML = svg;

  container.querySelectorAll(".pfd-node").forEach((el) => {
    el.addEventListener("click", () => {
      const tab = el.getAttribute("data-tab");
      const sec = el.getAttribute("data-sec");
      if (onStageClick) onStageClick(tab, sec);
    });
  });
}

export function renderQualityRadar(container, result) {
  const k = result.kpis;
  const clip01 = (v) => Math.max(0.1, Math.min(1.0, v));
  const radarData = [
    { label: "BABD密度", score: clip01((k.babd_g_cm3 - 1.42) / (1.58 - 1.42)) },
    { label: "导电性(低阻)", score: clip01((85 - k.electrical_resistivity_uOhm_m) / (85 - 50)) },
    { label: "抗压强度", score: clip01((k.compressive_strength_MPa - 20) / (48 - 20)) },
    { label: "CO₂残余", score: clip01((k.co2_reactivity_residue_pct - 78) / (93 - 78)) },
    { label: "空气残余", score: clip01((k.air_reactivity_residue_pct - 62) / (88 - 62)) },
    { label: "抗裂完整性", score: clip01(1.0 - k.baking_crack_damage_index / 1.8) },
  ];

  const w = 340;
  const h = 250;
  const cx = w / 2;
  const cy = h / 2 + 4;
  const rMax = 80;
  const n = radarData.length;

  let svg = `<svg viewBox="0 0 ${w} ${h}" width="100%" height="245" xmlns="${NS}">`;
  [0.25, 0.5, 0.75, 1.0].forEach((lvl) => {
    const pts = [];
    for (let i = 0; i < n; i++) {
      const ang = -Math.PI / 2 + (2 * Math.PI * i) / n;
      pts.push(`${(cx + rMax * lvl * Math.cos(ang)).toFixed(1)},${(cy + rMax * lvl * Math.sin(ang)).toFixed(1)}`);
    }
    svg += `<polygon points="${pts.join(" ")}" fill="none" stroke="#cbd5e1" stroke-width="1" stroke-dasharray="${lvl < 1 ? "3,3" : "none"}" />`;
  });

  radarData.forEach((d, i) => {
    const ang = -Math.PI / 2 + (2 * Math.PI * i) / n;
    const x2 = cx + rMax * Math.cos(ang);
    const y2 = cy + rMax * Math.sin(ang);
    const lx = cx + (rMax + 24) * Math.cos(ang);
    const ly = cy + (rMax + 18) * Math.sin(ang);
    svg += `<line x1="${cx}" y1="${cy}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="#cbd5e1" stroke-width="1" />`;
    svg += `<text x="${lx.toFixed(1)}" y="${(ly + 3).toFixed(1)}" text-anchor="middle" font-size="11" font-weight="600" fill="#334155">${esc(d.label)}</text>`;
  });

  const valPts = radarData.map((d, i) => {
    const ang = -Math.PI / 2 + (2 * Math.PI * i) / n;
    const r = rMax * d.score;
    return `${(cx + r * Math.cos(ang)).toFixed(1)},${(cy + r * Math.sin(ang)).toFixed(1)}`;
  });
  svg += `<polygon points="${valPts.join(" ")}" fill="rgba(37, 99, 235, 0.22)" stroke="#2563eb" stroke-width="2" />`;
  valPts.forEach((pt) => {
    const [px, py] = pt.split(",");
    svg += `<circle cx="${px}" cy="${py}" r="3.5" fill="#1d4ed8" />`;
  });

  svg += `</svg>`;
  container.innerHTML = svg;
}

export function renderCalcinerRadialProfile(container, stage01, isPurchased) {
  if (isPurchased || !stage01.radial_profiles || !stage01.radial_profiles.x_m) {
    container.innerHTML = `<div class="empty-chart-box">当前为【外购煅后焦直投模式】，已跳过罐式炉煅烧计算。<br/>成品煅后焦真密度设定: <strong>${stage01.rho_true_mean_g_cm3.toFixed(4)} g/cm³</strong>，颗粒气孔率: <strong>${stage01.porosity_particle_pct.toFixed(1)}%</strong>。</div>`;
    return;
  }

  const prof = stage01.radial_profiles;
  const xMm = prof.x_m.map((v) => v * 1000.0);
  const tArr = prof.T_heat_exit_x;
  const rhoArr = prof.rho_true_x;

  const w = 520;
  const h = 230;
  const m = { l: 50, r: 54, t: 22, b: 36 };
  const pw = w - m.l - m.r;
  const ph = h - m.t - m.b;

  const xMax = Math.max(...xMm, 180);
  const tMin = Math.min(...tArr, 1120) - 15;
  const tMax = Math.max(...tArr, 1270) + 15;
  const rMin = Math.min(...rhoArr, 2.00) - 0.01;
  const rMax = Math.max(...rhoArr, 2.08) + 0.01;

  const sx = (x) => m.l + (x / xMax) * pw;
  const syT = (t) => m.t + ph - ((t - tMin) / Math.max(tMax - tMin, 1)) * ph;
  const syR = (r) => m.t + ph - ((r - rMin) / Math.max(rMax - rMin, 0.01)) * ph;

  let svg = `<svg viewBox="0 0 ${w} ${h}" width="100%" height="225" xmlns="${NS}">`;
  for (let i = 0; i <= 4; i++) {
    const y = m.t + (i / 4) * ph;
    const tv = tMax - (i / 4) * (tMax - tMin);
    const rv = rMax - (i / 4) * (rMax - rMin);
    svg += `<line x1="${m.l}" y1="${y.toFixed(1)}" x2="${m.l + pw}" y2="${y.toFixed(1)}" stroke="#e2e8f0" stroke-width="1" />`;
    svg += `<text x="${m.l - 6}" y="${(y + 3).toFixed(1)}" text-anchor="end" font-size="10" fill="#dc2626">${tv.toFixed(0)}°C</text>`;
    svg += `<text x="${m.l + pw + 6}" y="${(y + 3).toFixed(1)}" text-anchor="start" font-size="10" fill="#2563eb">${rv.toFixed(3)}</text>`;
  }

  for (let x = 0; x <= xMax; x += 45) {
    const px = sx(x);
    svg += `<text x="${px.toFixed(1)}" y="${h - 14}" text-anchor="middle" font-size="10" fill="#475569">${x.toFixed(0)} mm</text>`;
  }
  svg += `<text x="${m.l + pw / 2}" y="${h - 2}" text-anchor="middle" font-size="10" fill="#64748b">半罐宽度 x (0 = 罐心，${xMax.toFixed(0)} mm = 加热火道壁)</text>`;

  const tPts = xMm.map((x, i) => `${sx(x).toFixed(1)},${syT(tArr[i]).toFixed(1)}`).join(" ");
  const rPts = xMm.map((x, i) => `${sx(x).toFixed(1)},${syR(rhoArr[i]).toFixed(1)}`).join(" ");
  svg += `<polyline points="${tPts}" fill="none" stroke="#dc2626" stroke-width="2.2" />`;
  svg += `<polyline points="${rPts}" fill="none" stroke="#2563eb" stroke-width="2.2" stroke-dasharray="5,3" />`;

  svg += `<line x1="${m.l + 10}" y1="11" x2="${m.l + 28}" y2="11" stroke="#dc2626" stroke-width="2.2" />`;
  svg += `<text x="${m.l + 32}" y="14" font-size="10.5" fill="#dc2626">排料区温度 (°C)</text>`;
  svg += `<line x1="${m.l + 150}" y1="11" x2="${m.l + 168}" y2="11" stroke="#2563eb" stroke-width="2.2" stroke-dasharray="5,3" />`;
  svg += `<text x="${m.l + 172}" y="14" font-size="10.5" fill="#2563eb">真密度 RD (g/cm³)</text>`;

  svg += `</svg>`;
  container.innerHTML = svg;
}

export function renderPsd40Chart(container, stage04, stage05) {
  const dArr = stage04.grid_d_rep_um;
  const toCumPass = (fracs) => {
    const out = new Array(fracs.length);
    let cum = 0.0;
    for (let i = fracs.length - 1; i >= 0; i--) {
      cum += fracs[i] * 100.0;
      out[i] = Math.min(100.0, cum);
    }
    return out;
  };
  const coldCum = toCumPass(stage04.cold_psd_40);
  const hotCum = toCumPass(stage04.hot_psd_40);
  const postCum = toCumPass(stage05.post_knead_psd_40);

  const w = 520;
  const h = 230;
  const m = { l: 44, r: 16, t: 24, b: 34 };
  const pw = w - m.l - m.r;
  const ph = h - m.t - m.b;

  const logMin = Math.log10(0.9);
  const logMax = Math.log10(19000);
  const sx = (um) => m.l + ((Math.log10(Math.max(0.9, um)) - logMin) / (logMax - logMin)) * pw;
  const sy = (pct) => m.t + ph - (pct / 100.0) * ph;

  let svg = `<svg viewBox="0 0 ${w} ${h}" width="100%" height="225" xmlns="${NS}">`;
  [0, 25, 50, 75, 100].forEach((p) => {
    const y = sy(p);
    svg += `<line x1="${m.l}" y1="${y.toFixed(1)}" x2="${m.l + pw}" y2="${y.toFixed(1)}" stroke="#e2e8f0" stroke-width="1" />`;
    svg += `<text x="${m.l - 6}" y="${(y + 3).toFixed(1)}" text-anchor="end" font-size="10" fill="#64748b">${p}%</text>`;
  });

  [1, 10, 75, 1000, 10000].forEach((tick) => {
    const x = sx(tick);
    const is75 = tick === 75;
    svg += `<line x1="${x.toFixed(1)}" y1="${m.t}" x2="${x.toFixed(1)}" y2="${m.t + ph}" stroke="${is75 ? "#f59e0b" : "#e2e8f0"}" stroke-width="${is75 ? 1.4 : 1}" stroke-dasharray="${is75 ? "4,3" : "none"}" />`;
    const lbl = tick >= 1000 ? `${tick / 1000}mm` : `${tick}μm`;
    svg += `<text x="${x.toFixed(1)}" y="${h - 14}" text-anchor="middle" font-size="10" fill="${is75 ? "#b45309" : "#475569"}">${lbl}</text>`;
  });

  const makePts = (arr) => dArr.map((d, i) => `${sx(d).toFixed(1)},${sy(arr[i]).toFixed(1)}`).join(" ");
  svg += `<polyline points="${makePts(coldCum)}" fill="none" stroke="#94a3b8" stroke-width="1.8" stroke-dasharray="4,3" />`;
  svg += `<polyline points="${makePts(hotCum)}" fill="none" stroke="#0284c7" stroke-width="2.0" />`;
  svg += `<polyline points="${makePts(postCum)}" fill="none" stroke="#2563eb" stroke-width="2.4" />`;

  svg += `<line x1="${m.l + 8}" y1="12" x2="${m.l + 24}" y2="12" stroke="#94a3b8" stroke-width="1.8" stroke-dasharray="4,3" />`;
  svg += `<text x="${m.l + 28}" y="15" font-size="10" fill="#475569">冷配料 (${stage04.cold_minus_75um_pct.toFixed(1)}%)</text>`;
  svg += `<line x1="${m.l + 145}" y1="12" x2="${m.l + 161}" y2="12" stroke="#0284c7" stroke-width="2" />`;
  svg += `<text x="${m.l + 165}" y="15" font-size="10" fill="#0369a1">生碎热解 (${stage04.hot_minus_75um_pct.toFixed(1)}%)</text>`;
  svg += `<line x1="${m.l + 290}" y1="12" x2="${m.l + 306}" y2="12" stroke="#2563eb" stroke-width="2.4" />`;
  svg += `<text x="${m.l + 310}" y="15" font-size="10" fill="#1d4ed8">混捏二次破碎后 (${stage05.post_knead_minus_75um_pct.toFixed(1)}%)</text>`;

  svg += `</svg>`;
  container.innerHTML = svg;
}

export function renderVerticalDensitySaddle(container, stage06) {
  const prof = stage06.vertical_density_profile_11 || [];
  if (prof.length === 0) return;

  const w = 520;
  const h = 215;
  const m = { l: 56, r: 24, t: 24, b: 34 };
  const pw = w - m.l - m.r;
  const ph = h - m.t - m.b;

  const dMin = Math.min(...prof, stage06.green_bulk_density_avg_g_cm3) - 0.008;
  const dMax = Math.max(...prof, stage06.green_bulk_density_avg_g_cm3) + 0.008;
  const sx = (idx) => m.l + (idx / (prof.length - 1)) * pw;
  const sy = (val) => m.t + ph - ((val - dMin) / Math.max(dMax - dMin, 0.005)) * ph;

  let svg = `<svg viewBox="0 0 ${w} ${h}" width="100%" height="210" xmlns="${NS}">`;
  for (let i = 0; i <= 4; i++) {
    const v = dMin + (i / 4) * (dMax - dMin);
    const y = sy(v);
    svg += `<line x1="${m.l}" y1="${y.toFixed(1)}" x2="${m.l + pw}" y2="${y.toFixed(1)}" stroke="#e2e8f0" stroke-width="1" />`;
    svg += `<text x="${m.l - 6}" y="${(y + 3).toFixed(1)}" text-anchor="end" font-size="10" fill="#64748b">${v.toFixed(3)}</text>`;
  }

  const avgY = sy(stage06.green_bulk_density_avg_g_cm3);
  svg += `<line x1="${m.l}" y1="${avgY.toFixed(1)}" x2="${m.l + pw}" y2="${avgY.toFixed(1)}" stroke="#0f766e" stroke-width="1.5" stroke-dasharray="5,3" />`;

  const pts = prof.map((v, i) => `${sx(i).toFixed(1)},${sy(v).toFixed(1)}`).join(" ");
  svg += `<polyline points="${pts}" fill="none" stroke="#2563eb" stroke-width="2.4" />`;

  let minIdx = 0;
  prof.forEach((v, i) => {
    if (v < prof[minIdx]) minIdx = i;
    svg += `<circle cx="${sx(i).toFixed(1)}" cy="${sy(v).toFixed(1)}" r="3.2" fill="${i === minIdx ? "#dc2626" : "#2563eb"}" />`;
    if (i % 2 === 0) {
      svg += `<text x="${sx(i).toFixed(1)}" y="${h - 14}" text-anchor="middle" font-size="10" fill="#475569">${(i * 10)}%</text>`;
    }
  });
  svg += `<circle cx="${sx(minIdx).toFixed(1)}" cy="${sy(prof[minIdx]).toFixed(1)}" r="5" fill="#dc2626" />`;
  svg += `<text x="${m.l + pw / 2}" y="${h - 2}" text-anchor="middle" font-size="10" fill="#64748b">阳极高度归一化位置 z/H (0% = 底面振动台, 100% = 顶面重锤)</text>`;
  svg += `<text x="${m.l + 8}" y="14" font-size="10.5" fill="#0f766e">均值 GABD: ${stage06.green_bulk_density_avg_g_cm3.toFixed(4)} g/cm³ · 鞍部最低: ${stage06.density_saddle_min_g_cm3.toFixed(4)} (z/H=${stage06.saddle_height_ratio_z_H.toFixed(2)})</text>`;
  svg += `</svg>`;
  container.innerHTML = svg;
}

export function renderBakingThermalCurve(container, stage08) {
  const hrs = stage08.curve_hours || [];
  const flue = stage08.curve_flue_temp_C || [];
  const surf = stage08.curve_surface_temp_C || [];
  const core = stage08.curve_core_temp_C || [];
  if (hrs.length === 0) return;

  const w = 680;
  const h = 250;
  const m = { l: 48, r: 22, t: 24, b: 34 };
  const pw = w - m.l - m.r;
  const ph = h - m.t - m.b;

  const maxH = Math.max(...hrs, 200);
  const maxT = Math.max(...flue, 1280) + 40;
  const sx = (t) => m.l + (t / maxH) * pw;
  const sy = (temp) => m.t + ph - (temp / maxT) * ph;

  let svg = `<svg viewBox="0 0 ${w} ${h}" width="100%" height="245" xmlns="${NS}">`;

  // Shaded 250-550C devolatilization band
  const y550 = sy(550);
  const y250 = sy(250);
  svg += `<rect x="${m.l}" y="${y550.toFixed(1)}" width="${pw}" height="${(y250 - y550).toFixed(1)}" fill="rgba(245, 158, 11, 0.10)" />`;
  svg += `<text x="${m.l + pw - 6}" y="${(y550 + 13).toFixed(1)}" text-anchor="end" font-size="9.5" fill="#b45309">250–550°C 沥青热解排挥发分高危区 (最大温差 ${stage08.max_dT_devol_C.toFixed(1)}°C)</text>`;

  [0, 300, 600, 900, 1200].forEach((t) => {
    const y = sy(t);
    svg += `<line x1="${m.l}" y1="${y.toFixed(1)}" x2="${m.l + pw}" y2="${y.toFixed(1)}" stroke="#e2e8f0" stroke-width="1" />`;
    svg += `<text x="${m.l - 6}" y="${(y + 3).toFixed(1)}" text-anchor="end" font-size="10" fill="#64748b">${t}°C</text>`;
  });

  const stepH = Math.ceil(maxH / 6 / 20) * 20;
  for (let th = 0; th <= maxH; th += stepH) {
    const x = sx(th);
    svg += `<line x1="${x.toFixed(1)}" y1="${m.t}" x2="${x.toFixed(1)}" y2="${m.t + ph}" stroke="#f1f5f9" stroke-width="1" />`;
    svg += `<text x="${x.toFixed(1)}" y="${h - 14}" text-anchor="middle" font-size="10" fill="#64748b">${th}h</text>`;
  }

  const linePts = (arr) => hrs.map((th, i) => `${sx(th).toFixed(1)},${sy(arr[i]).toFixed(1)}`).join(" ");
  svg += `<polyline points="${linePts(flue)}" fill="none" stroke="#dc2626" stroke-width="2.1" />`;
  svg += `<polyline points="${linePts(surf)}" fill="none" stroke="#d97706" stroke-width="2.0" stroke-dasharray="5,3" />`;
  svg += `<polyline points="${linePts(core)}" fill="none" stroke="#2563eb" stroke-width="2.4" />`;

  svg += `<line x1="${m.l + 10}" y1="12" x2="${m.l + 28}" y2="12" stroke="#dc2626" stroke-width="2.1" />`;
  svg += `<text x="${m.l + 32}" y="15" font-size="10.5" fill="#dc2626">火道烟气</text>`;
  svg += `<line x1="${m.l + 105}" y1="12" x2="${m.l + 123}" y2="12" stroke="#d97706" stroke-width="2" stroke-dasharray="5,3" />`;
  svg += `<text x="${m.l + 127}" y="15" font-size="10.5" fill="#b45309">阳极表面 (峰值 ${stage08.T_surface_peak_C.toFixed(0)}°C)</text>`;
  svg += `<line x1="${m.l + 275}" y1="12" x2="${m.l + 293}" y2="12" stroke="#2563eb" stroke-width="2.4" />`;
  svg += `<text x="${m.l + 297}" y="15" font-size="10.5" fill="#1d4ed8">阳极芯部 (峰值 ${stage08.T_core_peak_C.toFixed(0)}°C / 等效EBT ${stage08.EBT_C.toFixed(0)}°C)</text>`;

  svg += `</svg>`;
  container.innerHTML = svg;
}

export function renderCostWaterfall(container, economics) {
  const s = economics.subtotals;
  const rows = [
    { label: "原辅料与填充料", val: s.raw_materials_rmb_t, color: "#2563eb" },
    { label: "能源动力与水风", val: s.energy_rmb_t, color: "#0284c7" },
    { label: "制造人工与折旧", val: s.manufacturing_rmb_t, color: "#0f766e" },
    { label: "环保与动态脱硫", val: s.environmental_rmb_t, color: "#d97706" },
    { label: "蒸汽/残极冲减", val: s.credits_rmb_t, color: "#15803d" },
    { label: "吨阳极完全成本", val: economics.total_cost_rmb_t, color: "#0f172a" },
  ];

  const w = 440;
  const h = 230;
  const m = { l: 112, r: 70, t: 14, b: 14 };
  const pw = w - m.l - m.r;
  const maxVal = Math.max(...rows.map((r) => Math.abs(r.val)), 100);
  const rowH = (h - m.t - m.b) / rows.length;

  let svg = `<svg viewBox="0 0 ${w} ${h}" width="100%" height="225" xmlns="${NS}">`;
  rows.forEach((r, i) => {
    const y = m.t + i * rowH + 6;
    const bh = rowH - 12;
    const bw = (Math.abs(r.val) / maxVal) * pw;
    svg += `<text x="${m.l - 8}" y="${(y + bh / 2 + 4).toFixed(1)}" text-anchor="end" font-size="11" font-weight="${i === rows.length - 1 ? 700 : 500}" fill="#1e293b">${esc(r.label)}</text>`;
    svg += `<rect x="${m.l}" y="${y.toFixed(1)}" width="${Math.max(2, bw).toFixed(1)}" height="${bh.toFixed(1)}" rx="3" fill="${r.color}" opacity="${r.val < 0 ? 0.78 : 0.9}" />`;
    svg += `<text x="${(m.l + Math.max(2, bw) + 6).toFixed(1)}" y="${(y + bh / 2 + 4).toFixed(1)}" font-size="10.8" font-family="monospace" font-weight="600" fill="#0f172a">${r.val.toFixed(1)} 元</text>`;
  });
  svg += `</svg>`;
  container.innerHTML = svg;
}

export function renderBatchHistogram(container, metricStat, specLimit) {
  if (!metricStat || !metricStat.hist_counts || metricStat.hist_counts.length === 0) {
    container.innerHTML = `<div class="empty-chart-box">点击左侧「运行整批蒙特卡洛 &amp; 钻芯抽检」生成 16-Bin 分布直方图与 Cpk。</div>`;
    return;
  }

  const counts = metricStat.hist_counts;
  const edges = metricStat.hist_edges;
  const w = 540;
  const h = 240;
  const m = { l: 42, r: 22, t: 28, b: 36 };
  const pw = w - m.l - m.r;
  const ph = h - m.t - m.b;

  const xMin = edges[0];
  const xMax = edges[edges.length - 1];
  const span = Math.max(xMax - xMin, 1e-6);
  const maxC = Math.max(...counts, 1);

  const sx = (v) => m.l + ((v - xMin) / span) * pw;
  const sy = (c) => m.t + ph - (c / maxC) * ph;

  let svg = `<svg viewBox="0 0 ${w} ${h}" width="100%" height="235" xmlns="${NS}">`;

  // Shaded P05-P95 band
  const p05x = Math.max(m.l, Math.min(m.l + pw, sx(metricStat.p05)));
  const p95x = Math.max(m.l, Math.min(m.l + pw, sx(metricStat.p95)));
  svg += `<rect x="${p05x.toFixed(1)}" y="${m.t}" width="${Math.max(1, p95x - p05x).toFixed(1)}" height="${ph}" fill="rgba(59, 130, 246, 0.09)" />`;

  // Histogram bars
  for (let i = 0; i < counts.length; i++) {
    const bx = sx(edges[i]);
    const bw = Math.max(2, sx(edges[i + 1]) - bx - 1.5);
    const by = sy(counts[i]);
    const bh = m.t + ph - by;
    const mid = 0.5 * (edges[i] + edges[i + 1]);
    let bad = false;
    if (specLimit) {
      if (specLimit.min_val !== null && specLimit.min_val !== undefined && mid < specLimit.min_val) bad = true;
      if (specLimit.max_val !== null && specLimit.max_val !== undefined && mid > specLimit.max_val) bad = true;
    }
    svg += `<rect x="${bx.toFixed(1)}" y="${by.toFixed(1)}" width="${bw.toFixed(1)}" height="${bh.toFixed(1)}" rx="2" fill="${bad ? "#ef4444" : "#2563eb"}" opacity="0.82" />`;
  }

  // Nominal vs Mean (Jensen shift)
  const nomX = Math.max(m.l, Math.min(m.l + pw, sx(metricStat.nominal)));
  const meanX = Math.max(m.l, Math.min(m.l + pw, sx(metricStat.mean)));
  svg += `<line x1="${nomX.toFixed(1)}" y1="${m.t}" x2="${nomX.toFixed(1)}" y2="${m.t + ph}" stroke="#0f766e" stroke-width="1.8" stroke-dasharray="4,3" />`;
  svg += `<line x1="${meanX.toFixed(1)}" y1="${m.t}" x2="${meanX.toFixed(1)}" y2="${m.t + ph}" stroke="#1d4ed8" stroke-width="2.2" />`;

  // Spec limit line
  if (specLimit) {
    [specLimit.min_val, specLimit.max_val].forEach((lim) => {
      if (lim !== null && lim !== undefined && lim >= xMin - 0.1 * span && lim <= xMax + 0.1 * span) {
        const lx = Math.max(m.l, Math.min(m.l + pw, sx(lim)));
        svg += `<line x1="${lx.toFixed(1)}" y1="${m.t}" x2="${lx.toFixed(1)}" y2="${m.t + ph}" stroke="#b91c1c" stroke-width="2" />`;
        svg += `<text x="${lx.toFixed(1)}" y="${m.t - 6}" text-anchor="middle" font-size="9.5" font-weight="700" fill="#b91c1c">YS/T限值 ${lim}</text>`;
      }
    });
  }

  // Axis labels
  for (let i = 0; i <= 4; i++) {
    const val = xMin + (i / 4) * span;
    const x = sx(val);
    svg += `<text x="${x.toFixed(1)}" y="${h - 14}" text-anchor="middle" font-size="10" fill="#475569">${val.toFixed(span < 0.2 ? 3 : (span < 10 ? 2 : 1))}</text>`;
  }

  const jSign = metricStat.jensen_shift >= 0 ? "+" : "";
  svg += `<text x="${m.l}" y="13" font-size="10.5" fill="#0f766e">虚线: 额定点 ${metricStat.nominal}</text>`;
  svg += `<text x="${m.l + 150}" y="13" font-size="10.5" fill="#1d4ed8">实线: 整批均值 ${metricStat.mean} (Jensen漂移 ${jSign}${metricStat.jensen_shift})</text>`;
  svg += `<text x="${m.l + pw}" y="13" text-anchor="end" font-size="10.5" font-weight="700" fill="#0f172a">Cpk=${metricStat.cpk !== null ? metricStat.cpk : "--"}</text>`;
  svg += `</svg>`;
  container.innerHTML = svg;
}

export function renderVariancePareto(container, varianceDrivers) {
  if (!varianceDrivers || varianceDrivers.length === 0) {
    container.innerHTML = `<div class="empty-chart-box">点击「运行快速方差归因 (Sigma-Point)」计算各原料/工艺波动源对成品波动的方差占比。</div>`;
    return;
  }

  const top = varianceDrivers.slice(0, 8);
  const w = 460;
  const h = 240;
  const m = { l: 145, r: 58, t: 16, b: 14 };
  const pw = w - m.l - m.r;
  const maxPct = Math.max(...top.map((d) => d.variance_share_pct), 10);
  const rowH = (h - m.t - m.b) / top.length;

  let svg = `<svg viewBox="0 0 ${w} ${h}" width="100%" height="235" xmlns="${NS}">`;
  top.forEach((d, i) => {
    const y = m.t + i * rowH + 4;
    const bh = rowH - 8;
    const bw = (d.variance_share_pct / maxPct) * pw;
    const color = i === 0 ? "#dc2626" : (i <= 2 ? "#d97706" : "#2563eb");
    svg += `<text x="${m.l - 8}" y="${(y + bh / 2 + 4).toFixed(1)}" text-anchor="end" font-size="10.5" fill="#1e293b">${esc(d.label)}</text>`;
    svg += `<rect x="${m.l}" y="${y.toFixed(1)}" width="${Math.max(2, bw).toFixed(1)}" height="${bh.toFixed(1)}" rx="3" fill="${color}" opacity="0.86" />`;
    svg += `<text x="${(m.l + Math.max(2, bw) + 6).toFixed(1)}" y="${(y + bh / 2 + 4).toFixed(1)}" font-size="10.5" font-family="monospace" font-weight="600" fill="#0f172a">${d.variance_share_pct.toFixed(1)}%</text>`;
  });
  svg += `</svg>`;
  container.innerHTML = svg;
}

export function renderPitchViscosityCurve(container, stage05, pitchCfg) {
  const temps = stage05.pitch_visc_curve_T_C || [];
  const viscs = stage05.pitch_visc_curve_mPa_s || [];
  if (temps.length === 0) return;

  const w = 640;
  const h = 215;
  const m = { l: 56, r: 24, t: 24, b: 34 };
  const pw = w - m.l - m.r;
  const ph = h - m.t - m.b;

  const tMin = 140;
  const tMax = 210;
  const logMin = Math.log10(60);
  const logMax = Math.log10(Math.max(8000, ...viscs) * 1.15);

  const sx = (t) => m.l + ((t - tMin) / (tMax - tMin)) * pw;
  const sy = (v) => m.t + ph - ((Math.log10(Math.max(60, v)) - logMin) / (logMax - logMin)) * ph;

  let svg = `<svg viewBox="0 0 ${w} ${h}" width="100%" height="210" xmlns="${NS}">`;

  // Shaded optimal 100-350 mPa.s pore wetting window
  const y350 = sy(350);
  const y100 = sy(100);
  svg += `<rect x="${m.l}" y="${y350.toFixed(1)}" width="${pw}" height="${Math.max(2, y100 - y350).toFixed(1)}" fill="rgba(16, 185, 129, 0.12)" />`;
  svg += `<text x="${m.l + pw - 6}" y="${(y350 + 13).toFixed(1)}" text-anchor="end" font-size="9.5" fill="#047857">最佳孔隙渗入黏度窗 (100–350 mPa·s)</text>`;

  [100, 300, 1000, 3000].forEach((val) => {
    if (Math.log10(val) <= logMax) {
      const y = sy(val);
      svg += `<line x1="${m.l}" y1="${y.toFixed(1)}" x2="${m.l + pw}" y2="${y.toFixed(1)}" stroke="#e2e8f0" stroke-width="1" />`;
      svg += `<text x="${m.l - 6}" y="${(y + 3).toFixed(1)}" text-anchor="end" font-size="10" fill="#64748b">${val}</text>`;
    }
  });

  temps.forEach((t) => {
    const x = sx(t);
    svg += `<line x1="${x.toFixed(1)}" y1="${m.t}" x2="${x.toFixed(1)}" y2="${m.t + ph}" stroke="#f1f5f9" stroke-width="1" />`;
    svg += `<text x="${x.toFixed(1)}" y="${h - 14}" text-anchor="middle" font-size="10" fill="#64748b">${t}°C</text>`;
  });

  const pts = temps.map((t, i) => `${sx(t).toFixed(1)},${sy(viscs[i]).toFixed(1)}`).join(" ");
  svg += `<polyline points="${pts}" fill="none" stroke="#2563eb" stroke-width="2.4" />`;

  // Operating throat point
  const tTh = Math.max(tMin, Math.min(tMax, stage05.T_throat_C));
  const etaThMpa = stage05.eta_throat_Pa_s * 1000.0;
  svg += `<circle cx="${sx(tTh).toFixed(1)}" cy="${sy(etaThMpa).toFixed(1)}" r="4.5" fill="#dc2626" />`;
  svg += `<text x="${(sx(tTh) + 7).toFixed(1)}" y="${(sy(etaThMpa) - 5).toFixed(1)}" font-size="10" font-weight="600" fill="#dc2626">喉口渗透 ${tTh.toFixed(0)}°C (${etaThMpa.toFixed(0)} mPa·s)</text>`;

  if (pitchCfg && pitchCfg.viscosity_mode === "lab_two_point") {
    [
      [pitchCfg.T_visc_1_C, pitchCfg.visc_1_mPa_s],
      [pitchCfg.T_visc_2_C, pitchCfg.visc_2_mPa_s],
    ].forEach(([tp, vp]) => {
      if (tp >= tMin && tp <= tMax) {
        svg += `<rect x="${(sx(tp) - 4).toFixed(1)}" y="${(sy(vp) - 4).toFixed(1)}" width="8" height="8" fill="#d97706" stroke="#fff" stroke-width="1" />`;
      }
    });
  }

  svg += `<text x="${m.l + 8}" y="13" font-size="10.5" fill="#1d4ed8">β-树脂(TI-QI): ${stage05.beta_resin_wt_pct.toFixed(1)}% · 实际老化软化点: ${stage05.SP_effective_C.toFixed(1)}°C · 160°C=${stage05.pitch_visc_160C_mPa_s.toFixed(0)} / 180°C=${stage05.pitch_visc_180C_mPa_s.toFixed(0)} / 200°C=${stage05.pitch_visc_200C_mPa_s.toFixed(0)} mPa·s</text>`;
  svg += `</svg>`;
  container.innerHTML = svg;
}
