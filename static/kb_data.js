/**
 * Prebaked Carbon Anode Mechanistic Model Knowledge Base (11 Chapters, 100% Offline).
 * Every equation, parameter, and threshold reflects the live Python solvers in this platform.
 */

export const KB_CHAPTERS = [
  {
    id: "kb-00",
    code: "00",
    category: "overview",
    title: "全链路耦合架构与质量/缺陷传递总览",
    module: "batch_statistics/chain_runner.py",
    jumpMode: "single",
    jumpTab: "stage01",
    jumpSection: "sec-stage01",
    tags: ["全链路", "守恒定律", "缺陷遗传", "YS/T 285"],
    summary:
      "本平台串联从石油焦煅烧到环式炉焙烧的 8 大第一性原理工序（单次全链路求解 < 35 ms），将上游微观结构与缺陷种子无损传递至下游，实现“原料波动 → 过程工艺 → 熟阳极理化指标 → 电解吨铝净耗与成本”的完整闭环。",
    upstream: "生石油焦分析 / 外购煅后焦检斤指标、电解废残极、改质煤沥青、水风电价格基准",
    downstream: "YS/T 285-2022 全套熟阳极指标、全厂 8 工序红黄灯诊断、吨阳极完全成本与吨铝综合成本",
    equations: [
      {
        name: "1.000 t 合格熟阳极质量守恒闭环",
        nature: "守恒定律",
        formula:
          "m_ext_cpc + m_ext_butts + m_ext_pitch = m_green_dry\n" +
          "m_green_dry = (1 / (1 - r_reject_baked)) / (1 - dry_mass_loss_baking)",
        note: "扣减生碎内循环（不重复计入外部采购），保证外部采购原料质量精确等于入焙烧炉干基阳极总量，闭合误差 < 1e-6 t。",
      },
      {
        name: "三大物理不变量原则",
        nature: "守恒定律",
        formula:
          "(1) 磨粉/配料/混捏 40 级对数粒径网格质量分率严格归一: ∑ w_i = 1.0000\n" +
          "(2) Stage 04 三维沥青闭合统一上游 01–03 需用量增量（不重复线性叠加）\n" +
          "(3) Stage 07 测量不变量: GABD_measured_pre_cool 在入冷却水槽前于干热工位测完，不随吸水虚增",
        note: "严格区分守恒定律、热力学上限与经验工业关联。",
      },
      {
        name: "跨工序缺陷遗传链（隐性种子 → 宏观废品）",
        nature: "动力学与本构",
        formula:
          "01 罐心欠烧 → 02 粗粒富集 + 08 二次后收缩微裂纹\n" +
          "03 残极尘 Na / 叶轮冲仓 → 05 白点/欠沥青 + 08 基质选择性掉渣\n" +
          "05 喷水过量 / 07 水冷过吸 → 08 预热段蒸汽剥落 (P_steam)\n" +
          "04/05 过沥青冒油 + 07 急冷釉封 → 08 挥发期焦油内压鼓包 (P_tar)",
        note: "单一工段局部微偏常在下游放大，只有全链路联合求解才能识别“欠烧+高钠”“过沥青+水冷釉封”等跨工序陷阱。",
      },
    ],
    parameters: [
      { field: "coke_source_mode", name: "碳素原料来源模式", unit: "-", range: "green_coke_calcination / purchased_cpc", effect: "决定是否运行 Stage 01 罐式炉煅烧或直接使用外购煅后焦检斤指标" },
      { field: "baghouse_state_mode", name: "收尘仓瞬态给料状态", unit: "-", range: "nominal / flushing_spike / arching_trough", effect: "将 Stage 03 结拱/冲仓极值瞬时注入 Stage 04 实际配料" },
      { field: "vacuum_enabled", name: "成型抽真空开关", unit: "bool", range: "True / False", effect: "决定 Stage 06 模腔初始气压及截留气体的绝热膨胀回弹层裂风险" },
      { field: "green_cooling.cooling_mode", name: "生阳极冷却介质", unit: "-", range: "water_immersion / air_cooling", effect: "切换水槽浸水吸渗/热冲击模型 vs. 空冷对流蠕变/PAH 烟气模型" },
    ],
    outputs: [
      { name: "BABD (焙烧体积密度)", unit: "g/cm³", threshold: "≥ 1.53 (优选 ≥ 1.55)", meaning: "直接决定阳极机械强度、孔隙率与单位体积碳素装入量" },
      { name: "比电阻 (电阻率)", unit: "μΩ·m", threshold: "≤ 60.0 (优选 ≤ 55)", meaning: "炭块压降 ΔV = Δρ·J·L；按 J = 0.80 A/cm²、L = 0.40 m，每升高 1 μΩ·m 约增 3.2 mV、约 10 kWh/t-Al" },
      { name: "CO₂ / 空气反应性残余率", unit: "%", threshold: "CO₂ ≥ 83% · Air ≥ 75%", meaning: "表征晶型微晶匹配度及 Na/V/Ni/Fe/Ca 催化选择性掉渣损失" },
      { name: "估算吨铝净炭耗", unit: "kg-C/t-Al", threshold: "≤ 410 kg/t-Al", meaning: "耦合电化学当量 (334)、过量消耗、CO₂ 掉渣与空气烧损的最终指标；毛耗 = 净耗 / (1 - 残极率)" },
      { name: "熟块灰分 / S / Na / Ca / V / Ni / Fe / Si / F", unit: "% / ppm", threshold: "-", meaning: "九项元素质量平衡：骨料（含熟碎中残极 β）+ 沥青，除以焙烧后质量；非挥发元素全部保留，沥青 S 按结焦率保留，F 按保留系数（默认 1.0，上限）" },
      { name: "CTE / 热导率 k / 弹性模量 E / 抗热震参数 R", unit: "10⁻⁶/K · W/(m·K) · GPa · W/m", threshold: "CTE ≤ 4.4 · R ≥ 350", meaning: "热力与抗热震综合性能，经验关联输出在界面同步展示 90% 置信区间" },
    ],
    pitfalls: [
      "生坯体密 GABD 在生产线上位于成型出口、冷却水槽入口前的干态工位称重测尺，水冷吸水只会增加转运湿重并埋下入焙烧炉蒸汽剥落隐患，绝不能把吸水量算成 GABD 升高。",
      "全部 8 个模型与外层统计/API 已通过 57 项单元测试与黄金工业案例交叉验算。",
    ],
  },
  {
    id: "kb-01",
    code: "01",
    category: "process",
    title: "01 罐式煅烧炉 2D 移动床多相热解模型",
    module: "shaft_calciner_model/",
    jumpMode: "single",
    jumpTab: "stage01",
    jumpSection: "sec-stage01",
    tags: ["罐式炉", "Ca/Fe微量元素", "水套结垢反演", "双峰欠烧", "高硫爆米花"],
    summary:
      "针对顺流/逆流式罐式煅烧炉建立沿炉高 z 与半罐宽度 x (Nx=25 节点) 的二维移动床耦合 PDE，求解水分蒸发、四阶段挥发分与脱硫热解、铁催化活化能、高硫爆米花膨胀、碳微晶生长 (Lc/d002/真密度) 以及冷却水套结垢热阻 R_fouling 软测量反演。",
    upstream: "生石油焦水分、VM、Ash、S、V、Ni、Na、Ca、Fe、Si、粒度 dp 与粉焦率、HGI、火道温度、负压、排料量、水套温差",
    downstream: "向 Stage 02/03/04/08 输出真密度均值/分布、欠烧比例 under_calcined_pct、爆米花比例 over_puffed_pct、颗粒气孔率、Lc、脱硫率及 Ca/Fe/Na/V/Ni 含量",
    equations: [
      {
        name: "五组分生焦骨架拆分（绝热质量不变基准）",
        nature: "守恒定律",
        formula:
          "w_v1 = 0.44·VM, w_v2 = 0.45·VM, w_v3 = 0.11·VM + 0.004\n" +
          "w_v4 (可脱有机硫) = 0.65·S_db, w_S_fix = 0.27·S_db\n" +
          "f_skel_db = 1 - (w_v1 + w_v2 + w_v3 + w_v4 + w_S_fix)",
        note: "保证热解过程中碳骨架质量流 G_skel(x) 守恒，并区分近壁面高速滑移与罐心滞流 (wall_slip_factor)。",
      },
      {
        name: "铁催化脱硫活化能与高硫爆米花膨胀",
        nature: "动力学与本构",
        formula:
          "E4 = 425,000 - 2.0 · clip(Fe_ppm - 250, -150, 800)  [J/mol]\n" +
          "d_eps_puff ~ 4.5 · (1 + 0.40·S_db) · (-dw4)",
        note: "铁元素降低 C-S 键热解能垒；高硫生焦在 1200–1380°C 急剧脱硫时，内部气体微爆裂使颗粒气孔率剧增至 35%+（VBD 骤降但真密度虚高）。",
      },
      {
        name: "冷却水套结垢热阻 R_fouling 软测量反演",
        nature: "守恒定律",
        formula:
          "Q_cw_meas = (M_cw / N_pots) · c_p,w · (T_cw_out - T_cw_in)\n" +
          "以 16 步二分法在 [0, 0.12] m²·K/W 反演 R_fouling，使模拟散热 Q_cw_pred(R_fouling) = Q_cw_meas",
        note: "开启 auto_calibrate_fouling 后，当水套温差偏低且排料温度异常升高时自动识别水垢堵塞。",
      },
      {
        name: "Fischbach 最高处理温度 (HTT) 主控微晶与真密度发育",
        nature: "经验关联",
        formula:
          "T_HTT,eff = T_peak + 15.0 · ln((0.15 + τ_eff,1200 / 1800) / 1.15)\n" +
          "Lc = 1.22 + oti_lc / (1 + exp(-(T_HTT,eff - 1169) / 105))",
        note: "石油焦真密度与 Lc 以最高处理温度 T_peak 为主控变量，高温停留时间 τ 仅产生对数级次要修正；若过拉罐导致罐心峰值温度与停留时间双不足 (ρ_true_std > 0.025)，触发 BIMODAL_SHRINKAGE_TRAP。",
      },
    ],
    parameters: [
      { field: "green_coke.shot_coke_pct / purchased_cpc.rho_vbd_g_cm3", name: "弹丸焦含量与煅后焦振实密度 VBD", unit: "% / g/cm³", range: "弹丸焦 0–60% · VBD 0.78–0.94", effect: "VBD 反映颗粒形貌与堆积能力；弹丸焦呈各向同性球状镶嵌结构，显著推高阳极 CTE 并降低抗热震参数 R" },
      { field: "green_coke.S_db_wt_pct / Fe_ppm / Ca_ppm", name: "生焦硫分与微量元素", unit: "% / ppm", range: "S 0.5–6% · Ca/Fe 20–1500", effect: "S 驱动脱硫膨胀与环保成本；Fe 催化脱硫与空气氧化；Ca/Na 催化 CO₂ 反应" },
      { field: "calciner_op.T_flue_2_C / T_flue_8_C", name: "2层/8层火道温度", unit: "°C", range: "2层 1280–1380 · 8层 1000–1150", effect: "顺流炉中2层为挥发分主燃烧最高温区(默认1310°C)，8层为排烟端(默认1100°C)；3–5层高温平台随排料量与挥发分延展" },
      { field: "calciner_op.M_dis_kg_h", name: "单罐排料量 (匹配料罐尺寸 L×W×H)", unit: "kg/h", range: "55–145 (大罐默认 110)", effect: "停留时间与排料量成反比；大料罐 (2.10×0.36×5.50 m) 配 110 kg/h 可热透，超负荷拉罐(>130 kg/h)导致罐心双峰欠烧与排料过热" },
      { field: "calciner_geom.R_fouling / auto_calibrate_fouling", name: "水套结垢热阻 / 软测量反演", unit: "m²·K/W", range: "0–0.12", effect: "影响冷却段热回收能力、出罐排料温升与余热蒸汽产量" },
    ],
    outputs: [
      { name: "rho_true_mean_g_cm3", unit: "g/cm³", threshold: "2.05–2.075", meaning: "煅后焦加权平均真密度；偏低意味着欠烧，偏高但 VBD 低可能是硫膨胀" },
      { name: "under_calcined_pct / over_puffed_pct", unit: "%", threshold: "< 5%", meaning: "直接决定下游 Stage 02 三族群选择性破碎比例与 Stage 08 后收缩裂纹" },
      { name: "porosity_particle_pct", unit: "%", threshold: "17%–22%", meaning: "颗粒开闭孔率均值，决定 Stage 04 孔隙渗入需沥青量" },
      { name: "Q_cw_per_pot_kW / yield_wet_pct", unit: "kW / %", threshold: "实收 ~78–86%", meaning: "用于 Stage 10 计算生焦单耗与余热锅炉蒸汽抵扣收益" },
    ],
    pitfalls: [
      "不要只盯“平均真密度”：高排料过拉罐时平均真密度往往仍在 2.03 g/cm³ 左右，但内部已经形成壁面 2.065 / 罐心 2.005 的严重双峰结构。",
      "若厂内没有煅烧炉，可在 01 面板顶部直接切换为「外购煅后焦直投」，跳过求解器直接录入入厂检测指标。",
    ],
  },
  {
    id: "kb-01b",
    code: "01b",
    category: "process",
    title: "01b 中碎筛分（闭路破碎 · 纯质量守恒）",
    module: "crushing_screening_model/",
    jumpMode: "single",
    jumpTab: "stage02_04",
    jumpSection: "sec-stage01b",
    tags: ["中碎筛分", "筛上返回", "粒级边界可调", "仓内混料矩阵", "磨粉给料"],
    summary:
      "煅后焦经破碎后过筛，大于 d1 的筛上物 n 返回破碎，其余分入粗仓 a、中仓 b、细仓 c。各仓占比和每个仓里实际夹带的粗/中/细颗粒比例全部手动输入。本模块只用质量守恒，不含任何经验常数；算出的三仓粒度分布直接替换配料模块原来写死的超粒/欠粒假设，细仓的分布同时作为磨粉给料。",
    upstream: "罐式炉煅烧或外购煅后焦（只用到质量，不改变化学成分）",
    downstream: "粗/中/细三仓 40 级粒度分布 → 04 配料；细仓分布（d50、RR 指数 n、<0.075 mm 占比）→ 02 磨粉给料；各仓供需差额与磨粉抽取比例 → 诊断",
    equations: [
      {
        name: "闭路破碎筛分质量平衡",
        nature: "守恒定律",
        formula:
          "筛分给料 F = m + n，循环负荷 CL = n / m\n" +
          "产品 a + b + c = m × (1 - 粉尘损失率)，粉尘部分计入收尘\n" +
          "各仓产量 M_k = s_k × 产品量",
        note: "稳态下筛上物 n 只在破碎机与筛子之间循环，不进入产品。",
      },
      {
        name: "仓内混料矩阵与真实粒级产出",
        nature: "守恒定律",
        formula:
          "P_kj = 第 k 仓中真实属于粒级 j 的颗粒占比（每行合计 100%）\n" +
          "真实粒级 j 的总产出 M_j_true = Σ_k M_k × P_kj\n" +
          "粒级 j 的筛分效率 E_j = M_j × P_jj / M_j_true",
        note: "粒级定义：粗 = d2–d1，中 = d3–d2，细 = < d3（无下限）。默认粗仓夹带 9% 中颗粒和 3% 细颗粒、中仓夹带 12% 细颗粒。",
      },
      {
        name: "各仓 40 级粒度分布",
        nature: "守恒定律",
        formula:
          "w_k(d) = Σ_j P_kj × φ_j(d)\n" +
          "φ_粗、φ_中：粒级内对数均匀；φ_细：(1 - f75) 对数均匀于 75 μm–d3 + f75 对数均匀于 2–75 μm",
        note: "粒级内的分布形状是唯一的假设项（对数均匀），f75 为细料中小于 0.075 mm 的占比，可输入。",
      },
      {
        name: "供需核对与磨粉抽取",
        nature: "守恒定律",
        formula:
          "需求_k = 产品量 × 配方权重_k / (粗 + 中 + 细 + 磨粉权重)\n" +
          "细仓差额 = M_c - (配方细料需求 + 磨粉给料需求)\n" +
          "磨粉抽取比例 q = 磨粉需求 / M_c",
        note: "差额只作诊断，不改配方；缺口超过产品量 1% 时给出告警。",
      },
    ],
    parameters: [
      { field: "screening.m_fresh_t / n_oversize_return_t", name: "新鲜煅后焦量 m / 筛上返回量 n", unit: "t", range: "n/m 一般 < 40%", effect: "决定循环负荷；不影响产品粒度分布本身" },
      { field: "screening.d1_mm / d2_mm / d3_mm", name: "粒级边界", unit: "mm", range: "默认 8 / 5 / 2，可设 10 / 6 / 2 等", effect: "同步决定配料模块的粗/中/细粒级范围" },
      { field: "screening.share_a/b/c_pct", name: "粗/中/细仓占比", unit: "%", range: "合计 100", effect: "与配方需求对比得出各仓盈亏" },
      { field: "screening.P_a / P_b / P_c", name: "仓内粗/中/细组成", unit: "%", range: "每行合计 100", effect: "混料越多，配料实际级配越偏离设计，堆积密度与沥青需求随之变化" },
      { field: "screening.fine_lt75um_pct", name: "细料中 <0.075 mm 占比", unit: "%", range: "0–60", effect: "影响细仓分布和磨粉给料粒度" },
    ],
    outputs: [
      { name: "screening_efficiency_pct (粗/中/细)", unit: "%", threshold: "低于 80% 告警", meaning: "真实属于该粒级的颗粒中，进入对应仓的比例" },
      { name: "circulating_load_pct", unit: "%", threshold: "高于 40% 告警", meaning: "筛上返回量与新鲜料之比" },
      { name: "surplus_a/b/c_t", unit: "t", threshold: "缺口 > 产品量 1% 告警", meaning: "筛分产出与配方需求之差" },
      { name: "mill_draw_from_c_pct", unit: "%", threshold: "-", meaning: "细仓中被抽去磨粉的比例" },
    ],
    pitfalls: [
      "粗仓、中仓里夹带的细颗粒会让配料的实际级配比设计更细，同样的配方比例下堆积密度和最佳沥青量都会变；换筛网或筛网磨损后应重新填写仓内组成。",
      "粒级边界改成 10 / 6 / 2 时，配料模块的粗/中/细范围会跟着变，不需要另外修改。",
    ],
  },
  {
    id: "kb-02",
    code: "02",
    category: "process",
    title: "02 闭路磨粉分级 3-族群群体平衡模型 (PBM)",
    module: "fine_grinding_model/",
    jumpMode: "single",
    jumpTab: "stage02_04",
    jumpSection: "sec-stage02",
    tags: ["球磨机", "立磨VRM", "28级PBM", "铁磨损污染", "选择性破碎"],
    summary:
      "在 28 级对数粒径网格上建立闭路粉磨系统（多级串联全混釜 + 动态/静态选粉回粉循环），对比立磨 VRM（默认设备：多循环料床挤压与颗粒间剪切磨蚀 + 变频转子笼动选粉机，与球磨具有相当的颗粒圆度与堆积体密，且粗尾切割更干净、批次细度更均匀、低电耗、极低铁污染）与球磨机（钢球冲击研磨，电耗与铁磨损较高），严格分离几何外比表面积与 Blaine 比表面积，并采用 Bond 功指数定律核算比能耗。",
    upstream: "Stage 01 输出的真密度、颗粒气孔率、欠烧比例、爆米花比例、微量元素 Fe/S/Ash；给料粒度取自 01b 筛分细仓 c（d50、RR 指数、<0.075 mm 占比）。平台默认磨粉设备为立磨，单工况默认按目标 -75 μm 自动反算选粉机转速；批次波动下立磨变频动选粉机对给料波动具有在线稳细度补偿优势",
    downstream: "向 Stage 03/04 输出 28 级细粉粒度分布、-75μm/-45μm/-10μm 比例、几何外比表与 Blaine 比表面积、球形度 ψ、Bond 比电耗 kWh/t 及钢球磨损新增 Fe_ppm",
    equations: [
      {
        name: "三族群稳态闭路 PBM 线性矩阵求解",
        nature: "守恒定律",
        formula:
          "每级全混釜 (I + (τ/n)·S_p - (τ/n)·B_p·S_p)·w_out = w_in\n" +
          "闭路回粉循环满足 f_feed + C_load · r_coarse = m_in, 选粉分级曲线 κ_VRM = 3.05 > κ_BM = 2.10",
        note: "严格守恒质量流，通过分级扫描 + Illinois 割线法快速反算满足目标 -75μm 细度所需的选粉机转速 N_sep_rpm。",
      },
      {
        name: "立磨 VRM 多循环料床剪切磨蚀 vs. 球磨机对比",
        nature: "动力学与本构",
        formula:
          "立磨 VRM: 多循环料床挤压+颗粒间剪切 w_att ~ 0.28（球形度 ψ≈0.777，堆积体密与球磨相当），动态笼式选粉切割更陡（D90 更小、无粗颗粒跑粗，批次均匀性更优），铁磨损仅 ~3 ppm\n" +
          "球磨机: 钢球冲击+研磨 w_att ~ 0.32（ψ≈0.778，超细与粗尾略宽），铁磨损 ΔFe ~ 30–45 ppm",
        note: "修正了早期把立磨当成单次脆性劈裂的偏差；仅当挡料圈过低导致料床坍塌 (h_bed < 16 mm) 时立磨颗粒圆度才会劣化并触发料床振动告警。",
      },
      {
        name: "Bond 功指数粉碎能耗定律与几何/Blaine 比表分离",
        nature: "经验关联",
        formula:
          "W_Bond = 10 · W_i · (1/√P_80 - 1/√F_80)，W_i 优先取实测，无实测时由 HGI 换算 W_i = 515 / HGI^0.82 并标注\n" +
          "S_geom = ∑ w_i · 6e4 / (ψ·ρ_true·d_i)，  S_Blaine = k_rough · S_geom（沥青液膜需求仅与 Blaine 关联）",
        note: "球磨轴功率含钢球荷载提升基值 + Bond 粉碎功；立磨无钢球空载提升损耗，总比电耗较球磨低约 35%。",
      },
      {
        name: "选择性粉碎与高硫焦/欠烧焦分离偏析",
        nature: "经验关联",
        formula:
          "易磨/脆性系数 μ_p = [1.0 (正常焦), 0.64 (欠烧韧性焦), 1.72 (高硫脆性焦)]\n" +
          "脆性高硫焦优先富集到 <10μm 粘结相基质中，韧性欠烧焦滞留在 >75μm 粗粉中。",
        note: "解释了为何混配部分高硫焦后，基质侧实际含硫与催化剂浓度高于平均值。",
      },
    ],
    parameters: [
      { field: "grinding_op.mill_type", name: "磨粉设备选型", unit: "-", range: "ball_mill / vertical_roller_mill", effect: "决定颗粒形貌 ψ、超细粉占比、钢球铁磨损及粉磨吨电耗" },
      { field: "grinding_op.target_minus_75um_pct", name: "目标细度 (-75 μm)", unit: "%", range: "50–80%", effect: "中国阳极典型控制 60–68%；过细急剧推高比表面积与沥青需用量" },
      { field: "grinding_op.Q_air_m3_h", name: "系统通风/扫风风量", unit: "m³/h", range: "8000–36000", effect: "风量过低导致球磨粉料滞留垫层缓冲（饱磨）、细粉过磨" },
      { field: "ball_mill.ball_wear_age_h / vrm.P_hyd_MPa", name: "球龄磨损 / 立磨碾磨压力", unit: "h / MPa", range: "0–3000 h / 4–12 MPa", effect: "球龄越长有效球径减小、铁磨损及电耗升高" },
    ],
    outputs: [
      { name: "blaine_ssa_cm2_g / sphericity", unit: "cm²/g / -", threshold: "3200–4500 / 0.65–0.80", meaning: "决定 Stage 04 表面液膜沥青需用量与糊料屈服流动性" },
      { name: "specific_energy_kWh_t", unit: "kWh/t", threshold: "球磨 ~42 · 立磨 ~28", meaning: "直接计入 Stage 10 制粉动力电费成本" },
      { name: "delta_Fe_wear_ppm", unit: "ppm", threshold: "< 45 ppm", meaning: "叠加进入细粉灰分与 Fe 含量，影响空气反应性" },
      { name: "puffed_in_ultrafines_lt10um_pct", unit: "%", threshold: "< 15%", meaning: "高硫焦在 <10μm 基质粉中的选择性富集度" },
    ],
    pitfalls: [
      "立磨正常运行时料床剪切磨蚀充分，成品阳极体密与球磨相当且粒度分布更均匀；但需避免挡料圈磨损过低或喷口环风速失衡引起料床变薄振动。",
    ],
  },
  {
    id: "kb-03",
    code: "03",
    category: "process",
    title: "03 多支路收尘与粉体给料动力学",
    module: "baghouse_dust_model/",
    jumpMode: "single",
    jumpTab: "stage02_04",
    jumpSection: "sec-stage03",
    tags: ["收尘粉", "Geldart C", "结拱冲仓", "残极冰晶石Na", "失重秤"],
    summary:
      "对成型车间磨粉风选尾气、破碎筛分扬尘与残极抛丸清理三大除尘支路建立气固逃逸分离核，量化 Geldart C 类极细粉体的内聚结拱与机械冲仓波动包络（失重秤 vs. 刚性叶轮 vs. 脉冲直落），并追踪残极尘中冰晶石 Na 的基质选择性毒化。",
    upstream: "Stage 01/02 粒度、真实密度及灰分/钠/铁含量，三支路抽风风速、预分离器漏粗率、布袋破损率及给料机选型",
    downstream: "向 Stage 04/05/08 输出收尘粉粒度/比表、结团屈服强度 agglomerate_yield_stress_kPa、标称/波谷/波峰三态配方占比及 Na_matrix 毒化负荷",
    equations: [
      {
        name: "三支路扬尘旋风分离逃逸核",
        nature: "动力学与本构",
        formula:
          "d_cut = k_cyc / sqrt(v_cyclone_in),  η_esc(d_i) = 1 / (1 + (d_i / d_cut)^2.4)\n" +
          "支持机理核 (mechanistic_kernel) 与实测对数正态反推 (lognormal_measured) 双模式",
        note: "筛分与残极清理抽风风速偏大或预分离器跑粗漏风，会把 >45μm 粗颗粒带入收尘仓，打乱配方稳定。",
      },
      {
        name: "Geldart C 类内聚结拱-冲仓 (Arching–Flushing) 包络",
        nature: "经验关联",
        formula:
          "Hausner Ratio HR = ρ_tapped / ρ_loose,  ξ_coh = clip((HR - 1.25) / 0.30, 0.2, 1.8)\n" +
          "失重秤: r_BH ∈ [0.90·r_nom, 1.10·r_nom];  刚性叶轮: r_BH 可跌至 0.1× 或骤冲至 2.8×r_nom",
        note: "极细粉 (<10μm) 内聚力极强且易夹气，刚性叶轮收尘仓极易“架桥结拱 → 突然坍塌冲仓”，引发瞬间严重过/欠沥青波动。",
      },
      {
        name: "残极清灰钠基质选择性富集毒化",
        nature: "守恒定律",
        formula:
          "Na_dust = (M_mill·Na_coke + M_screen·Na_coke + M_butt·Na_butt_dust) / M_dust_tot\n" +
          "Na_matrix = (1 - η_BH)·Na_coke + η_BH·Na_dust",
        note: "电解废残极表面的冰晶石粉尘 (Na ~1800–2500 ppm) 远细于骨料，一旦回收到收尘仓再进入配料，将集中在粘结相基质中剧烈催化 CO₂ 掉渣。",
      },
    ],
    parameters: [
      { field: "baghouse_dosing.dosing_mode", name: "收尘粉给料计量方式", unit: "-", range: "loss_in_weight_feeder / rotary_valve_silo / direct_pulse_dump", effect: "决定收尘粉掺入比瞬时振幅与沥青需求波动 ±%" },
      { field: "baghouse_state_mode", name: "单工况给料瞬态点", unit: "-", range: "nominal / flushing_spike / arching_trough", effect: "单工况诊断可直接切至波峰/波谷状态观察对下游白点与欠沥青的冲击" },
      { field: "baghouse_streams.butt_stream_enabled", name: "残极清灰是否并入收尘仓", unit: "bool", range: "True / False", effect: "并入后回收了碳粉，但显著推高基质 Na 与灰分（极易引发 CO₂ 掉渣）" },
      { field: "baghouse_streams.pre_separator_leak_frac", name: "旋风预分离跑粗漏风率", unit: "frac", range: "0.0–0.40", effect: "跑粗降低比表面积但破坏颗粒均匀性" },
    ],
    outputs: [
      { name: "pitch_demand_swing_wt_pct", unit: "%", threshold: "≤ ±0.15%", meaning: "结拱-冲仓瞬时导致的理论沥青需求跳变幅度；刚性叶轮常达 ±0.8%" },
      { name: "agglomerate_yield_stress_kPa", unit: "kPa", threshold: "2.0–4.5", meaning: "决定 Stage 05 混捏时能否打散干粉假团聚体（白点缺陷源）" },
      { name: "Na_dust_ppm / Ash_dust_wt_pct", unit: "ppm / %", threshold: "Na < 350", meaning: "收尘粉的钠与灰分浓度，直接传递至 Stage 08" },
    ],
    pitfalls: [
      "把残极清理除尘灰直接打回成型收尘仓是行业隐形杀手：看似只多回配了 1% 的粉，却把上千 ppm 的电解冰晶石精确铺在了最脆弱的沥青焦基质网络里。",
    ],
  },
  {
    id: "kb-04",
    code: "04",
    category: "process",
    title: "04 七路配料与 40 级 De Larrard CPM 堆积模型",
    module: "proportioning_packing_model/",
    jumpMode: "single",
    jumpTab: "stage02_04",
    jumpSection: "sec-stage04",
    tags: ["七路配料", "40级CPM", "三维沥青闭合", "生碎回熔", "收缩冲突"],
    summary:
      "在 40 级对数粒径网格（0.92 μm – 18.17 mm）上融合粗、中1、中2、球磨粉、收尘粉、生碎返回、残极返回七路骨料，求解热态生碎解离与旧沥青回熔抵扣、De Larrard 可压缩堆积模型 (CPM) 最紧密堆积分数 Φ，并实现孔隙渗入 + 空隙填充 + 表面液膜三维最佳沥青闭合。",
    upstream: "Stage 01/02/03 骨料密度、开口气孔、细粉 PSD 与化学成分，生碎与残极性质、实际新沥青配比",
    downstream: "向 Stage 05/06/07/08 输出理论最佳新沥青需用量、过/欠沥青余量 pitch_excess、堆积紧密度 Φ、40 级冷/热 PSD、S/Na/Ca/V/Ni/Fe 混合化学与收缩冲突指数",
    equations: [
      {
        name: "De Larrard 可压缩堆积模型 (CPM)",
        nature: "动力学与本构",
        formula:
          "γ_i = β_i / [ 1 - ∑_{j<i} (1 - β_i + b_ij·β_i·(1 - 1/β_j))·y_j - ∑_{j>i} (1 - a_ij·β_i/β_j)·y_j ]\n" +
          "K_cpm = ∑_i (y_i / β_i) / (1/Φ - 1/γ_i)",
        note: "显式刻画松动效应 a_ij (大颗粒被细粉撑开) 与边壁效应 b_ij，以及颗粒球形度 ψ 对单粒级固有堆积密实度 β_i 的修正。",
      },
      {
        name: "三维体积闭合最佳新沥青需用量（液膜仅与 Blaine 关联）",
        nature: "守恒定律",
        formula:
          "V_surface_film = 1.72e-4 · A_Blaine_tot  （A_geom 与 A_Blaine 严格分开定义）\n" +
          "V_pitch_opt = V_pore_infil + V_void_fill + V_surface_film\n" +
          "m_new_pitch_opt = V_pitch_opt · ρ_pitch - m_remelted_old_pitch",
        note: "几何外比表面积不含颗粒表面粗糙度因子，沥青包覆液膜体积严格绑定 Blaine 透气比表面积；生碎旧沥青按 70% 回熔效率抵扣新沥青需求。",
      },
      {
        name: "焙烧热胀冷缩冲突指数",
        nature: "经验关联",
        formula:
          "shrink_conflict_idx = f(W_baked_scrap, under_calcined_coke_pct, dLc_mismatch)",
        note: "高配比刚性零收缩残极与高比例欠烧后收缩生焦混配时，焙烧中骨架内应力撕裂剧增。",
      },
    ],
    parameters: [
      { field: "recipe_weights.*", name: "七路干料配比权重", unit: "%", range: "自动归一化至 100%", effect: "粗/中1/中2决定骨架堆密度 Φ，球磨粉/收尘粉主导外部比表面积，生碎/残极分别带来回熔沥青与 Na 负荷" },
      { field: "pitch.actual_new_pitch_paste_wt_pct", name: "实际新沥青配比 (占糊料%)", unit: "%", range: "11.5–18.0%", effect: "决定 pitch_excess 余量：负值引起干糊白点与水冷高吸水，正值过高引起表皮釉封与焦油胀裂" },
      { field: "paste_target.K_cpm", name: "振动/混捏压实指数 K_cpm", unit: "-", range: "4.5–14.0", effect: "标准振动成型压实度取 9.0；越大表示外力压实越接近理论最紧密堆积" },
      { field: "scrap_props.Na_butt_ppm", name: "残极块含 Na", unit: "ppm", range: "250–1800", effect: "电解残极净化水平；残极配比 20% 时每多 500 ppm 将明显降低 CO₂ 残余率" },
    ],
    outputs: [
      { name: "packing_fraction_Phi", unit: "-", threshold: "0.78–0.83", meaning: "40 级颗粒热态混合后紧密度；断档级配会导致 Φ 跌至 0.74 以下" },
      { name: "optimal_new_pitch_paste_wt_pct", unit: "%", threshold: "通常 14.3%–15.4%", meaning: "使孔隙、颗粒间隙和表面液膜刚好全闭合的最佳新沥青比例" },
      { name: "pitch_excess_wt_pct", unit: "%", threshold: "[-0.25, +0.25]%", meaning: "实际与理论最佳之差，最灵敏的工艺操纵锚点" },
      { name: "V_pore_infil / V_void_fill / V_surface_film", unit: "L/100kg", threshold: "-", meaning: "三维沥青体积三大去向分项明细" },
    ],
    pitfalls: [
      "生碎配比增加时别忘了回熔沥青！每多加 10% 生碎（含约 14.5% 旧沥青），约等于自带 1 kg/100kg 有效旧沥青，需相应下调新沥青阀门。",
    ],
  },
  {
    id: "kb-05",
    code: "05",
    category: "process",
    title: "05 煤沥青流变、预热与间歇式混捏锅模型",
    module: "preheating_kneading_model/",
    jumpMode: "single",
    jumpTab: "stage05_07",
    jumpSection: "sec-stage05",
    tags: ["TI/QI/β树脂", "多温度黏度", "中国式间歇混捏锅", "干混均温", "过满死角"],
    summary:
      "刻画干料预热“细热粗冷”双温差滞后、改质煤沥青 TI/QI/中间相 QI/β-树脂 (= TI - QI) 与多温度黏温流变（支持 VFT 理论拟合与化验室两点实测黏度标定），并重点以中国式间歇式 Σ 桨混捏锅 (batch_sigma_kneader) 为主力，模拟干混均热脱湿、湿混捏合、装料过满死角与喷水闪蒸冷却。",
    upstream: "Stage 04 热态 40 级 PSD、堆积 Φ、沥青孔隙/空隙/液膜体积、比表面积与结团屈服强度",
    downstream: "向 Stage 06/08 输出成型入模温度 T_forming_inlet、糊料屈服应力 τ_yield、塑性指数、孔隙有效渗透率 ξ_infil、白点缺陷率、二次破碎后 PSD 与炭键锚定度",
    equations: [
      {
        name: "β-树脂润湿与 QI 滤饼堵孔阻塞",
        nature: "动力学与本构",
        formula:
          "β_resin = max(0, TI_wt_pct - QI_wt_pct)\n" +
          "φ_wet = clip(0.55 + 0.022·β_resin, 0.35, 1.08)\n" +
          "ζ_QI = 1 / [1 + 0.035·max(QI - 10.5, 0)^1.3 + 0.085·max(mesophase_QI - 2.0, 0)^1.4]",
        note: "β-树脂（TI-QI）越充足，沥青在焦粒表面铺展渗入能力与焙烧粘结焦强度越高；但过高的原生 QI 与中间相会在微孔喉口架桥堵孔，使渗入率暴跌。",
      },
      {
        name: "煤沥青三点 VFT 黏温方程与单点估算标注",
        nature: "动力学与本构",
        formula:
          "三点标定 VFT: ln η(T) = ln A + B / (T - T_0)，由软化点等黏基准 (T_SP, η_SP≈1000 Pa·s) + 两个实测温度黏度 (T_1, η_1)、(T_2, η_2) 闭式解出 (A, B, T_0)\n" +
          "仅软化点输入: η(T) = 5.2e-4 · exp(780 / (T - (SP_eff - 52))) · f(QI)，界面显式标注“估算”",
        note: "VFT 含 A、B、T_0 三个自由参数，必须由软化点等黏锚点加两个高温实测黏度点唯一确定，并随混捏老化 ΔSP 平移 T_0。",
      },
      {
        name: "中国式间歇式混捏锅 (Σ 桨)：干混预热合一 + 湿混动力学",
        nature: "动力学与本构",
        formula:
          "干混预热合一（不加沥青先将骨料升温至 150–160°C）: dT_lag_after = dT_lag · exp(-t_dry / 6.5)\n" +
          "液态沥青入锅温 T_pitch_spray_C（由导热油伴热保温后的液态沥青喷入混捏锅时的温度，通常 175–195°C）\n" +
          "装料过满死角因子: dead_zone = 1 + 3.4·max(fill - 0.72, 0)^1.4 + 1.5·max(0.45 - fill, 0)^1.3\n" +
          "单锅周期 t_cycle = t_dry + t_wet + 7.0 [min]，单锅小时产能 = (charge_kg/1000)·(60 / t_cycle)",
        note: "在中国间歇式混捏锅工况下，干混与预热是在同一锅内不加沥青先完成的；相比双轴或强力机，间歇 Σ 桨机械冲击弱、二次破碎少 (<1%)，但装料超 76% 会出现严重死角与白点。",
      },
      {
        name: "喷水闪蒸冷却与 Bingham 糊料流变",
        nature: "守恒定律",
        formula:
          "T_form_in = T_knead_hot - [(2.26·w_spray·η_evap + 0.31·w_spray)/c_p + 5.5·(P_suc/0.8)^0.35]\n" +
          "w_moist_res = 0.1·w_spray·(1 - η_evap),   I_plast = 100 / (1 + (τ_yield / 23.5)^1.35)",
        note: "抽风负压 P_suc 不足或喷水量过大导致水分未闪蒸排净，残留水分会在焙烧预热段直接引发蒸汽爆裂。",
      },
    ],
    parameters: [
      { field: "pitch.TI_wt_pct / QI_wt_pct / mesophase_QI_wt_pct", name: "TI / QI / 中间相 QI", unit: "%", range: "TI 15–45% · QI 1–22%", effect: "TI-QI 即为 β-树脂；高 β 树脂强化润湿与抗压，高 QI 引起滤饼堵孔与假自由沥青" },
      { field: "pitch.viscosity_mode", name: "沥青黏温计算模式", unit: "-", range: "vft_from_sp / lab_two_point", effect: "可切换化验室实测两点黏度反演，精准还原特定供应商沥青的高低温流变斜率" },
      { field: "kneader_cooler.kneader_type", name: "混捏机型选择", unit: "-", range: "batch_sigma_kneader / twin_shaft_continuous / intensive_mixer", effect: "中国主力为 batch_sigma_kneader 间歇混捏锅；强力机分散强但易压碎多孔焦" },
      { field: "kneader_cooler.t_dry_mix_min / t_wet_knead_min / fill_degree", name: "干混 / 湿混时间与装料填充率", unit: "min / frac", range: "干0–30 · 湿10–80 · 填充0.3–0.95", effect: "干混消除粗粒冷芯；填充率 >0.76 触发死角，过长高夹套温引起沥青热老化" },
    ],
    outputs: [
      { name: "beta_resin_wt_pct / pitch_visc_160/180/200C", unit: "% / mPa·s", threshold: "β ≥ 16%", meaning: "表征粘结剂活性树脂含量及多温度点黏度轮廓" },
      { name: "pore_infiltration_efficiency_pct", unit: "%", threshold: "≥ 88%", meaning: "未渗入的沥青会变成“假自由沥青”，引发成型冒油与焙烧涨裂" },
      { name: "white_spot_defect_pct", unit: "%", threshold: "≤ 1.8%", meaning: "未分散收尘干粉团块占比，增大焙烧后透气度" },
      { name: "batch_cycle_time_min / kneader_throughput_t_h", unit: "min / t/h", threshold: "周期 ~45–55 min", meaning: "间歇混捏锅单锅节拍与小时产出能力" },
    ],
    pitfalls: [
      "改质沥青并非“软化点一致就黏度一样”：不同煤焦油基沥青的 β-树脂和两点黏温斜率不同，现场遇到糊料发僵或渗透不良时，强烈建议切到「实测两点黏温标定」输入实测旋转黏度。",
      "间歇混捏锅千万不要靠超装料提高产量：装料填充度超过 0.76 后 Σ 桨搅拌死区急剧扩大，白点缺陷率和孔隙渗透不均率会成倍上升。",
    ],
  },
  {
    id: "kb-06",
    code: "06",
    category: "process",
    title: "06 真空/常压振动成型动力学与鞍形体密模型",
    module: "vibro_forming_model/",
    jumpMode: "single",
    jumpTab: "stage05_07",
    jumpSection: "sec-stage06",
    tags: ["抽真空开关", "11节点鞍形体密", "绝热回弹层裂", "Bingham液化", "炭碗剪切"],
    summary:
      "模拟预抽真空（或常压两段压实）下糊料在高频振动台与重锤静压协同作用下的 Bingham 剪切液化过程，构建沿阳极高度 11 节点的“两头密中间疏”鞍形体积密度剖面，显式计算截留气体绝热压缩回弹层裂应力比与炭碗孔壁剪切微裂纹。",
    upstream: "Stage 04/05 的糊料入模温 T_forming_inlet、屈服应力、糊料黏度、自由润滑沥青、残余水分及 40 级密实极限",
    downstream: "向 Stage 07/08 输出平均干基 GABD、11 节点垂直密度剖面（底/鞍谷/顶）、生块气孔率、层裂应力比 λ_lam、炭碗裂纹、冒油指数与脱模塌块量",
    equations: [
      {
        name: "Bingham 剪切液化与 11 节点垂向传递衰减",
        nature: "动力学与本构",
        formula:
          "a_peak_g = (2π·f_vib)² · A_eff / g · k_spring\n" +
          "动态应力波从底部台面向上传、重锤惯性从顶面向下传，在高度 z/H ≈ 0.55–0.70 处形成阻尼叠加最小“鞍谷”ρ_saddle_min",
        note: "激振力不足或糊温过低（τ_yield 过高）会导致中部液化不充分，出现明显的“两头密、中间疏”软芯。",
      },
      {
        name: "达西脱气与截留气体绝热压缩回弹层裂判据",
        nature: "动力学与本构",
        formula:
          "PV_trapped = P_cavity·(r_pinch·V_void) + PV_excess·(1 - exp(-Λ_darcy))\n" +
          "σ_rebound = 0.56·max(0, P_pocket - P_atm) + 11.0·(100·dV_skel / V_comp)\n" +
          "I_lamination = max(σ_rebound / σ_coh)",
        note: "无抽真空或重锤过早压死表层排气通道（C_seal 下降），内部气泡在主振后绝热膨胀推开层理；I_lamination ≥ 1.0 发生水平层裂。",
      },
      {
        name: "模腔抽真空有效压力与双孔隙率守恒拆分",
        nature: "守恒定律",
        formula:
          "总孔隙率（真密度基准）: ε_total = 1 - (M_skel/ρ_true + V_pitch_tot) / V_green\n" +
          "颗粒间孔隙率（颗粒表观密度基准）: ε_inter = 1 - (V_env_tot + V_pitch_ext) / V_green",
        note: "同时输出总孔隙率与颗粒间孔隙率，二者之差即为焦粒内部闭孔及未渗入微孔体积分数。",
      },
    ],
    parameters: [
      { field: "vibro_op.vacuum_enabled", name: "模腔抽真空开关", unit: "bool", range: "True / False", effect: "关闭抽真空或未做分段预振排气时，P_pocket 飙升并触发层裂" },
      { field: "vibro_op.target_vacuum_abs_kPa / vacuum_seal_leak_fraction", name: "真空绝压与密封漏风率", unit: "kPa / frac", range: "8–30 kPa / 0–0.6", effect: "影响脱气负压差与蒸汽闪蒸辅助脱水" },
      { field: "vibro_op.f_vib_Hz / amplitude_nominal_mm", name: "激振频率与公称振幅", unit: "Hz / mm", range: "20–55 Hz / 0.5–3.5 mm", effect: "决定峰值加速度 g 值、糊料液化深度与鞍谷体密" },
      { field: "vibro_op.P_hammer_static_kPa / t_main_vib_s", name: "重锤静压与主振时间", unit: "kPa / s", range: "20–120 kPa / 20–90 s", effect: "过长过压将挤出自由沥青造成振动冒油与粘模" },
    ],
    outputs: [
      { name: "green_bulk_density_avg_g_cm3", unit: "g/cm³", threshold: "≥ 1.59 (优选 ≥ 1.60)", meaning: "生坯干态出模平均体密；直接锁定 Stage 07 预冷实测 GABD" },
      { name: "density_saddle_min_g_cm3", unit: "g/cm³", threshold: "梯度 ≤ 0.025", meaning: "11 节点垂直剖面最低密度，反映中部振实死区" },
      { name: "lamination_stress_ratio", unit: "-", threshold: "< 0.85 (红线 1.0)", meaning: "成型隐性/显性层裂核心判据" },
      { name: "pitch_bleeding_index / hot_demold_slump_mm", unit: "- / mm", threshold: "< 1.0 / < 3 mm", meaning: "冒油指数直接影响后续水冷时是否迅速结成表面釉皮" },
    ],
    pitfalls: [
      "常压振动成型并非一定层裂：只要做好“先低重锤压预振排气、再高静压主振”，配合适中糊料透气性，也能大幅压低层裂比；最怕常压下重锤直接压死表皮。",
    ],
  },
  {
    id: "kb-07",
    code: "07",
    category: "process",
    title: "07 生阳极水冷/空冷与库区余热自干模型",
    module: "green_cooling_model/",
    jumpMode: "single",
    jumpTab: "stage05_07",
    jumpSection: "sec-stage07",
    tags: ["体密不变性", "水冷吸渗", "表皮釉封", "余热自干", "空冷蠕变"],
    summary:
      "模拟生阳极脱模后的两条冷却路线：水槽浸泡水冷（急冷热冲击、毛细+冷缩负压抽吸进水、过沥青表面骤冷釉封、循环水 Na/Ca 盐沉积与库区余热第一定律封顶自干）vs. 空气冷却（强风冷却通道或堆场自然对流，慢速冷却导致的自重堆垛蠕变与 PAH 多环芳烃沥青烟排放）。",
    upstream: "Stage 06 生块干基实测 GABD、总气孔率、净干重、余量沥青、冒油指数、层裂/碗裂及出成型温",
    downstream: "向 Stage 08 输出严格守恒的 pre-cool GABD、入焙烧炉残余水分 moisture_into_baking、表面釉封指数 glaze_seal_index、盐分沉积 skin_salt_ppm 及急冷热冲击指数",
    equations: [
      {
        name: "核心工程物理不变量：GABD 测量工位切换与自动扣水",
        nature: "守恒定律",
        formula:
          "默认「入冷却前」: gabd_effective_dry ≡ Stage 06 干态出模体积密度\n" +
          "可选「冷却后测量」: gabd_dry_post_cool = gabd_wet_post_cool / (1 + w_moisture / 100)，自动扣除残余吸水量",
        note: "无论采用入水前热工位还是冷却后冷工位，进入焙烧质量守恒的生块体密均严格扣除吸水量，彻底杜绝吸水虚高体密。",
      },
      {
        name: "水冷负压抽吸与毛细阻力吸渗动力学",
        nature: "动力学与本构",
        formula:
          "ΔP_suction = P_atm·(1 - (T_bulk_exit+273)/(T_entry+273)) + 16·(w0/0.1) + ρgh\n" +
          "P_cap = clip(12.5 + 6.5·pitch_excess, 1.5, 24.0) [kPa]\n" +
          "S_fill = 0.88·(1 - exp(-0.018·max(0, ΔP_suction - P_cap)·√(t_imm/55)·...))",
        note: "欠沥青干糊料气孔大、疏水毛细压 P_cap 极低，进入水槽后冷缩负压像海绵一样剧烈吸水（可达 3–5%！）。",
      },
      {
        name: "过沥青表皮骤冷釉封 (Glaze Seal)",
        nature: "经验关联",
        formula:
          "f_conn = clip((0.24·exp(-0.45·max(bleed-0.75, 0))) / (0.24 + 0.76·exp(1.65·pitch_excess)), 0.025, 0.86)\n" +
          "glaze_seal_idx = clip(1 / max(4·f_conn, 0.15), 0.5, 6.5)",
        note: "过沥青块表面析出自由油膜，骤入冷水立即凝结为致密不透气釉皮——水进不去，但入焙烧炉 250–550°C 时内部焦油蒸汽也出不来，导致内压爆裂！",
      },
      {
        name: "第一定律焓值上限约束自干与玻璃化温度以下热应力",
        nature: "动力学与本构",
        formula:
          "仅当 T_surf < T_g (= SP_eff - 30°C) 时累积弹性热拉应力：\n" +
          "σ_quench = [C_geom / (1 - ν_g)] · E_g(T) · α_g(T) · (min(T_mean, T_g) - T_surf)\n" +
          "余热自干上限: w_evap ≤ 100 · (0.38 · c_p · max(0, T_bulk_exit - T_mob)) / 2.26e6",
        note: "T > T_g 时沥青粘弹松弛不计弹性热应力；T < T_g 时引入有限块体形状约束系数 C_geom 及随温度变化的 E_g(T)、α_g(T)、抗拉强度 σ_t(T)。",
      },
    ],
    parameters: [
      { field: "green_cooling.cooling_mode", name: "冷却方式切换", unit: "-", range: "water_immersion / air_cooling", effect: "水冷传热快抗蠕变但存在吸水/急冷/釉封险；空冷无水但散热慢、易蠕变且散发 PAH" },
      { field: "green_cooling.T_water_C / t_immersion_min", name: "冷却水温与浸水时间", unit: "°C / min", range: "5–60°C / 10–180 min", effect: "冬季冷水(<18°C)易触发急冷表皮龟裂；过长浸水耗尽余热自干潜能" },
      { field: "green_cooling.water_Na_Ca_hardness_ppm", name: "冷却水 Na+Ca 硬度", unit: "ppm", range: "0–1500", effect: "随吸水浓缩沉积于生块表皮，诱发焙烧表皮氧化掉渣" },
      { field: "green_cooling.t_storage_yard_h / RH_storage_pct / stack_layers", name: "库区自干时间、湿度与堆层", unit: "h / % / 层", range: "0–120 h / 5–100% / 1–5", effect: "高湿高堆垛大幅抑制水汽蒸发并放大空冷块底层蠕变塌陷" },
    ],
    outputs: [
      { name: "gabd_measured_pre_cool_g_cm3", unit: "g/cm³", threshold: "≥ 1.59", meaning: "入水前实测干基体密（严守物理不变量）" },
      { name: "raw_water_uptake_wt_pct → moisture_into_baking_wt_pct", unit: "%", threshold: "入炉 ≤ 0.5%", meaning: "水槽原生吸水量与经过库区自干后最终带入焙烧炉的残余水分" },
      { name: "surface_glaze_seal_index", unit: "-", threshold: "< 2.5", meaning: "表皮釉封指数，直接放大 Stage 08 焦油内压" },
      { name: "total_dimensional_slump_mm / pah_fume_emission_g_t", unit: "mm / g/t", threshold: "< 4 mm / < 45", meaning: "堆垛蠕变变形量与空冷 PAH 治理负荷" },
    ],
    pitfalls: [
      "欠沥青的生阳极千万不能长时间泡在深水槽里：表面看似只有 1% 裂纹，孔隙会吸入 3% 以上的水，进焙烧炉直接触发 PREHEAT_STEAM_EXPLOSION_SPALLING。",
    ],
  },
  {
    id: "kb-08",
    code: "08",
    category: "process",
    title: "08 敞开式环式焙烧炉多场耦合 PDE 模型",
    module: "anode_baking_model/",
    jumpMode: "single",
    jumpTab: "stage08",
    jumpSection: "sec-stage08",
    tags: ["环式炉3P-3F-4C", "15节点导热PDE", "蒸汽/焦油内压", "EBT", "四分量裂纹", "吨铝净耗"],
    summary:
      "汇集 Stage 01–07 全部状态与缺陷种子，建立火道烟气 → 火道墙（含老龄弯曲）→ 填充料（含粉化衰减）→ 阳极半厚 15 节点隐式非稳态导热与热解反应耦合 PDE，覆盖顶/中/底层料箱空间分异、预热蒸汽剥落、排挥发分焦油内压鼓包、挥发分自燃天然气热平衡以及 YS/T 285 全套成品预测。",
    upstream: "Stage 01–07 的干基 GABD、入炉水分、釉封指数、表面盐分、碳键锚定度、白点、欠烧比例、收缩冲突、层裂比、混合杂质与火道曲线参数",
    downstream: "输出成品 EBT、BABD、真密度、气孔率、透气度、比电阻、抗压/抗折、CO₂/空气残余率及掉渣率、四分量裂纹指数、天然气单耗、焦油逃逸、填充料烧损与吨铝净炭耗",
    equations: [
      {
        name: "复合多层非稳态传热与料箱空间分层",
        nature: "守恒定律",
        formula:
          "R_ext_tot = R_flue + (δ_wall / k_wall) + ((δ_pack + 0.5·bowing) / k_pack(fines)) [m²·K/W]\n" +
          "15 节点半厚隐式追赶法 TDMA 求解 ∂(ρ·c_p·T)/∂t = ∂/∂x(k_anode·∂T/∂x) + q_pyrolysis",
        note: "顶层在覆盖料薄 (<180mm) 与高负压漏风下出现顶部冷吹效应（实际 EBT 骤降 60–100°C 且填充料剧烈氧化）。",
      },
      {
        name: "预热蒸汽内压与排挥发分焦油内压鼓包",
        nature: "动力学与本构",
        formula:
          "P_steam ~ f(moisture_into_baking, ramp_preheat, glaze_seal_idx, perm)\n" +
          "P_tar ~ f(d_pitch_vol/dt, ramp_250_550, glaze_seal_idx, pitch_excess)",
        note: "250–550°C 升温过快遇上水冷釉封表皮，内部焦油蒸汽憋爆引起宏观鼓包膨胀 (vol_shrinkage < 0) 和 BABD 暴跌。",
      },
      {
        name: "原位结焦修正、四分项失重守恒与两相 Bruggeman 电阻率",
        nature: "动力学与本构",
        formula:
          "CV_eff = clip(CV_lab × k_in_situ + ΔCV_ramp,P, 0.45, 0.78)  (默认 k_in_situ = 1.07，可调)\n" +
          "失重四分项: Δm_total = Δm_沥青热解 + Δm_残余挥发分 + Δm_氧化烧损 + Δm_水分蒸发\n" +
          "两相 Bruggeman 比电阻: ρ_s = [(1 - φ_b)·ρ_s,agg + φ_b·ρ_s,bind(Lc_bind)]·f_bond,  ρ_el = [ρ_s / (1 - ε)^(3/2)] · (1 + 0.22·D_crack)",
        note: "以骨料焦与粘结焦固相体积混合电阻率叠加 Bruggeman 孔隙因子 (1-ε)^(-3/2) 替代经验幂律，并在刚性炭化冷却及出炉阶段采用随温度变化的 E(T)、α(T)、σ_t(T) 与形状约束系数核算热应力。",
      },
      {
        name: "成品热膨胀系数 CTE、热导率 k、弹性模量 E 与 Hasselman 抗热震因子 R",
        nature: "经验关联",
        formula:
          "CTE = [(1 - φ_b)·α_agg(弹丸焦修正) + φ_b·α_bind(EBT)] · [1 - 0.14·(ε - 0.245)]  [10⁻⁶/K]\n" +
          "k_th = 215 / ρ_el + 0.35 [W/(m·K)],   E = E_0 · (1 - ε)^2.15 · f_bond · f_crack [GPa]\n" +
          "R = 1000 · σ_t · (1 - ν) · k_th / (E · CTE)  [W/m]  (σ_t ≈ 0.58 · σ_flex)",
        note: "弹丸焦比例偏高会推高 CTE 并削弱界面机械咬合，使抗热震参数 R 跌破 330 W/m，导致冷阳极下电解槽时发生热震掉角或纵裂。",
      },
      {
        name: "挥发分自燃天然气热平衡与吨铝净炭耗",
        nature: "守恒定律",
        formula:
          "Q_net = max(1100, Q_solids + Q_surf + Q_leak + Q_moist - η_burn·m_vol·35.8·0.64)\n" +
          "net_carbon_kg_t_Al = 334 + 42 + 1.50·co2_dust + 0.65·(100 - co2_res) + 0.50·(100 - air_res) + 8·min(D_crack, 2)",
        note: "火道负压不足 (<60 Pa) 导致挥发分无法吸入火道燃烧而大量逃逸 (unburned_tar_slip)，反向推高天然气单耗。",
      },
    ],
    parameters: [
      { field: "baking_op.T_flue_target_C / soaking_flue_h", name: "火道目标温度与高温保温", unit: "°C / h", range: "1100–1260 / 12–60", effect: "决定有效等温焙烧温度 EBT、粘结相微晶 Lc 及电导率/空气反应性" },
      { field: "baking_op.ramp_250_550_C_h", name: "250–550°C 关键排挥发升温速率", unit: "°C/h", range: "4–18", effect: "排挥发分关键区间；过快直接放大表面-芯部温差 ΔT 与焦油内压涨裂" },
      { field: "baking_op.flue_draft_Pa / air_leakage_pct", name: "火道排烟负压与漏风率", unit: "Pa / %", range: "20–240 Pa / 5–40%", effect: "负压过低引起焦油逃逸浪费；漏风过多增加冷风吸热与填充料烧损" },
      { field: "baking_op.pit_layer_position / top_cover_thickness_mm", name: "料箱层位与顶部覆盖料厚", unit: "- / mm", range: "top/middle/bottom · 80–350", effect: "揭示顶层薄覆盖下的欠焙烧与高空气烧损差异" },
    ],
    outputs: [
      { name: "EBT_C / T_core_peak_C / T_unload_core_C", unit: "°C", threshold: "EBT 1130–1175°C · 卸炉 < 210°C", meaning: "有效等温焙烧温度与卸炉芯温（防高温出炉热震）" },
      { name: "babd_g_cm3 / electrical_resistivity_uOhm_m / compressive_strength_MPa", unit: "g/cm³ / μΩ·m / MPa", threshold: "≥1.53 / ≤60 / ≥35", meaning: "核心体积物理指标，受裂纹与热解胀缩强烈调制" },
      { name: "co2_reactivity_residue_pct (co2_dusting) / air_reactivity_residue_pct", unit: "%", threshold: "CO₂ ≥83% (掉渣<3%) · Air ≥75%", meaning: "微晶失配 ΔLc + 基质 Na 决定选择性掉渣，V/Ni/Fe + 欠焙决定空气氧化" },
      { name: "natural_gas_Nm3_per_t / net_carbon_kg_t_Al", unit: "Nm³/t / kg/t-Al", threshold: "~50–65 / ≤ 410", meaning: "燃气能源单耗与最终电解槽净碳消耗" },
    ],
    pitfalls: [
      "中层块完美合格并不代表整炉合格：老炉高漏风+薄覆盖料时，顶层块 EBT 可能跌至 1065°C，仅靠少数钻芯样极易发生漏判。",
    ],
  },
  {
    id: "kb-09",
    code: "09",
    category: "stats_econ",
    title: "09 批次来料波动与 YS/T 285 虚拟钻芯抽检统计",
    module: "batch_statistics/distributions.py & stats_engine.py",
    jumpMode: "batch",
    jumpTab: null,
    jumpSection: null,
    tags: ["LHS蒙特卡洛", "Cholesky Copula", "Jensen漂移", "Sigma-Point方差归因", "钻芯漏判风险"],
    summary:
      "针对实际生产中“来料不断波动、成品呈批分布、质检按批抽样钻芯”的工业特点，构建外层概率统计引擎：通过 Cholesky 高斯 Copula 相关拉丁超立方抽样 (LHS) 生成整批 30–400 块阳极真实分布，量化非线性 Jensen 均值偏移与 Cpk，用 Sigma-Point 拆解十大波动源方差贡献率，并模拟实验室随机钻芯抽检的整批放行概率与漏判风险 (False-Pass Risk)。",
    upstream: "任意单工况 FullChainConfig 作为标称工作点，10 项来料与工艺波动源标准差、生焦 S-V 相关系数 ρ、批块数 N 与抽检样本量 n / 允收数 c",
    downstream: "输出整批真实 8 项全达标率、16-Bin 分布直方图、P05–P95/Cpk、Jensen 漂移量、Top 方差来源帕累托图、95% 抽样置信区间与漏判放行风险 %",
    equations: [
      {
        name: "高斯 Copula 相关 LHS 抽样与十大工业波动源",
        nature: "动力学与本构",
        formula:
          "u_indep (分层拉丁超立方) → z = Φ⁻¹(u) → z_corr = L·z (L·Lᵀ = R_corr) → 逆CDF映射\n" +
          "支持 Normal / Lognormal (残极 Na 长尾) / Uniform / Triangular (收尘冲仓三态包络) & 料箱上下层分层",
        note: "生焦硫分与钒含量默认保持正相关 ρ=0.72，真实还原原料煤焦油/石油焦伴生特征。",
      },
      {
        name: "非线性 Jensen 均值漂移",
        nature: "经验关联",
        formula:
          "Jensen_shift = E[f(X)] - f(E[X])",
        note: "由于裂纹、胀裂、层裂和蒸汽压呈强烈非线性单边阈值效应，整批平均质量 E[f(X)] 往往系统性劣于额定参数点 f(E[X])。",
      },
      {
        name: "Sigma-Point 确定性方差贡献归因 (< 0.5 s)",
        nature: "动力学与本构",
        formula:
          "在 ±h·σ_i 对称 2K+1 个 Sigma 点复用上游 stage_cache 求解，按净耗与电阻综合方差占比排序",
        note: "比全量蒙特卡洛快 10 倍以上，快速定位是“收尘冲仓”“残极钠波动”还是“生焦水分”主导了成品波动。",
      },
      {
        name: "YS/T 285 虚拟钻芯抽检与漏判风险 (False-Pass Risk)",
        nature: "经验关联",
        formula:
          "叠加化验室测量误差 N(0, σ_lab²)，执行 500 轮随机抽取 n 块判 c 允收试验：\n" +
          "False-Pass Risk = P(抽检判合格 | 整批真实不合格率 > 5%)",
        note: "直观展示当批合格率已跌破 90% 时，若只抽 n=5 块极易发生高概率误放行，而提高到 n=25 可显著增强判别力。",
      },
    ],
    parameters: [
      { field: "batch_n_blocks", name: "模拟整批阳极块数 N", unit: "块", range: "30–400", effect: "越大分布统计越平滑；160 块端到端约 2–4 s" },
      { field: "qc_sample_n / qc_max_defects", name: "抽检钻芯数 n / 允收数 c", unit: "块", range: "2–60 / 0–10", effect: "控制抽检判定严格度与漏判风险" },
      { field: "batch_sv_rho", name: "生焦 S–V 相关性系数 ρ", unit: "-", range: "-0.95–0.95", effect: "高相关会放大高硫与高钒同时出现引发的空气反应性尾部超标" },
    ],
    outputs: [
      { name: "batch_qualified_yield_pct", unit: "%", threshold: "≥ 95%", meaning: "整批阳极同时满足 8 项 YS/T 285/裂纹底线的真实合格率" },
      { name: "cpk", unit: "-", threshold: "≥ 1.33 (底线 1.0)", meaning: "过程能力指数，同时反映均值裕度与波动方差" },
      { name: "false_pass_risk_pct", unit: "%", threshold: "< 5%", meaning: "在隐藏次品率 >5% 的批中错误放行出厂的概率" },
    ],
    pitfalls: [
      "传统单点确定性模型在阈值边界附近非常具有欺骗性：当配方刚踩在及格线上时，单点看似“全绿合格”，一旦放入 ±10% 来料波动，整批真实次品率可能已高达 25%。",
    ],
  },
  {
    id: "kb-10",
    code: "10",
    category: "stats_econ",
    title: "10 全厂物能闭合、成本核算与铝电解综合经济",
    module: "batch_statistics/web_bridge.py",
    jumpMode: "single",
    jumpTab: "economics",
    jumpSection: null,
    tags: ["吨阳极成本", "余热蒸汽抵扣", "动态脱硫", "电解槽压降", "全链路沥青寻优"],
    summary:
      "以 1.000 t 合格熟阳极出厂为会计核算基准，逐级倒推生焦/外购焦、残极、新沥青（含生碎内循环闭合）、填充料与分工段电/气/水风消耗，扣减罐式炉余热蒸汽与废阳极残值，按硫分与逃逸负荷计提动态环保脱硫费，并最终折算成下游铝电解车间的吨铝综合阳极成本 (元/t-Al)。",
    upstream: "Stage 01–08 机理单耗/废品率/实收率/环保排污输出，EconomicConfig 市场单价与电解槽基准参数",
    downstream: "吨阳极完全成本与现金成本、年化总成本、成本瀑布结构、What-if 对比表、全链路最佳沥青寻优结果",
    equations: [
      {
        name: "含生碎内循环的稳态质量流倒推",
        nature: "守恒定律",
        formula:
          "m_baked_gross = 1 / (1 - r_baked_rej),  m_green_dry = m_baked_gross / (1 - dry_mass_loss)\n" +
          "m_paste_gross = m_green_dry / [1 - (1 - w_p_new)·f_gs]\n" +
          "m_ext_cpc + m_ext_butts + m_ext_pitch ≡ m_green_dry",
        note: "由焙烧裂纹与密度超标驱动机理废品率；确保生碎内部返料只计混捏电耗与蒸汽功耗，不重复购买外部焦炭。",
      },
      {
        name: "动态环保与罐式炉余热蒸汽抵扣",
        nature: "经验关联",
        formula:
          "eff_S_load = S_blend + (0.45·S_green·desulf_pct if self_calcine else 0)\n" +
          "steam_credit = m_ext_cpc · clip(0.65 + 0.03·(VM - 8) + 0.002·max(Q_cw - 30, 0), 0.35, 1.35) · P_steam",
        note: "买低价高硫生焦虽拉低原料费，但必须同时承担更高的硫脱除成本、爆米花高沥青单耗与更差的产品质量。",
      },
      {
        name: "铝电解车间吨铝综合价值折算",
        nature: "动力学与本构",
        formula:
          "anode_cost_t_Al = (net_carbon_kg_t_Al / 1000) · total_cost_rmb_t\n" +
          "ΔV_mV = (ρ_el - 54) × 1e-6 × J[A/m²] × L_eff[m] × 1000,  ΔE_kWh_t_Al = 3.17 · ΔV_mV\n" +
          "comprehensive_cost_t_Al = anode_cost_t_Al + ΔE_kWh_t_Al · P_elec_smelter",
        note: "把阳极自身“廉价但高耗/高阻”的内部代价显性化为电解槽电费溢价，防止片面压低阳极售价却推高电解总成本。",
      },
      {
        name: "40 级 CPM + 全链路最佳沥青寻优",
        nature: "经验关联",
        formula:
          "min_{w_pitch ∈ [opt-0.8, opt+0.8]} [ comprehensive_cost_t_Al + 2500 · ∑ YS/T_285_violations ]",
        note: "复用 Stage 01–03 缓存，17 步遍历 Stage 04–08（耗时 < 200 ms），寻找兼顾质量全达标与吨铝成本最低的最优沥青配比。",
      },
    ],
    parameters: [
      { field: "green_coke_price_rmb_t / purchased_cpc_price_rmb_t", name: "生焦 / 外购煅后焦单价", unit: "元/t", range: "市场价", effect: "最大宗成本项，直接决定自煅烧 vs. 外购煅后焦盈亏平衡点" },
      { field: "desulfurization_rmb_per_pct_s_t", name: "动态脱硫边际成本系数", unit: "元/(%S·t)", range: "20–80", effect: "量化高硫焦造成的碱法/石灰石-石膏湿法脱硫运行代价" },
      { field: "smelter_current_density_A_cm2 / anode_effective_conduction_length_m", name: "阳极电流密度与等效导电长度", unit: "A/cm² / m", range: "0.7–0.9 / 0.3–0.5", effect: "由几何计算炭块欧姆压降：默认每升高 1 μΩ·m 约 +3.2 mV" },
      { field: "smelter_butt_ratio_pct", name: "电解残极率", unit: "%", range: "15–25", effect: "吨铝毛耗 = 净耗 / (1 - 残极率)" },
      { field: "smelter_electricity_rmb_kwh", name: "电解网电价", unit: "元/kWh", range: "0.35–0.65", effect: "决定电阻率导致的吨铝电费差异" },
    ],
    outputs: [
      { name: "total_cost_rmb_t / cash_variable_cost_rmb_t", unit: "元/t", threshold: "-", meaning: "每吨合格熟阳极的完全制造成本与不含折旧现金成本" },
      { name: "comprehensive_cost_rmb_t_Al", unit: "元/t-Al", threshold: "越低越好", meaning: "电解铝厂真实感受到的“买炭+供电”吨铝综合成本" },
      { name: "batch_effective_anode_cost_rmb_t (批次模式)", unit: "元/t", threshold: "-", meaning: "计入整批超标降级惩罚与均值漂移后的真实经济成本" },
    ],
    pitfalls: [
      "评估采购方案（如混用低价高硫焦或外购煅后焦）时，务必先点击「设为基线 (What-if)」再对比 **吨铝综合成本** 而非单看阳极吨售价。",
    ],
  },
  {
    id: "kb-11",
    code: "11",
    category: "overview",
    title: "11 全平台参数与关联式溯源台账 (性质 · 来源 · 置信等级)",
    module: "batch_statistics/provenance.py",
    jumpMode: "single",
    jumpTab: "stage01",
    jumpSection: "sec-stage01",
    tags: ["参数台账", "守恒/机理/经验", "来源溯源", "置信区间", "厂内标定"],
    summary:
      "汇总全平台 8 大工序与经济模块的核心参数及关联式台账，明确标注每一项的单位、典型范围、默认值、来源（标准 / 文献 / 厂内数据 / 估算）、物理性质（守恒 / 机理 / 经验）与置信等级（高 / 中 / 低）。对于经验关联输出，前端判定表与热力性能面板同步给出 90% 模型置信区间而非单一确定点值。",
    upstream: "各工序输入参数、化验室实测标定点（如三点沥青黏度、实测 Bond 功指数 Wi、外购焦 VBD/CTE）",
    downstream: "单工况判定表中的 90% 置信区间 [CI_low, CI_high] 及性质/置信等级标签",
    provenanceRows: [
      { stage: "01 煅烧", name: "五组分挥发分/固定硫碳骨架拆分", unit: "wt%", typical_range: "VM 8–14%, S 0.8–5.0%", default_val: "VM=10.5%, S=2.2%", source: "文献", nature: "守恒定律", confidence: "高", notes: "碳骨架质量流沿炉高严格守恒" },
      { stage: "01 煅烧", name: "Fischbach HTT 主控微晶 Lc 与真密度", unit: "nm / g·cm⁻³", typical_range: "Lc 2.2–3.1, RD 2.02–2.09", default_val: "T_mid=1169°C, ΔT_τ=15K", source: "文献", nature: "经验关联", confidence: "中", notes: "最高温度主控，停留时间仅对数级次要修正" },
      { stage: "01/外购", name: "煅后焦振实密度 VBD 与弹丸焦含量", unit: "g·cm⁻³ / %", typical_range: "VBD 0.82–0.92, 弹丸焦 0–35%", default_val: "VBD=0.881, 弹丸焦=0%", source: "标准", nature: "经验关联", confidence: "中", notes: "VBD 影响堆积球形度；弹丸焦推高 CTE 并削弱抗热震 R" },
      { stage: "01b 筛分", name: "闭路中碎筛分与 3×3 仓内混料矩阵 P_kj", unit: "t / mm / %", typical_range: "8/5/2 或 10/6/2 mm", default_val: "8/5/2, 粗88/9/3, 中0/88/12", source: "厂内数据", nature: "守恒定律", confidence: "高", notes: "纯质量守恒 a+b+c = m(1-损失率)，无经验常数" },
      { stage: "02 制粉", name: "立磨多循环料床剪切 PBM 与动态笼式分级", unit: "% / μm", typical_range: "-75μm 58–72%, ψ 0.74–0.79", default_val: "立磨 VRM, -75μm=65%", source: "厂内数据", nature: "动力学与本构", confidence: "中", notes: "与球磨体密持平，D90 切割更陡且批次更均匀" },
      { stage: "02 制粉", name: "Bond 功指数粉碎能耗定律", unit: "kWh/t", typical_range: "Wi 16–26, 电耗 24–48", default_val: "Wi=20.8 (HGI换算)", source: "文献", nature: "经验关联", confidence: "中", notes: "输入实测 Wi 时置信等级自动升为高、置信区间收窄" },
      { stage: "02/04 比表", name: "几何外比表 vs. Blaine 透气比表分离", unit: "cm²/g", typical_range: "Blaine 3300–4500", default_val: "k_rough=1.28", source: "标准", nature: "动力学与本构", confidence: "高", notes: "沥青液膜需求严格只与 Blaine 比表关联" },
      { stage: "04 配料", name: "40 级 De Larrard CPM 堆积与三维沥青闭合", unit: "- / wt%", typical_range: "Φ 0.77–0.83, 沥青 13.8–15.8%", default_val: "K_cpm=9.0, β=0", source: "文献", nature: "动力学与本构", confidence: "中", notes: "松动/边壁效应 + 孔渗/空隙/液膜三维体积闭合" },
      { stage: "04/08 化学", name: "九项元素质量平衡 (Ash,S,V,Ni,Fe,Na,Ca,Si,F)", unit: "% / ppm", typical_range: "Ash 0.3–0.8%, Na 100–500", default_val: "F 保留率=1.0", source: "标准", nature: "守恒定律", confidence: "高", notes: "各入料按质量加权并扣除焙烧失重浓缩" },
      { stage: "05 混捏", name: "煤沥青三点闭式 VFT 黏温方程", unit: "mPa·s / °C", typical_range: "SP 105–115°C, β树脂 18–25%", default_val: "η_SP=1000 Pa·s + 双温实测", source: "标准", nature: "动力学与本构", confidence: "高", notes: "仅输入软化点时自动标注“估算”并放宽下游体密置信带" },
      { stage: "06/07 生块", name: "生块总孔/粒间孔拆分与 GABD 测量点切换", unit: "% / g·cm⁻³", typical_range: "总孔 13–18%, 粒间孔 5–9%", default_val: "入冷却前干态实测", source: "厂内数据", nature: "守恒定律", confidence: "高", notes: "切换至冷却后测量时自动扣除残余吸水量" },
      { stage: "07/08 热应力", name: "Tg 以下及刚性炭化冷却热弹性拉应力", unit: "MPa", typical_range: "水冷拉应力 1.0–3.2 MPa", default_val: "Tg=SP-30°C, C_geom=0.71", source: "文献", nature: "动力学与本构", confidence: "中", notes: "引入三维形状约束系数及随温度变化的 E(T)、α(T)、σ_t(T)" },
      { stage: "08 焙烧", name: "原位结焦修正系数与四分项失重守恒", unit: "- / wt%", typical_range: "k_in_situ 1.03–1.12", default_val: "1.07 (康氏法)", source: "文献", nature: "守恒定律", confidence: "高", notes: "失重拆为沥青热解、残余挥发分、氧化烧损、水分蒸发" },
      { stage: "08 焙烧", name: "两相固相混合 + Bruggeman 比电阻", unit: "μΩ·m", typical_range: "48–65 μΩ·m", default_val: "ρ_s/(1-ε)^1.5·f_crack", source: "文献", nature: "动力学与本构", confidence: "中", notes: "固相基值建议用厂内钻芯电阻数据标定" },
      { stage: "08 成品热力", name: "CTE、热导率 k、弹性模量 E、抗热震参数 R", unit: "10⁻⁶/K · W/mK · GPa · W/m", typical_range: "CTE 3.6–4.4, R 380–620", default_val: "E0=20.5 GPa, n=2.15", source: "文献", nature: "经验关联", confidence: "中", notes: "经验式输出均显示 90% 置信区间" },
      { stage: "10 电解经济", name: "炭块欧姆压降 ΔV=Δρ·J·L_eff 与吨铝毛耗/净耗", unit: "mV / kg·t-Al⁻¹", typical_range: "J 0.72–0.90, 残极率 16–24%", default_val: "J=0.80, L=0.40m, 20%", source: "标准", nature: "守恒定律", confidence: "高", notes: "毛耗 = 净耗 / (1 - 残极率)" },
    ],
    equations: [
      {
        name: "三类模型分级与置信区间传播原则",
        nature: "守恒定律",
        formula:
          "1. 守恒定律（高置信度）：筛分质量平衡、四分项焙烧失重、九项化学元素平衡、吨铝毛耗/净耗换算\n" +
          "2. 机理/半经验本构（中高置信度）：三点 VFT、De Larrard CPM、两相 Bruggeman 比电阻、Tg 以下热弹性应力\n" +
          "3. 经验关联（中低置信度，需厂内标定）：抗压/抗折强度、透气度、CO₂/空气反应性、CTE/热导率/弹性模量",
        note: "当输入缺少实测标定（如沥青仅填软化点、未填实测 Bond Wi）时，系统自动标记“估算”并相应放宽下游输出置信区间。",
      },
    ],
    parameters: [
      { field: "baking_op.in_situ_coking_factor", name: "焙烧原位结焦修正系数", unit: "-", range: "0.95–1.25 (默认 1.07)", effect: "按厂内结焦值测定方法（康氏/Alcan/坩埚）标定焙烧干基失重" },
      { field: "grinding_bond_wi_kWh_t", name: "实测煅后焦 Bond 功指数 Wi", unit: "kWh/t", range: "8–42 (留空由HGI换算)", effect: "填入化验室实测 Wi 后，制粉能耗置信等级由“中”升为“高”" },
      { field: "pitch.viscosity_mode", name: "煤沥青黏温标定模式", unit: "-", range: "vft_from_sp / lab_two_point", effect: "切至三点标定后消除单点估算系统误差，收窄生块/熟块体密置信带" },
    ],
    outputs: [
      { name: "output_confidence[key]", unit: "[ci_low, ci_high]", threshold: "90% 模型置信区间", meaning: "前端判定表与热力性能卡片中实时展示的区间上下界及性质/置信度标签" },
    ],
    pitfalls: [
      "守恒项（如灰分、Na、S、筛分产量）只要入料化验准确就无需经验标定；而强度、比电阻基值、反应性与 CTE 等经验/半经验关联式，上线初期建议用厂内近 3 个月月度均值标定一次基值。",
    ],
  },
];
