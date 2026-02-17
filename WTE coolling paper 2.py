# Databricks notebook source
# DBTITLE 1,Figure 3/4
import matplotlib.pyplot as plt
import numpy as np

# ==========================================
# 1. INITIAL PARAMETERS (The Assumptions)
# ==========================================
# WtE Constants
LHV_WASTE = 8.5        # MJ/kg
WASTE_FLOW = 1000/24   # Mg/hr
ETA_GEN = 0.25         # Electrical efficiency
ETA_COMB = 0.90        # Combustion efficiency

# Cooling & Thermo Constants
COP_MECH = 3.5         # Traditional DC COP (Constant assumption leading to flat curve)
COP_ABS = 0.8          # Absorption Chiller COP
ETA_TRANS = 0.95       # Thermal transmission efficiency
T_AMB = 298            # 25°C
T_CHILLED = 280        # 7°C

# DC Constants
P_IT_MAX = 50.0        # Max IT Load (MW)
P_OVERHEAD = 0.05      # Fixed overhead (MW)

# ==========================================
# 2. THE PHYSICS ENGINE (The Model)
# ==========================================
it_loads_pct = np.linspace(20, 100, 5) # Load percentages
it_loads_mw = it_loads_pct / 100 * P_IT_MAX

def calculate_pue_rigorous(it_mw, mode='standalone'):
    if mode == 'standalone':
        # Cooling power = IT_load / COP_mechanical
        cooling_power = it_mw / COP_MECH
        # PUE = (IT + Cooling + Overhead) / IT
        return (it_mw + cooling_power + P_OVERHEAD) / it_mw
    else:
        # Coupled mode: cooling is thermal. Only minor pump power needed.
        pump_power = it_mw * 0.03 
        # PUE = (IT + Pumps + Overhead) / IT
        return (it_mw + pump_power + P_OVERHEAD) / it_mw

def calculate_exergy_rigorous():
    # Input Exergy Flow (MW)
    ex_in = WASTE_FLOW * LHV_WASTE * (1000/3.6)
    
    # 1. Standalone WtE Efficiency
    p_gen = ex_in * ETA_GEN
    eff_wte = (p_gen / ex_in) * 100
    
    # 2. Standalone DC Efficiency (Approximate low value)
    eff_dc = 12.0
    
    # 3. Integrated System Efficiency
    # Available waste heat (after combustion and generation losses)
    q_waste_available = ex_in * (ETA_COMB - ETA_GEN) 
    # Useful cold produced
    q_cold = q_waste_available * COP_ABS * ETA_TRANS
    # Carnot Exergy Factor for Cold
    carnot_factor = abs(1 - T_AMB/T_CHILLED)
    # Total useful exergy output (Electricity + Cold Exergy)
    ex_out_total = p_gen + (q_cold * carnot_factor)
    eff_integrated = (ex_out_total / ex_in) * 100
    
    return [eff_wte, eff_dc, eff_integrated]

# Generate Data based on Physics Model
pue_std_calc = [calculate_pue_rigorous(l, 'standalone') for l in it_loads_mw]
pue_coup_calc = [calculate_pue_rigorous(l, 'coupled') for l in it_loads_mw]
exergy_vals_calc = calculate_exergy_rigorous()

# ==========================================
# 3. VISUALIZATION
# ==========================================
plt.style.use('ggplot')
# Use a clean, academic font scheme
plt.rcParams['font.family'] = 'serif'
plt.rcParams['font.serif'] = ['Times New Roman'] + plt.rcParams['font.serif']
plt.rcParams['font.size'] = 11

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))

# --- Fig 1: Derived PUE ---
ax1.plot(it_loads_pct, pue_std_calc, 'o--', color='#7f8c8d', label='Standalone (Grid-Powered)', linewidth=1.5, markersize=6)
ax1.plot(it_loads_pct, pue_coup_calc, 's-', color='#2980b9', label='Coupled (WtE-Thermal Cooling)', linewidth=1.5, markersize=6)
ax1.set_title('Fig 1: Derived PUE vs. System Load', fontweight='bold')
ax1.set_xlabel('IT Load Utilization (%)')
ax1.set_ylabel('PUE')
ax1.legend()
# Set reasonable y-limits to show the gap clearly
ax1.set_ylim(1.0, 1.5) 
ax1.grid(True, linestyle='--', alpha=0.7)

# --- Fig 2: Calculated Exergy ---
labels = ['Standalone WtE', 'Standalone DC', 'Integrated System']
colors = ['#bdc3c7', '#bdc3c7', '#2980b9'] # Grey for baselines, Blue for outcome
bars = ax2.bar(labels, exergy_vals_calc, color=colors, width=0.5)
ax2.set_title('Fig 2: Calculated Systemic Exergy Efficiency', fontweight='bold')
ax2.set_ylabel('Thermodynamic Efficiency (%)')

# FIX: Increase Y-axis limit to accommodate labels
ax2.set_ylim(0, 35) 

# Add accurate labels on top
for bar in bars:
    yval = bar.get_height()
    # Add some padding (+1) for the text above the bar
    ax2.text(bar.get_x() + bar.get_width()/2, yval + 1.0, f'{yval:.1f}%', ha='center', va='bottom', fontweight='bold')
ax2.grid(axis='y', linestyle='--', alpha=0.7)

plt.tight_layout()
# Optional: save the figure in high res for publication
# plt.savefig('paper1_results_rigorous.png', dpi=300, bbox_inches='tight')
plt.show()

# COMMAND ----------

# DBTITLE 1,Figure 5/6
import numpy as np
import matplotlib.pyplot as plt

# =========================================================
# Shared baseline parameters (keep consistent with paper)
# =========================================================

# Waste-to-Energy (WtE)
ETA_C   = 0.90
ETA_E   = 0.25
ALPHA_H = 1.00

# Waste feedstock flow
WASTE_FLOW_MG_HR = 1000/24  # Mg/hr

# Cooling & DC
COP_ABS = 0.80
COP_M   = 3.50
GAMMA   = 1.00

# DC power scale + overheads
P_IT_MAX  = 50.0
AUX_FIXED = 0.05
AUX_FRAC  = 0.00

# Thermal delivery (distance decay)
BETA = 0.020  # 1/km

# Parasitic work model: W_par = k0 + k1*W_IT + k2*L
K0 = 0.20
K1 = 0.03
K2 = 0.000

# Exergy factor for cooling (Fig 4.5)
T0 = 298.0
Tc = 280.0
PHI_C = (T0 / Tc) - 1.0


# =========================
# Helper conversions/models
# =========================

def mg_hr_to_kg_s(mg_hr: float) -> float:
    return mg_hr * 1000.0 / 3600.0

def energy_in_mw(m_dot_kg_s: float, lhv_mj_kg: float) -> float:
    return m_dot_kg_s * lhv_mj_kg

def recoverable_heat_mw(E_in_mw: float) -> float:
    return ALPHA_H * ETA_C * (1.0 - ETA_E) * E_in_mw

def eta_tr(L_km: float, beta: float = BETA) -> float:
    return np.exp(-beta * L_km)

def w_parasitic(W_IT_mw: float, L_km: float) -> float:
    return K0 + K1 * W_IT_mw + K2 * L_km

def pue_standalone(W_IT_mw: float) -> float:
    Q_req = GAMMA * W_IT_mw
    W_cool_m = Q_req / COP_M
    W_aux = AUX_FIXED + AUX_FRAC * W_IT_mw
    return (W_IT_mw + W_aux + W_cool_m) / W_IT_mw

def pue_electric(W_IT_mw: float, L_km: float, lhv_mj_kg: float, beta: float = BETA) -> float:
    m_dot = mg_hr_to_kg_s(WASTE_FLOW_MG_HR)
    E_in = energy_in_mw(m_dot, lhv_mj_kg)
    Q_h = recoverable_heat_mw(E_in)
    Q_cool = COP_ABS * eta_tr(L_km, beta) * Q_h

    Q_req = GAMMA * W_IT_mw
    f = min(1.0, Q_cool / Q_req) if Q_req > 0 else 0.0

    W_cool_m = (1.0 - f) * Q_req / COP_M
    W_aux = AUX_FIXED + AUX_FRAC * W_IT_mw
    W_par = w_parasitic(W_IT_mw, L_km)

    return (W_IT_mw + W_aux + W_cool_m + W_par) / W_IT_mw

def delta_ex_net(L_km: float, W_IT_mw: float, lhv_mj_kg: float, beta: float = BETA) -> float:
    m_dot = mg_hr_to_kg_s(WASTE_FLOW_MG_HR)
    E_in = energy_in_mw(m_dot, lhv_mj_kg)
    Q_h = recoverable_heat_mw(E_in)
    Q_cool = COP_ABS * eta_tr(L_km, beta) * Q_h

    W_par = w_parasitic(W_IT_mw, L_km)
    return PHI_C * Q_cool - W_par

def find_crossing_x(x, y, target=0.0):
    y0 = y - target
    s = np.sign(y0)
    idx = np.where(s[:-1] * s[1:] < 0)[0]
    if len(idx) == 0:
        return None
    i = idx[0]
    x1, x2 = x[i], x[i+1]
    y1, y2 = y0[i], y0[i+1]
    return x1 + (0 - y1) * (x2 - x1) / (y2 - y1)


# =========================================================
# Fig 4.3: Feedstock sensitivity (LHV) — patch: cleaner annotation
# =========================================================

L_FIXED_KM = 25.0
lhv_grid = np.linspace(5.0, 14.0, 60)
utilizations = [0.30, 0.60, 0.90]

plt.figure(figsize=(9.0, 5.8))

curves = {}
for rho in utilizations:
    W_IT = rho * P_IT_MAX
    pue_s = pue_standalone(W_IT)
    pue_c = np.array([pue_electric(W_IT, L_FIXED_KM, lhv) for lhv in lhv_grid])
    curves[rho] = pue_s - pue_c
    plt.plot(
        lhv_grid, curves[rho],
        marker='o', markersize=3, linewidth=1.7,
        label=f'Utilization ρ={int(rho*100)}%'
    )

# Threshold for reference utilization (ρ=60%)
rho_ref = 0.60
W_IT_ref = rho_ref * P_IT_MAX
Q_req_ref = GAMMA * W_IT_ref
m_dot_ref = mg_hr_to_kg_s(WASTE_FLOW_MG_HR)

Q_cool_ref = []
for lhv in lhv_grid:
    E_in = energy_in_mw(m_dot_ref, lhv)
    Q_h = recoverable_heat_mw(E_in)
    Q_cool_ref.append(COP_ABS * eta_tr(L_FIXED_KM, BETA) * Q_h)
Q_cool_ref = np.array(Q_cool_ref)

lhv_star = find_crossing_x(lhv_grid, Q_cool_ref, target=Q_req_ref)

if lhv_star is not None:
    # Shade reference-case full coverage region
    plt.axvspan(lhv_star, lhv_grid.max(), alpha=0.08)
    # Neutral black threshold line
    plt.axvline(lhv_star, linestyle='--', linewidth=1.2, color='black')

    # Put annotation in whitespace (top-right), arrow points to threshold line
    y_top = min(0.30, max([curves[r].max() for r in utilizations]) - 0.145)
    plt.annotate(
        rf'Full-coverage for ρ=60% at L={L_FIXED_KM:.0f} km (baseline)' '\n'
        rf'$LHV^* \approx {lhv_star:.2f}$ MJ/kg',
        xy=(lhv_star, 0.132),
        xytext=(8, y_top),
        arrowprops=dict(arrowstyle='->', lw=1.0, color='black'),
        fontsize=9,
        color='black',
        ha='left'
    )

plt.axhline(0, linewidth=1.0)

# Tight y-limits for readability
ymin = min([curves[r].min() for r in utilizations]) - 0.01
ymax = max([curves[r].max() for r in utilizations]) + 0.01
plt.ylim(max(-0.02, ymin), min(0.30, ymax))

plt.xlabel('Waste LHV (MJ/kg)')
plt.ylabel('ΔPUE$_{elec}$ = PUE$_{standalone}$ − PUE$_{coupled}$')
plt.title('Fig 4.3: Feedstock Sensitivity—Electric PUE Gain vs Waste Heating Value')
plt.legend(loc='lower right')
plt.tight_layout()
plt.show()

# Suggested caption add-on (paste into manuscript):
# "Under baseline distance and flow assumptions, the ρ=30% case remains fully covered over the plotted LHV range,
# hence ΔPUE_elec is approximately flat."


# =========================================================
# Fig 4.5: Net benefit vs distance — patch: threshold lines in grey/black
# =========================================================

lhv_baseline = 8.5
rho_distance = 0.70
W_IT_dist = rho_distance * P_IT_MAX

L_grid = np.linspace(0, 200, 600)

plt.figure(figsize=(9.0, 5.8))

dEx = np.array([delta_ex_net(L, W_IT_dist, lhv_baseline, beta=BETA) for L in L_grid])
plt.plot(L_grid, dEx, linewidth=2.2, label=f'β={BETA:.3f} 1/km')

# Thresholds
Lmax_ex = find_crossing_x(L_grid, dEx, target=0.0)

m_dot = mg_hr_to_kg_s(WASTE_FLOW_MG_HR)
E_in = energy_in_mw(m_dot, lhv_baseline)
Q_h = recoverable_heat_mw(E_in)
Q_req = GAMMA * W_IT_dist
Q_cool_L = np.array([COP_ABS * eta_tr(L, BETA) * Q_h for L in L_grid])
Lmax_cov = find_crossing_x(L_grid, Q_cool_L, target=Q_req)

plt.axhline(0, linewidth=1.0)

# Shade viable region + move label slightly right
if Lmax_ex is not None:
    plt.axvspan(0, Lmax_ex, alpha=0.10)
    plt.text(8, 1.75, 'Economically viable\n(ΔEx$_{net}$ ≥ 0)', fontsize=9)

    # L^ex_max in black dashed
    plt.axvline(Lmax_ex, linestyle='--', linewidth=1.2, color='black')
    plt.text(Lmax_ex + 2.0, 0.75 * dEx.max(), rf'$L^{{ex}}_{{max}} \approx {Lmax_ex:.1f}\ \mathrm{{km}}$', fontsize=10)

# L^cov_max in dark grey dotted
if Lmax_cov is not None:
    plt.axvline(Lmax_cov, linestyle=':', linewidth=1.6, color='dimgray')
    plt.text(Lmax_cov + 2.0, 0.60 * dEx.max(), rf'$L^{{cov}}_{{max}} \approx {Lmax_cov:.1f}\ \mathrm{{km}}$', fontsize=10)

plt.xlabel('Distance L (km)')
plt.ylabel('ΔEx$_{net}$(L) = φ$_c$·Q$_{cool}$(L) − W$_{par}$(L)   (MW-eq)')
plt.title('Fig 4.5: Net Benefit vs Distance with Break-even Thresholds')
plt.legend()
plt.tight_layout()
plt.show()


# COMMAND ----------

# DBTITLE 1,Figure 7
import math
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# --- 1. 数据计算逻辑 ---
P_IT_NAMEPLATE_MW = 1000.0  
UTILIZATION_U = 0.70          
L_KM = 5.0                    
COP_M = 4.0
COOLING_SHARE_OF_SUPPORT = 0.86

SCENARIOS = {
    "Conservative": {"LHV_MJkg": 8.0, "throughput_tpd": 500.0, "export_frac": 0.30, "COP_abs": 0.65, "beta_per_km": 0.020, "pump_kWh_per_MWh_th": 10.0, "aux_frac": 0.06, "PUE": 1.50},
    "Baseline": {"LHV_MJkg": 10.0, "throughput_tpd": 1500.0, "export_frac": 0.45, "COP_abs": 0.75, "beta_per_km": 0.005, "pump_kWh_per_MWh_th": 6.0, "aux_frac": 0.04, "PUE": 1.35},
    "Aggressive": {"LHV_MJkg": 12.0, "throughput_tpd": 3000.0, "export_frac": 0.60, "COP_abs": 0.85, "beta_per_km": 0.001, "pump_kWh_per_MWh_th": 2.0, "aux_frac": 0.02, "PUE": 1.20},
}

def compute_breakdown(params: dict) -> dict:
    P_IT = P_IT_NAMEPLATE_MW * UTILIZATION_U
    support = (params["PUE"] - 1.0) * P_IT
    E_cool = COOLING_SHARE_OF_SUPPORT * support
    E_other = max(0.0, support - E_cool)
    standalone_total = P_IT + E_other + E_cool
    Q_req = E_cool * COP_M
    m_dot = params["throughput_tpd"] * 1000.0 / 86400.0
    E_MSW = m_dot * params["LHV_MJkg"]
    Q_th0 = params["export_frac"] * E_MSW
    Q_th_del = Q_th0 * math.exp(-params["beta_per_km"] * L_KM)
    Q_cool_del = params["COP_abs"] * Q_th_del
    N_cont = Q_req / Q_cool_del if Q_cool_del > 0 else float("inf")
    N_int = int(math.ceil(N_cont)) if math.isfinite(N_cont) else 0
    load_factor = (N_cont / N_int) if N_int > 0 else 0.0
    Q_th_used_perplant = load_factor * Q_th_del
    E_avoided_gross = (N_int * params["COP_abs"] * Q_th_used_perplant) / COP_M
    E_pump_total = N_int * (params["pump_kWh_per_MWh_th"] / 1000.0) * Q_th_used_perplant
    E_abs_aux_total = params["aux_frac"] * E_avoided_gross
    coupled_total = P_IT + E_other + E_pump_total + E_abs_aux_total
    return {
        "P_IT_MW": P_IT, "E_other_MW": E_other, "E_cool_standalone_MW": E_cool,
        "E_pump_MW": E_pump_total, "E_abs_aux_MW": E_abs_aux_total,
        "Standalone_total_MW": standalone_total, "Coupled_total_MW": coupled_total,
        "Net_grid_relief_MW": standalone_total - coupled_total,
        "Plants_required_int": N_int, "Plant_load_factor": load_factor
    }

rows = [dict(compute_breakdown(p), Scenario=sc) for sc, p in SCENARIOS.items()]
df = pd.DataFrame(rows).set_index("Scenario")

# --- 2. 最终色彩方案配置 ---
plt.rcParams['font.sans-serif'] = ['Arial']
plt.rcParams['hatch.linewidth'] = 0.6 

scenarios_order = ["Conservative", "Baseline", "Aggressive"]

# 更新后的指定色彩
colors = {
    "IT load": "#4682B4",                       # Steel Blue
    "Non-cooling support": "#FFC107",           # Amber/Gold
    "Mechanical cooling (electric)": "#3CB371", # Medium Sea Green
    "Network pumping": "#F44336",               # Bright Red
    "Absorption auxiliaries": "#7FFFD4"         # Aqua Marine
}

hatches = {
    "IT load": "", 
    "Non-cooling support": "//", 
    "Mechanical cooling (electric)": "\\\\", 
    "Network pumping": "XXX", 
    "Absorption auxiliaries": "..."
}

fig, axes = plt.subplots(1, 3, figsize=(13, 6.5), sharey=True)
plt.subplots_adjust(top=0.72, bottom=0.22, wspace=0.18)

for i, (ax, sc) in enumerate(zip(axes, scenarios_order)):
    r = df.loc[sc]
    x = [0, 1]
    
    # 子图索引标签 (a, b, c)
    ax.text(-0.12, 1.12, f"({chr(97+i)})", transform=ax.transAxes, fontsize=15, fontweight='bold')

    # Standalone Bar
    ax.bar(x[0], r["P_IT_MW"], 0.6, label="IT load", color=colors["IT load"], edgecolor='black', linewidth=0.8)
    ax.bar(x[0], r["E_other_MW"], 0.6, bottom=r["P_IT_MW"], label="Non-cooling support", color=colors["Non-cooling support"], hatch=hatches["Non-cooling support"], edgecolor='black', linewidth=0.8)
    ax.bar(x[0], r["E_cool_standalone_MW"], 0.6, bottom=r["P_IT_MW"]+r["E_other_MW"], label="Mechanical cooling (electric)", color=colors["Mechanical cooling (electric)"], hatch=hatches["Mechanical cooling (electric)"], edgecolor='black', linewidth=0.8)
    
    # Coupled Bar
    ax.bar(x[1], r["P_IT_MW"], 0.6, color=colors["IT load"], edgecolor='black', linewidth=0.8)
    ax.bar(x[1], r["E_other_MW"], 0.6, bottom=r["P_IT_MW"], color=colors["Non-cooling support"], hatch=hatches["Non-cooling support"], edgecolor='black', linewidth=0.8)
    ax.bar(x[1], r["E_pump_MW"], 0.6, bottom=r["P_IT_MW"]+r["E_other_MW"], label="Network pumping", color=colors["Network pumping"], hatch=hatches["Network pumping"], edgecolor='black', linewidth=0.8)
    ax.bar(x[1], r["E_abs_aux_MW"], 0.6, bottom=r["P_IT_MW"]+r["E_other_MW"]+r["E_pump_MW"], label="Absorption auxiliaries", color=colors["Absorption auxiliaries"], hatch=hatches["Absorption auxiliaries"], edgecolor='black', linewidth=0.8)

    # 样式精修
    ax.set_title(sc, fontsize=14, fontweight='bold', pad=65) 
    ax.set_ylim(0, 1400) 
    
    # 固定高度对齐标注文字
    delta_text = f"$\\Delta$Grid $\\approx$ {r['Net_grid_relief_MW']:.1f} MW\nN $\\approx$ {int(r['Plants_required_int'])} plants\n(load {r['Plant_load_factor']:.2f})"
    ax.text(0.5, 1220, delta_text, ha="center", va="center", fontsize=10, linespacing=1.5,
            bbox=dict(facecolor='white', alpha=0.7, edgecolor='none')) # 稍微增加背景不透明度以适配浅色系

    ax.set_xticks(x)
    ax.set_xticklabels(["Standalone", "Coupled"], fontsize=11)
    ax.tick_params(direction='out', length=6, width=0.8) 
    ax.grid(axis="y", linestyle=(0, (5, 10)), alpha=0.25, zorder=0) 
    
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

axes[0].set_ylabel("Grid electricity demand (MW)", fontsize=13, labelpad=12)

# 图例优化
handles, labels = axes[0].get_legend_handles_labels()
by_label = dict(zip(labels, handles))
fig.legend(by_label.values(), by_label.keys(), loc='lower center', 
           ncol=3, bbox_to_anchor=(0.5, 0.05), frameon=False, columnspacing=2.5, handletextpad=0.6)

# 总标题
fig.suptitle(f"Figure A. Per-GW AI campus electricity accounting ($u$={UTILIZATION_U}, $L$={L_KM:.1f} km, $COP_m$={COP_M:.1f})", 
             fontsize=15, y=0.97)

plt.show()

# COMMAND ----------

# DBTITLE 1,Figure 8
import math
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# -----------------------------
# Figure B (final). Plants required vs corridor distance (per-GW campus)
# Color + linestyle (screen-friendly + print-robust)
# -----------------------------

# ===== Per-GW campus assumptions (manual) =====
P_IT_NAMEPLATE_MW = 1000.0
UTILIZATION_U = 0.70
COP_M = 4.0
COOLING_SHARE_OF_SUPPORT = 0.86

# Distance range
L_MAX_PLOT = 30.0   # set to 80 or 100 if you want distance effects more visible
L_GRID = np.linspace(0, L_MAX_PLOT, int(L_MAX_PLOT*4)+1)  # 0.25 km step
L_REF = 5.0

# ===== Scenario packages (manual from Table 2/Table 3) =====
SCENARIOS = {
    "Conservative": {"LHV_MJkg": 8.0,  "throughput_tpd": 500.0,  "export_frac": 0.30, "COP_abs": 0.65, "beta_per_km": 0.020, "PUE": 1.50},
    "Baseline":     {"LHV_MJkg": 10.0, "throughput_tpd": 1500.0, "export_frac": 0.45, "COP_abs": 0.75, "beta_per_km": 0.005, "PUE": 1.35},
    "Aggressive":   {"LHV_MJkg": 12.0, "throughput_tpd": 3000.0, "export_frac": 0.60, "COP_abs": 0.85, "beta_per_km": 0.001, "PUE": 1.20},
}

# Coverage targets
COVERAGE_TARGETS = [0.10, 0.25, 0.50]

# Optional thresholds from Results (manually fill if available)
LMAX_COV = None   # e.g., {"Conservative": 7.5, "Baseline": 18.0, "Aggressive": 60.0}
LMAX_EX  = None   # e.g., {"Conservative": 6.0, "Baseline": 15.0, "Aggressive": 45.0}

# ----- Style: color + linestyle dual encoding -----
colors = {0.10: "#1f77b4", 0.25: "#ff7f0e", 0.50: "#2ca02c"}  # muted blue/orange/green
line_styles = {0.10: "-", 0.25: "--", 0.50: ":"}
line_widths = {0.10: 2.2, 0.25: 2.0, 0.50: 2.0}

# -----------------------------
# Core functions (3.6 logic)
# -----------------------------
def campus_it_load_MW() -> float:
    return P_IT_NAMEPLATE_MW * UTILIZATION_U

def campus_cooling_requirement_MWth(pue: float) -> float:
    """
    Q_req = E_cool * COP_m
    E_cool = COOLING_SHARE_OF_SUPPORT * ((PUE-1) * IT)
    """
    P_IT = campus_it_load_MW()
    support = (pue - 1.0) * P_IT
    E_cool = COOLING_SHARE_OF_SUPPORT * support
    return E_cool * COP_M

def per_plant_cooling_deliverable_MWth(params: dict, L_km: float) -> float:
    """
    One plant deliverable cooling:
      throughput -> m_dot
      E_MSW = m_dot * LHV
      Q_th0 = export_frac * E_MSW
      Q_th(L) = Q_th0 * exp(-beta L)
      Q_cool(L) = COP_abs * Q_th(L)
    """
    m_dot = params["throughput_tpd"] * 1000.0 / 86400.0
    E_MSW = m_dot * params["LHV_MJkg"]
    Q_th0 = params["export_frac"] * E_MSW
    Q_thL = Q_th0 * math.exp(-params["beta_per_km"] * L_km)
    return params["COP_abs"] * Q_thL

def plants_required_continuous(params: dict, L_km: float, f_target: float) -> float:
    Q_req = campus_cooling_requirement_MWth(params["PUE"])
    Q_cool_plant = per_plant_cooling_deliverable_MWth(params, L_km)
    return (f_target * Q_req) / Q_cool_plant if Q_cool_plant > 0 else np.nan

# -----------------------------
# Build dataframe
# -----------------------------
rows = []
for sc, p in SCENARIOS.items():
    for f in COVERAGE_TARGETS:
        for L in L_GRID:
            rows.append({
                "Scenario": sc,
                "Coverage": f,
                "L_km": float(L),
                "N_plants": plants_required_continuous(p, float(L), f),
            })
df = pd.DataFrame(rows)

# -----------------------------
# Plot
# -----------------------------
fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.1), sharey=True)

for ax, sc in zip(axes, ["Conservative", "Baseline", "Aggressive"]):
    sub = df[df["Scenario"] == sc]

    for f in COVERAGE_TARGETS:
        s2 = sub[sub["Coverage"] == f]
        ax.plot(
            s2["L_km"], s2["N_plants"],
            color=colors[f],
            linestyle=line_styles[f],
            linewidth=line_widths[f],
            label=f"{int(f*100)}% coverage",
        )

    # Reference distance line (lighter)
    ax.axvline(L_REF, color="0.4", linestyle="-", linewidth=0.9, alpha=0.22)

    # Optional thresholds (if provided)
    if isinstance(LMAX_COV, dict) and sc in LMAX_COV:
        ax.axvline(LMAX_COV[sc], color="0.2", linestyle="--", linewidth=1.0, alpha=0.45)
    if isinstance(LMAX_EX, dict) and sc in LMAX_EX:
        ax.axvline(LMAX_EX[sc], color="0.2", linestyle=":", linewidth=1.2, alpha=0.45)

    # Cosmetics
    ax.set_title(sc, fontsize=11)
    ax.set_xlabel("Coupling distance L (km)")
    ax.set_yscale("log")

    ax.grid(axis="y", which="major", linestyle=":", linewidth=0.8, alpha=0.55)
    ax.grid(axis="y", which="minor", linestyle=":", linewidth=0.4, alpha=0.18)

    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

axes[0].set_ylabel("Equivalent WtE plants (full-load)")

# Legend once
handles, labels = axes[0].get_legend_handles_labels()
fig.legend(handles, labels, ncol=3, loc="lower center", bbox_to_anchor=(0.5, -0.05), frameon=False)

# Title (keep short; details belong in caption)
fig.suptitle("Figure B. Required WtE plant count vs corridor distance for a 1-GW IT campus", fontsize=12, y=1.02)

# Small in-plot note (optional)
axes[1].text(
    0.02, 0.06,
    f"u={UTILIZATION_U:.2f}, COPₘ={COP_M:.1f}\nVertical line: L={L_REF:.0f} km",
    transform=axes[1].transAxes, fontsize=9
)

fig.tight_layout()

out_path = "FigureB_final_color_linestyle.png"
plt.savefig(out_path, dpi=300, bbox_inches="tight")
plt.show()
print("Saved:", out_path)
