import psycopg2
import json
import os
from datetime import datetime, date

# ── Config ─────────────────────────────────────────────────────────────────────
REDSHIFT_CONFIG = {
    "host": os.environ.get("REDSHIFT_HOST", "redshift-cluster-1.cagh582pjtts.ap-south-1.redshift.amazonaws.com"),
    "port": int(os.environ.get("REDSHIFT_PORT", 5439)),
    "database": os.environ.get("REDSHIFT_DATABASE", "dev"),
    "user": os.environ.get("REDSHIFT_USER", "product_analytics"),
    "password": os.environ.get("REDSHIFT_PASSWORD", ""),
    "connect_timeout": 30,
}
OUTPUT_PATH = os.environ.get("OUTPUT_PATH", "docs/index.html")

# ── Fetch data from Redshift ────────────────────────────────────────────────────
def fetch_data():
    conn = psycopg2.connect(**REDSHIFT_CONFIG)
    cur = conn.cursor()
    cur.execute("""
        SELECT
            TO_CHAR(reporting_month, 'YYYY-MM') AS month,
            elite_tier,
            previous_level,
            current_level,
            gp_count,
            ROUND(total_payout) AS total_payout
        FROM public.retention_dashboard_v3
        WHERE reporting_month >= DATEADD(month, -13, DATE_TRUNC('month', GETDATE()))
        ORDER BY reporting_month, elite_tier, previous_level, current_level;
    """)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    data = []
    for r in rows:
        data.append({
            "month": r[0], "tier": r[1], "prev": r[2], "curr": r[3],
            "gps": int(r[4]) if r[4] else 0,
            "payout": float(r[5]) if r[5] else 0,
        })
    return data


def build_html(data):
    updated = datetime.now().strftime("%d %b %Y, %I:%M %p")
    data_json = json.dumps(data)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>GroMo Retention Dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
:root{{
  --bg:#FAF8F5;--surface:rgba(255,255,255,0.72);--surface2:rgba(255,255,255,0.9);
  --border:rgba(209,195,179,0.5);--text:#2D2421;--text2:#7A6A5A;--text3:#B0A090;
  --amber:#CF6931;--amber-lt:#F5E6D6;--coral:#E8866A;--warm:#D4A76A;
  --teal:#4A9B8E;--purple:#8B6DB5;--green:#4A9B6E;
  --shadow:0 4px 24px rgba(100,60,20,0.09);--shadow-lg:0 8px 40px rgba(100,60,20,0.15);
}}
*{{margin:0;padding:0;box-sizing:border-box}}
html{{scroll-behavior:smooth}}
body{{font-family:'Inter',sans-serif;background:var(--bg);color:var(--text);min-height:100vh;position:relative;overflow-x:hidden;}}

/* Animated Bubbles */
.bubbles-bg{{position:fixed;inset:0;z-index:0;pointer-events:none;overflow:hidden;}}
.bubble{{position:absolute;border-radius:50%;opacity:0.16;animation:floatUp linear infinite;filter:blur(1.5px);}}
.bubble:nth-child(1){{width:90px;height:90px;left:6%;background:radial-gradient(circle,#CF6931,#E8866A);animation-duration:19s;animation-delay:0s;}}
.bubble:nth-child(2){{width:140px;height:140px;left:21%;background:radial-gradient(circle,#D4A76A,#F5C87A);animation-duration:25s;animation-delay:-7s;}}
.bubble:nth-child(3){{width:60px;height:60px;left:40%;background:radial-gradient(circle,#8B6DB5,#BDA0E0);animation-duration:16s;animation-delay:-3s;}}
.bubble:nth-child(4){{width:115px;height:115px;left:57%;background:radial-gradient(circle,#4A9B8E,#7DCFC5);animation-duration:22s;animation-delay:-10s;}}
.bubble:nth-child(5){{width:78px;height:78px;left:72%;background:radial-gradient(circle,#CF6931,#D4A76A);animation-duration:20s;animation-delay:-5s;}}
.bubble:nth-child(6){{width:50px;height:50px;left:87%;background:radial-gradient(circle,#E8866A,#F5C87A);animation-duration:14s;animation-delay:-12s;}}
.bubble:nth-child(7){{width:120px;height:120px;left:14%;background:radial-gradient(circle,#4A9B6E,#8ECFAA);animation-duration:23s;animation-delay:-8s;}}
.bubble:nth-child(8){{width:80px;height:80px;left:49%;background:radial-gradient(circle,#8B6DB5,#CF6931);animation-duration:18s;animation-delay:-2s;}}
.bubble:nth-child(9){{width:100px;height:100px;left:63%;background:radial-gradient(circle,#D4A76A,#4A9B8E);animation-duration:21s;animation-delay:-15s;}}
.bubble:nth-child(10){{width:65px;height:65px;left:93%;background:radial-gradient(circle,#CF6931,#8B6DB5);animation-duration:17s;animation-delay:-6s;}}
@keyframes floatUp{{0%{{transform:translateY(108vh) scale(0.8);opacity:0;}}10%{{opacity:0.16;}}90%{{opacity:0.16;}}100%{{transform:translateY(-12vh) scale(1.1);opacity:0;}}}}

.page-wrap{{position:relative;z-index:1;}}

/* Topbar */
.topbar{{background:rgba(255,255,255,0.84);backdrop-filter:blur(20px);-webkit-backdrop-filter:blur(20px);border-bottom:1px solid var(--border);padding:15px 32px;display:flex;align-items:center;justify-content:space-between;position:sticky;top:0;z-index:50;}}
.topbar-left{{display:flex;align-items:center;gap:12px;}}
.topbar-logo{{width:34px;height:34px;border-radius:9px;background:linear-gradient(135deg,#CF6931,#E8866A);display:flex;align-items:center;justify-content:center;font-size:1rem;box-shadow:0 2px 8px rgba(207,105,49,0.35);}}
.topbar h1{{font-size:1.05rem;font-weight:700;color:var(--text);letter-spacing:-0.3px;}}
.topbar .meta{{font-size:0.74rem;color:var(--text3);}}
.tag{{display:inline-block;padding:3px 10px;border-radius:20px;background:var(--amber-lt);color:var(--amber);font-size:0.68rem;font-weight:600;letter-spacing:.3px;margin-left:8px;}}

/* Controls */
.controls{{background:rgba(255,255,255,0.68);backdrop-filter:blur(12px);padding:11px 32px;border-bottom:1px solid var(--border);display:flex;gap:20px;flex-wrap:wrap;align-items:center;position:relative;z-index:40;}}
.controls label{{font-size:0.74rem;color:var(--text2);font-weight:600;margin-right:5px;}}
select{{background:rgba(255,255,255,0.92);color:var(--text);border:1.5px solid var(--border);border-radius:8px;padding:6px 28px 6px 10px;font-size:0.81rem;font-family:'Inter',sans-serif;cursor:pointer;appearance:none;background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 12 12'%3E%3Cpath fill='%237A6A5A' d='M6 8L1 3h10z'/%3E%3C/svg%3E");background-repeat:no-repeat;background-position:right 9px center;transition:border-color .2s,box-shadow .2s;}}
select:focus{{outline:none;border-color:var(--amber);box-shadow:0 0 0 3px rgba(207,105,49,0.15);}}
select:hover{{border-color:var(--coral);}}

/* Multi-select tier dropdown */
.ms-wrap{{position:relative;display:inline-block;}}
.ms-btn{{background:rgba(255,255,255,0.92);color:var(--text);border:1.5px solid var(--border);border-radius:8px;padding:6px 10px;font-size:0.81rem;font-family:'Inter',sans-serif;cursor:pointer;display:flex;align-items:center;gap:8px;min-width:150px;justify-content:space-between;transition:border-color .2s,box-shadow .2s;}}
.ms-btn:hover{{border-color:var(--coral);}}
.ms-btn:focus{{outline:none;border-color:var(--amber);box-shadow:0 0 0 3px rgba(207,105,49,0.15);}}
.ms-caret{{flex-shrink:0;transition:transform .2s;}}
.ms-wrap.open .ms-caret{{transform:rotate(180deg);}}
.ms-panel{{display:none;position:absolute;top:calc(100% + 4px);left:0;min-width:170px;background:rgba(255,255,255,0.97);border:1.5px solid var(--border);border-radius:10px;box-shadow:var(--shadow-lg);z-index:200;padding:6px 0;}}
.ms-wrap.open .ms-panel{{display:block;}}
.ms-item{{display:flex;align-items:center;gap:8px;padding:7px 14px;cursor:pointer;font-size:0.81rem;color:var(--text);transition:background .12s;}}
.ms-item:hover{{background:var(--amber-lt);}}
.ms-item input[type=checkbox]{{accent-color:var(--amber);width:14px;height:14px;cursor:pointer;}}
.ms-all span{{font-weight:600;}}
.ms-divider{{border:none;border-top:1px solid var(--border);margin:4px 0;}}

/* Download buttons */
.dl-btn{{background:rgba(207,105,49,0.09);color:var(--amber);border:1.5px solid rgba(207,105,49,0.25);border-radius:7px;padding:4px 10px;font-size:0.7rem;font-weight:700;cursor:pointer;font-family:'Inter',sans-serif;transition:background .15s,border-color .15s;white-space:nowrap;}}
.dl-btn:hover{{background:rgba(207,105,49,0.18);border-color:var(--amber);}}
.dl-all-btn{{background:linear-gradient(90deg,var(--amber),var(--coral));color:#fff;border:none;border-radius:8px;padding:7px 16px;font-size:0.78rem;font-weight:700;cursor:pointer;font-family:'Inter',sans-serif;box-shadow:0 2px 8px rgba(207,105,49,0.3);transition:opacity .15s;}}
.dl-all-btn:hover{{opacity:0.88;}}
.card-hdr{{padding:12px 18px;background:linear-gradient(90deg,rgba(207,105,49,0.07),rgba(232,134,106,0.04));border-bottom:1px solid var(--border);font-size:0.81rem;font-weight:700;color:var(--amber);letter-spacing:-0.1px;display:flex;align-items:center;justify-content:space-between;}}
.card-hdr-left{{flex:1;}}
.card-hdr span{{color:var(--text2);font-weight:400;}}

/* Layout */
.body{{padding:22px 32px 40px;max-width:1440px;margin:0 auto;}}

/* KPIs */
.kpi-row{{display:grid;grid-template-columns:repeat(5,1fr);gap:13px;margin-bottom:20px;}}
.kpi{{background:var(--surface2);backdrop-filter:blur(16px);border:1px solid var(--border);border-radius:14px;padding:15px 18px;box-shadow:var(--shadow);transition:transform .2s,box-shadow .2s;position:relative;overflow:hidden;}}
.kpi::before{{content:'';position:absolute;top:-18px;right:-18px;width:70px;height:70px;border-radius:50%;background:var(--kpi-accent,rgba(207,105,49,0.08));}}
.kpi:hover{{transform:translateY(-2px);box-shadow:var(--shadow-lg);}}
.kpi .label{{font-size:0.67rem;color:var(--text2);text-transform:uppercase;letter-spacing:.6px;font-weight:600;margin-bottom:6px;}}
.kpi .kpi-top{{display:flex;align-items:baseline;gap:8px;}}
.kpi .value{{font-size:1.5rem;font-weight:800;color:var(--text);line-height:1;}}
.kpi .sub{{font-size:0.69rem;color:var(--text3);margin-top:4px;}}
.kpi .sub2{{font-size:0.75rem;color:var(--teal);margin-top:2px;font-weight:600;}}
.kpi .conv-bar-wrap{{margin-top:7px;background:rgba(0,0,0,0.06);border-radius:4px;height:4px;overflow:hidden;}}
.kpi .conv-bar{{height:4px;border-radius:4px;background:var(--teal);transition:width .4s;}}
.kpi .conv-pct{{font-size:0.72rem;font-weight:700;margin-top:4px;}}
.kpi.k-blu{{--kpi-accent:rgba(74,155,142,0.12);}} .kpi.k-blu .value{{color:var(--teal);}}
.kpi.k-grn{{--kpi-accent:rgba(74,155,110,0.12);}} .kpi.k-grn .value{{color:var(--green);}}
.kpi.k-amb{{--kpi-accent:rgba(212,167,106,0.15);}} .kpi.k-amb .value{{color:var(--warm);}}
.kpi.k-pur{{--kpi-accent:rgba(139,109,181,0.12);}} .kpi.k-pur .value{{color:var(--purple);}}
.kpi.k-cor{{--kpi-accent:rgba(232,134,106,0.12);}} .kpi.k-cor .value{{color:var(--coral);}}

/* MoM badges */
.mom-up{{font-size:0.68rem;font-weight:700;color:#22c55e;background:rgba(34,197,94,0.1);border-radius:5px;padding:1px 5px;}}
.mom-dn{{font-size:0.68rem;font-weight:700;color:#ef4444;background:rgba(239,68,68,0.1);border-radius:5px;padding:1px 5px;}}
.mom-flat{{font-size:0.68rem;font-weight:700;color:#9ca3af;background:rgba(156,163,175,0.1);border-radius:5px;padding:1px 5px;}}

/* Cards */
.grid-2{{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:16px;}}
.grid-3{{display:grid;grid-template-columns:1.4fr 1fr 1fr;gap:16px;margin-bottom:16px;}}
.card{{background:var(--surface);backdrop-filter:blur(16px);border:1px solid var(--border);border-radius:16px;overflow:hidden;box-shadow:var(--shadow);transition:box-shadow .2s;}}
.card:hover{{box-shadow:var(--shadow-lg);}}
.card-body{{padding:15px 18px;}}
canvas{{max-height:260px;}}

/* Tables */
table{{width:100%;border-collapse:collapse;font-size:0.81rem;}}
th{{padding:9px 13px;text-align:left;font-size:0.66rem;text-transform:uppercase;letter-spacing:.6px;color:var(--text3);font-weight:600;background:rgba(245,240,232,0.65);border-bottom:1.5px solid var(--border);}}
td{{padding:9px 13px;border-bottom:1px solid rgba(209,195,179,0.25);color:var(--text);}}
tr:hover td{{background:rgba(207,105,49,0.04);}}
.tr-total td{{background:rgba(207,105,49,0.07);font-weight:700;color:var(--text);border-top:1.5px solid var(--border);border-bottom:none;}}

/* Pills */
.pill{{display:inline-block;padding:2px 9px;border-radius:6px;font-size:0.71rem;font-weight:600;}}
.p-m1{{background:rgba(74,155,142,0.12);color:var(--teal);border:1.5px solid rgba(74,155,142,0.25);}}
.p-m2{{background:rgba(139,109,181,0.12);color:var(--purple);border:1.5px solid rgba(139,109,181,0.25);}}
.p-m3{{background:rgba(212,167,106,0.16);color:#B07820;border:1.5px solid rgba(212,167,106,0.3);}}
.p-re{{background:rgba(232,134,106,0.14);color:var(--coral);border:1.5px solid rgba(232,134,106,0.3);}}
.p-ng{{background:rgba(74,155,110,0.12);color:var(--green);border:1.5px solid rgba(74,155,110,0.25);}}

/* Misc */
.num{{text-align:right;font-variant-numeric:tabular-nums;}}
.pct{{text-align:right;color:var(--amber);font-size:0.77rem;font-weight:600;}}
.conv{{text-align:right;color:var(--teal);font-size:0.77rem;font-weight:700;}}
.footer{{text-align:center;padding:26px;font-size:0.71rem;color:var(--text3);margin-top:8px;}}

/* Pivot */
.pivot-wrap{{overflow-x:auto;width:100%;}}
.pivot-wrap table{{min-width:900px;}}
.pivot-wrap th.month-hdr{{text-align:center;min-width:88px;background:rgba(245,240,232,0.7);padding:8px 6px;}}
.pivot-wrap td.prev-lbl{{white-space:nowrap;position:sticky;left:0;background:#FDFAF6;z-index:1;border-right:1px solid var(--border);}}
.pivot-wrap tr.tr-total td{{background:rgba(207,105,49,0.06);font-weight:700;color:var(--text);border-top:1.5px solid var(--border);}}
.pv-cell{{text-align:center;padding:8px 6px;vertical-align:middle;}}
.pv-cell.empty{{color:var(--text3);font-weight:400;}}
.pv-total{{font-weight:700;font-size:0.95rem;color:var(--text);display:block;}}
.pv-sales{{font-size:0.72rem;color:var(--teal);font-weight:600;display:block;margin-top:2px;}}
.pv-mom{{font-size:0.65rem;display:block;margin-top:1px;}}
</style>
</head>
<body>

<div class="bubbles-bg">
  <div class="bubble"></div><div class="bubble"></div><div class="bubble"></div>
  <div class="bubble"></div><div class="bubble"></div><div class="bubble"></div>
  <div class="bubble"></div><div class="bubble"></div><div class="bubble"></div>
  <div class="bubble"></div>
</div>

<div class="page-wrap">
<div class="topbar">
  <div class="topbar-left">
    <div class="topbar-logo">📊</div>
    <h1>GroMo Retention Dashboard <span class="tag">V3</span></h1>
  </div>
  <div class="meta">Last updated: {updated} &nbsp;·&nbsp; public.retention_dashboard_v3</div>
</div>

<div class="controls">
  <div style="position:relative">
    <label>Tier</label>
    <div class="ms-wrap" id="tierDropWrap">
      <button class="ms-btn" id="tierDropBtn" onclick="toggleTierDrop(event)" type="button">
        <span id="tierBtnLabel">Platinum + Elite</span>
        <svg class="ms-caret" width="12" height="12" viewBox="0 0 12 12"><path fill="var(--text2)" d="M6 8L1 3h10z"/></svg>
      </button>
      <div class="ms-panel" id="tierPanel">
        <label class="ms-item ms-all">
          <input type="checkbox" id="chkAll" onchange="onAllTierChange(this)">
          <span>All Tiers</span>
        </label>
        <hr class="ms-divider">
        <label class="ms-item"><input type="checkbox" class="tier-chk" value="Elite"    onchange="onTierChange()" checked> <span>Elite</span></label>
        <label class="ms-item"><input type="checkbox" class="tier-chk" value="Platinum" onchange="onTierChange()" checked> <span>Platinum</span></label>
        <label class="ms-item"><input type="checkbox" class="tier-chk" value="Gold"     onchange="onTierChange()"> <span>Gold</span></label>
        <label class="ms-item"><input type="checkbox" class="tier-chk" value="Silver"   onchange="onTierChange()"> <span>Silver</span></label>
      </div>
    </div>
  </div>
  <div>
    <label>Month</label>
    <select id="selMonth" onchange="render()"></select>
  </div>
  <div>
    <label>Activity (charts &amp; detail only)</label>
    <select id="selCurr" onchange="render()">
      <option value="all">All Activity</option>
      <option value="Sales Active">Sales Active</option>
      <option value="Leads Active">Leads Active</option>
    </select>
  </div>
  <div style="margin-left:auto;">
    <button class="dl-all-btn" onclick="downloadAll()">↓ Download All CSVs</button>
  </div>
</div>

<div class="body">
  <!-- KPI Row -->
  <div class="kpi-row">
    <div class="kpi k-blu">
      <div class="label">Total GPs</div>
      <div class="kpi-top"><div class="value" id="kpiTotal">—</div><span id="kpiTotalMom"></span></div>
      <div class="sub">All buckets · selected tier</div>
      <div class="sub2" id="kpiTotalSales"></div>
    </div>
    <div class="kpi k-grn">
      <div class="label">M1 Active</div>
      <div class="kpi-top"><div class="value" id="kpiM1">—</div><span id="kpiM1Mom"></span></div>
      <div class="sub">Sold last month</div>
      <div class="sub2" id="kpiM1Sales"></div>
      <div class="conv-bar-wrap"><div class="conv-bar" id="kpiM1Bar" style="width:0%"></div></div>
      <div class="conv-pct" id="kpiM1Conv" style="color:var(--teal)"></div>
    </div>
    <div class="kpi k-amb">
      <div class="label">M2 Active</div>
      <div class="kpi-top"><div class="value" id="kpiM2">—</div><span id="kpiM2Mom"></span></div>
      <div class="sub">Sold 2 months ago</div>
      <div class="sub2" id="kpiM2Sales"></div>
      <div class="conv-bar-wrap"><div class="conv-bar" id="kpiM2Bar" style="width:0%;background:var(--purple)"></div></div>
      <div class="conv-pct" id="kpiM2Conv" style="color:var(--purple)"></div>
    </div>
    <div class="kpi k-pur">
      <div class="label">M3 Active</div>
      <div class="kpi-top"><div class="value" id="kpiM3">—</div><span id="kpiM3Mom"></span></div>
      <div class="sub">Sold 3 months ago</div>
      <div class="sub2" id="kpiM3Sales"></div>
      <div class="conv-bar-wrap"><div class="conv-bar" id="kpiM3Bar" style="width:0%;background:var(--warm)"></div></div>
      <div class="conv-pct" id="kpiM3Conv" style="color:var(--warm)"></div>
    </div>
    <div class="kpi k-cor">
      <div class="label">Re-activation</div>
      <div class="kpi-top"><div class="value" id="kpiReact">—</div><span id="kpiReactMom"></span></div>
      <div class="sub">Dormant 4+ months</div>
      <div class="sub2" id="kpiReactSales"></div>
      <div class="conv-bar-wrap"><div class="conv-bar" id="kpiReactBar" style="width:0%;background:var(--coral)"></div></div>
      <div class="conv-pct" id="kpiReactConv" style="color:var(--coral)"></div>
    </div>
  </div>

  <!-- Pivot 1 -->
  <div class="card" style="margin-bottom:12px">
    <div class="card-hdr">
      <div class="card-hdr-left">📅 Pivot 1 — Bucket Size <span>· Total GPs in each bucket · based on when they last sold · small badge = MoM change</span></div>
      <button class="dl-btn" onclick="dlPivot1()">↓ CSV</button>
    </div>
    <div class="card-body pivot-wrap" style="padding:0">
      <table id="pivotTable"></table>
    </div>
  </div>

  <!-- Pivot 2 -->
  <div class="card" style="margin-bottom:12px">
    <div class="card-hdr">
      <div class="card-hdr-left">🟢 Pivot 2 — Sales Active &amp; Conversion % <span>· Count (conversion%) per bucket · Total row → next month's M1</span></div>
      <button class="dl-btn" onclick="dlPivot2()">↓ CSV</button>
    </div>
    <div class="card-body pivot-wrap" style="padding:0">
      <table id="pivotSalesTable"></table>
    </div>
  </div>

  <!-- Cross-month note -->
  <div style="background:rgba(74,155,142,0.08);border:1px solid rgba(74,155,142,0.25);border-radius:10px;padding:11px 18px;margin-bottom:16px;font-size:0.8rem;color:var(--text2);">
    <strong style="color:var(--teal)">How to read these two pivots together:</strong>
    Pivot 1 = bucket sizes (history-based). Pivot 2 = who sold again (this month).
    <strong>Pivot 2 Total (Jan) = Pivot 1 M1 (Feb) — across all tiers gap is exactly 0 ✅</strong><br>
    Within a single tier (Platinum+), a ~4% gap is expected: GPs who crossed the Platinum threshold mid-month appear in next month's M1 but not this month's Platinum Sales Active. Not a bug.
  </div>

  <div class="grid-3">
    <div class="card">
      <div class="card-hdr">
        <div class="card-hdr-left">📈 M1 Retention % Trend</div>
        <button class="dl-btn" onclick="dlTrend()">↓ CSV</button>
      </div>
      <div class="card-body"><canvas id="trendChart"></canvas></div>
    </div>
    <div class="card">
      <div class="card-hdr">
        <div class="card-hdr-left">🍩 This Month — GP Breakdown</div>
        <button class="dl-btn" onclick="dlPie()">↓ CSV</button>
      </div>
      <div class="card-body"><canvas id="pieChart"></canvas></div>
    </div>
    <div class="card">
      <div class="card-hdr">
        <div class="card-hdr-left">💰 Avg Payout by Bucket (Sales Active)</div>
        <button class="dl-btn" onclick="dlPayout()">↓ CSV</button>
      </div>
      <div class="card-body"><canvas id="payoutChart"></canvas></div>
    </div>
  </div>

  <!-- Detail Table -->
  <div class="card" style="margin-bottom:16px">
    <div class="card-hdr">
      <div class="card-hdr-left">📋 Detailed Breakdown — Selected Month &amp; Tier</div>
      <button class="dl-btn" onclick="dlDetail()">↓ CSV</button>
    </div>
    <div class="card-body" style="padding:0">
      <table>
        <thead>
          <tr>
            <th>Previous Level</th>
            <th>Current Level</th>
            <th class="num">GPs</th>
            <th class="pct">% of Total</th>
            <th class="conv">Conversion %</th>
            <th class="num">Total Payout (₹)</th>
            <th class="num">Avg Payout / GP (₹)</th>
          </tr>
        </thead>
        <tbody id="detailTable"></tbody>
      </table>
    </div>
  </div>

  <!-- Tier breakdown + Historical -->
  <div class="grid-2" style="margin-top:0px">
    <div class="card">
      <div class="card-hdr">
        <div class="card-hdr-left">🏆 Tier Breakdown — This Month</div>
        <button class="dl-btn" onclick="dlTier()">↓ CSV</button>
      </div>
      <div class="card-body" style="padding:0">
        <table>
          <thead><tr><th>Tier</th><th class="num">Total GPs</th><th class="num">Sales Active</th><th class="pct">Sales %</th><th class="pct">MoM Δ</th><th class="num">Avg Payout (₹)</th></tr></thead>
          <tbody id="tierTable"></tbody>
        </table>
      </div>
    </div>
    <div class="card">
      <div class="card-hdr">
        <div class="card-hdr-left">🕐 Historical Trend — Bucket Conversion %</div>
        <button class="dl-btn" onclick="dlHist()">↓ CSV</button>
      </div>
      <div class="card-body"><canvas id="histChart"></canvas></div>
    </div>
  </div>
</div>

<div class="footer">GroMo Retention &nbsp;·&nbsp; Auto-refreshed daily via GitHub Actions &nbsp;·&nbsp; V3 Query</div>

<script>
const RAW = {data_json};
const PREV_ORDER = {{"New GP":0,"M1 Active":1,"M2 Active":2,"M3 Active":3,"Re-activation":4}};
const PREV_COLOR = {{"New GP":"#4A9B6E","M1 Active":"#4A9B8E","M2 Active":"#8B6DB5","M3 Active":"#D4A76A","Re-activation":"#E8866A"}};
const TIER_ORDER = {{"Elite":0,"Platinum":1,"Gold":2,"Silver":3}};
let charts = {{}};

function getMonths() {{ return [...new Set(RAW.map(r=>r.month))].sort(); }}
function getTiers() {{
  const checked=[...document.querySelectorAll('.tier-chk:checked')].map(c=>c.value);
  return checked.length===0?null:checked;
}}
function getTiersLabel() {{
  const checked=[...document.querySelectorAll('.tier-chk:checked')].map(c=>c.value);
  const all=[...document.querySelectorAll('.tier-chk')];
  if(checked.length===0) return 'None';
  if(checked.length===all.length) return 'All Tiers';
  return checked.join(', ');
}}
function syncAllCheckbox() {{
  const chks=[...document.querySelectorAll('.tier-chk')];
  const allChecked=chks.every(c=>c.checked);
  const noneChecked=chks.every(c=>!c.checked);
  const allChk=document.getElementById('chkAll');
  allChk.checked=allChecked;
  allChk.indeterminate=!allChecked&&!noneChecked;
}}
function onAllTierChange(cb) {{
  document.querySelectorAll('.tier-chk').forEach(c=>{{c.checked=cb.checked;}});
  document.getElementById('tierBtnLabel').textContent=cb.checked?'All Tiers':'None';
  render();
}}
function onTierChange() {{
  syncAllCheckbox();
  document.getElementById('tierBtnLabel').textContent=getTiersLabel();
  render();
}}
function toggleTierDrop(e) {{
  e.stopPropagation();
  document.getElementById('tierDropWrap').classList.toggle('open');
}}
document.addEventListener('click',function(e){{
  const wrap=document.getElementById('tierDropWrap');
  if(wrap&&!wrap.contains(e.target)) wrap.classList.remove('open');
}});
function filterData({{tiers=null,month=null,curr=null}}) {{
  return RAW.filter(r=>(!tiers||tiers.includes(r.tier))&&(!month||r.month===month)&&(!curr||curr==="all"||r.curr===curr));
}}
function fmt(n) {{ return n>=1000?(n/1000).toFixed(1)+"K":String(n); }}
function fmtR(n) {{ return n<=0?"—":"₹"+(n>=100000?(n/100000).toFixed(1)+"L":n>=1000?(n/1000).toFixed(1)+"K":n.toFixed(0)); }}
function fmtRFull(n) {{ return n<=0?"0":"₹"+Math.round(n).toLocaleString(); }}
function fmtN(n) {{ return (!n||n===0)?"—":n.toLocaleString(); }}
function fmtM(m) {{
  const [yr,mo]=m.split("-");
  return ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"][parseInt(mo)-1]+" '"+yr.slice(2);
}}
function pillHtml(prev) {{
  const cls={{"New GP":"p-ng","M1 Active":"p-m1","M2 Active":"p-m2","M3 Active":"p-m3","Re-activation":"p-re"}};
  return `<span class="pill ${{cls[prev]||''}}">${{prev}}</span>`;
}}
function destroyChart(id) {{ if(charts[id]){{charts[id].destroy();delete charts[id];}} }}

// MoM badge
function momBadge(curr, prev) {{
  if(!prev||prev===0) return '';
  const pct = ((curr-prev)/prev*100);
  if(Math.abs(pct)<0.5) return `<span class="mom-flat">– 0%</span>`;
  const cls = pct>0?'mom-up':'mom-dn';
  const sign = pct>0?'▲':'▼';
  return `<span class="${{cls}}">${{sign}} ${{Math.abs(pct).toFixed(1)}}%</span>`;
}}

// pp (percentage-point) MoM badge for conversion rate changes
function ppBadge(ppDiff, prevBucket) {{
  if(!prevBucket) return '';
  if(Math.abs(ppDiff)<1) return `<span class="mom-flat">– 0pp</span>`;
  const cls=ppDiff>0?'mom-up':'mom-dn';
  const sign=ppDiff>0?'▲':'▼';
  return `<span class="${{cls}}">${{sign}} ${{Math.abs(ppDiff)}}pp</span>`;
}}

// ── CSV Download utilities ──────────────────────────────────────────────────
function toCSV(rows) {{
  return rows.map(r=>r.map(c=>{{
    const s=String(c==null?'':c);
    return s.includes(',')||s.includes('"')||s.includes('\\n')?`"${{s.replace(/"/g,'""')}}"`:s;
  }}).join(',')).join('\\n');
}}
function triggerDownload(csvStr, filename) {{
  const blob = new Blob([csvStr],{{type:'text/csv;charset=utf-8;'}});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  document.body.appendChild(a); a.click(); document.body.removeChild(a);
  URL.revokeObjectURL(a.href);
}}

function getSuffix() {{
  const label=document.getElementById('tierBtnLabel').textContent.replace(/[^a-zA-Z0-9+]/g,'_');
  const month=document.getElementById('selMonth').value;
  return `${{label}}_${{month}}`;
}}

// ── Per-visual download functions ──────────────────────────────────────────
let _lastRenderState = {{}};  // cache for downloads

function dlPivot1() {{
  const {{tiers,months,prevKeys,pivot}} = _lastRenderState;
  const recentM = months.slice(-13).reverse();
  const header = ['Bucket',...recentM];
  const rows = [header];
  prevKeys.forEach(pk => {{
    rows.push([pk,...recentM.map(m=>pivot[pk][m].total||0)]);
  }});
  const colTotRow = ['Total',...recentM.map(m=>prevKeys.reduce((s,pk)=>s+pivot[pk][m].total,0))];
  rows.push(colTotRow);
  triggerDownload(toCSV(rows), `pivot1_bucket_size_${{getSuffix()}}.csv`);
}}

function dlPivot2() {{
  const {{tiers,months,prevKeys,pivot,pivotSales}} = _lastRenderState;
  const recentM = months.slice(-13).reverse();
  const header = ['Bucket',...recentM.flatMap(m=>[fmtM(m)+' Count',fmtM(m)+' Conv%'])];
  const rows = [header];
  prevKeys.forEach(pk => {{
    rows.push([pk,...recentM.flatMap(m=>{{
      const v=pivotSales[pk][m]||0;
      const tot=pivot[pk][m].total||0;
      return [v, tot?((v/tot)*100).toFixed(1)+'%':'—'];
    }})]);
  }});
  const totRow = ['Total Sales Active',...recentM.flatMap(m=>{{
    const s=prevKeys.reduce((t,pk)=>t+(pivotSales[pk][m]||0),0);
    const tot=prevKeys.reduce((t,pk)=>t+pivot[pk][m].total,0);
    return [s, tot?((s/tot)*100).toFixed(1)+'%':'—'];
  }})];
  rows.push(totRow);
  triggerDownload(toCSV(rows), `pivot2_sales_active_${{getSuffix()}}.csv`);
}}

function dlDetail() {{
  const {{prevKeys,byPrevAll,byPrevSales,detailRowMap,detailTotal,detailPayout,currSel}} = _lastRenderState;
  const header = ['Previous Level','Activity Filter','GPs','% of Total','Conversion % (Sales/Bucket)','Total Payout (INR)','Avg Payout/GP (INR)'];
  const rows = [header];
  prevKeys.forEach(pk => {{
    const d = detailRowMap[pk]||{{gps:0,payout:0}};
    const bucketTotal = byPrevAll[pk]||0;
    const salesInBucket = byPrevSales[pk]||0;
    const convPct = bucketTotal ? ((salesInBucket/bucketTotal)*100).toFixed(1)+'%' : '—';
    rows.push([pk, currSel==='all'?'All Activity':currSel, d.gps,
      detailTotal?((d.gps/detailTotal)*100).toFixed(1)+'%':'—',
      convPct, Math.round(d.payout), d.gps&&d.payout?Math.round(d.payout/d.gps):0]);
  }});
  rows.push(['Total','',detailTotal,'100%','—',Math.round(detailPayout),detailTotal?Math.round(detailPayout/detailTotal):0]);
  triggerDownload(toCSV(rows), `detail_breakdown_${{getSuffix()}}.csv`);
}}

function dlTier() {{
  const {{month,prevMonth}} = _lastRenderState;
  const allTiers = [...new Set(RAW.filter(r=>r.month===month).map(r=>r.tier))].sort((a,b)=>(TIER_ORDER[a]??9)-(TIER_ORDER[b]??9));
  const header = ['Tier','Total GPs','Sales Active','Sales %','MoM Sales % Change','Avg Payout Sales Active (INR)'];
  const rows = [header];
  allTiers.forEach(t => {{
    const all=RAW.filter(r=>r.month===month&&r.tier===t);
    const sales=all.filter(r=>r.curr==='Sales Active');
    const tot=all.reduce((s,r)=>s+r.gps,0);
    const sGps=sales.reduce((s,r)=>s+r.gps,0);
    const sPay=sales.reduce((s,r)=>s+r.payout,0);
    const curPct=tot?(sGps/tot*100):0;
    let momStr='—';
    if(prevMonth) {{
      const pAll=RAW.filter(r=>r.month===prevMonth&&r.tier===t);
      const pTot=pAll.reduce((s,r)=>s+r.gps,0);
      const pSales=pAll.filter(r=>r.curr==='Sales Active').reduce((s,r)=>s+r.gps,0);
      if(pTot) {{const pp=pSales/pTot*100; momStr=(curPct-pp>0?'+':'')+((curPct-pp).toFixed(1))+'pp';}}
    }}
    rows.push([t,tot,sGps,curPct.toFixed(1)+'%',momStr,sGps?Math.round(sPay/sGps):0]);
  }});
  triggerDownload(toCSV(rows), `tier_breakdown_${{getSuffix()}}.csv`);
}}

function dlTrend() {{
  const {{tiers,months}} = _lastRenderState;
  const header = ['Month','Total GPs','M1 Sales Active','M1 %','M2 Sales Active','M2 %','M3 Sales Active','M3 %','Re-activation Sales Active','Re-activation %'];
  const rows = [header];
  months.forEach(m => {{
    const mData=filterData({{tiers,month:m,curr:'Sales Active'}});
    const tot=mData.reduce((s,r)=>s+r.gps,0);
    const getN=pk=>mData.filter(r=>r.prev===pk).reduce((s,r)=>s+r.gps,0);
    const pks=['M1 Active','M2 Active','M3 Active','Re-activation'];
    rows.push([fmtM(m),tot,...pks.flatMap(pk=>{{const n=getN(pk);return[n,tot?((n/tot)*100).toFixed(1)+'%':'—'];}})]);
  }});
  triggerDownload(toCSV(rows), `m1_trend_${{getSuffix()}}.csv`);
}}

function dlHist() {{
  const {{tiers,months}} = _lastRenderState;
  const pks=['M1 Active','M2 Active','M3 Active','Re-activation'];
  const header=['Month','Total GPs',...pks.flatMap(pk=>[pk+' Sales',pk+' %'])];
  const rows=[header];
  months.forEach(m=>{{
    const mData=filterData({{tiers,month:m,curr:'Sales Active'}});
    const tot=mData.reduce((s,r)=>s+r.gps,0);
    rows.push([fmtM(m),tot,...pks.flatMap(pk=>{{const n=mData.filter(r=>r.prev===pk).reduce((s,r)=>s+r.gps,0);return[n,tot?((n/tot)*100).toFixed(1)+'%':'—'];}})]);
  }});
  triggerDownload(toCSV(rows), `historical_trend_${{getSuffix()}}.csv`);
}}

function dlPie() {{
  const {{byPrevAll,byPrevSales,total}} = _lastRenderState;
  const header=['Bucket','Total GPs','% of Total','Sales Active','Conversion %'];
  const rows=[header];
  const pks=Object.keys(byPrevAll).sort((a,b)=>(PREV_ORDER[a]??9)-(PREV_ORDER[b]??9));
  pks.forEach(pk=>{{
    const n=byPrevAll[pk]||0;
    const s=byPrevSales[pk]||0;
    rows.push([pk,n,total?((n/total)*100).toFixed(1)+'%':'—',s,n?((s/n)*100).toFixed(1)+'%':'—']);
  }});
  triggerDownload(toCSV(rows), `gp_breakdown_${{getSuffix()}}.csv`);
}}

function dlPayout() {{
  const {{salesFiltered}} = _lastRenderState;
  const payMap={{}};
  salesFiltered.forEach(r=>{{if(!payMap[r.prev])payMap[r.prev]={{gps:0,pay:0}};payMap[r.prev].gps+=r.gps;payMap[r.prev].pay+=r.payout;}});
  const header=['Bucket','Sales Active GPs','Total Payout (INR)','Avg Payout/GP (INR)'];
  const rows=[header];
  Object.keys(payMap).sort((a,b)=>(PREV_ORDER[a]??9)-(PREV_ORDER[b]??9)).forEach(pk=>{{
    const d=payMap[pk];
    rows.push([pk,d.gps,Math.round(d.pay),d.gps?Math.round(d.pay/d.gps):0]);
  }});
  triggerDownload(toCSV(rows), `avg_payout_${{getSuffix()}}.csv`);
}}

function dlKpi() {{
  const {{byPrevAll,byPrevSales,prevByPrevAll,prevByPrevSales,total,totalSales}} = _lastRenderState;
  const header=['Bucket','Sales Active','MoM pp Change','Bucket Size','Conversion %'];
  const pks=['M1 Active','M2 Active','M3 Active','Re-activation'];
  const rows=[header,['Total','—','—',total,total?((totalSales/total)*100).toFixed(1)+'%':'—']];
  pks.forEach(pk=>{{
    const n=byPrevAll[pk]||0; const s=byPrevSales[pk]||0;
    const prev=prevByPrevAll?.[pk]||0; const prevS=prevByPrevSales?.[pk]||0;
    const convPct=n?Math.round((s/n)*100):0;
    const prevConvPct=prev?Math.round((prevS/prev)*100):0;
    const ppDiff=convPct-prevConvPct;
    const ppStr=prev?(ppDiff>0?'+':'')+ppDiff+'pp':'—';
    rows.push([pk,s,ppStr,n,n?convPct+'%':'—']);
  }});
  triggerDownload(toCSV(rows), `kpis_${{getSuffix()}}.csv`);
}}

function downloadAll() {{
  dlKpi(); dlPivot1(); dlPivot2(); dlDetail(); dlTier(); dlTrend(); dlHist(); dlPie(); dlPayout();
}}

// ── Bar label plugin ────────────────────────────────────────────────────────
const barLabelPlugin = {{
  id:'barLabels',
  afterDatasetsDraw(chart) {{
    const {{ctx,data}} = chart;
    chart.getDatasetMeta(0).data.forEach((bar,i) => {{
      const val = data.datasets[0].data[i];
      if(!val) return;
      ctx.save();
      ctx.fillStyle='#9ca3af'; ctx.font='600 10px Inter';
      ctx.textAlign='center'; ctx.textBaseline='bottom';
      ctx.fillText(fmtR(val), bar.x, bar.y-3);
      ctx.restore();
    }});
  }}
}};

// ── Main render ─────────────────────────────────────────────────────────────
function render() {{
  const month   = document.getElementById("selMonth").value;
  const currSel = document.getElementById("selCurr").value;
  const tiers   = getTiers();
  const months  = getMonths();
  const prevKeys = ["New GP","M1 Active","M2 Active","M3 Active","Re-activation"];

  // Previous month for MoM
  const mIdx = months.indexOf(month);
  const prevMonth = mIdx>0 ? months[mIdx-1] : null;

  // ── KPIs ──
  const allFiltered   = filterData({{tiers, month, curr:"all"}});
  const salesFiltered = filterData({{tiers, month, curr:"Sales Active"}});

  const byPrevAll={{}}, byPrevSales={{}};
  let total=0, totalPayout=0;
  allFiltered.forEach(r=>{{ byPrevAll[r.prev]=(byPrevAll[r.prev]||0)+r.gps; total+=r.gps; totalPayout+=r.payout; }});
  salesFiltered.forEach(r=>{{ byPrevSales[r.prev]=(byPrevSales[r.prev]||0)+r.gps; }});
  const totalSales=Object.values(byPrevSales).reduce((s,v)=>s+v,0);

  // Previous month KPI data for MoM
  const prevByPrevAll={{}};
  if(prevMonth) {{
    filterData({{tiers, month:prevMonth, curr:"all"}}).forEach(r=>{{
      prevByPrevAll[r.prev]=(prevByPrevAll[r.prev]||0)+r.gps;
    }});
  }}
  const prevTotal=Object.values(prevByPrevAll).reduce((s,v)=>s+v,0);

  // Update KPIs
  document.getElementById("kpiTotal").textContent  = total.toLocaleString();
  document.getElementById("kpiTotalMom").innerHTML = momBadge(total, prevTotal);
  document.getElementById("kpiTotalSales").textContent = totalSales ? totalSales.toLocaleString()+" Sales Active" : "";

  // Previous month sales active per bucket (for pp MoM badge)
  const prevByPrevSales={{}};
  if(prevMonth) {{
    filterData({{tiers, month:prevMonth, curr:"Sales Active"}}).forEach(r=>{{
      prevByPrevSales[r.prev]=(prevByPrevSales[r.prev]||0)+r.gps;
    }});
  }}

  [["M1","M1 Active"],["M2","M2 Active"],["M3","M3 Active"],["React","Re-activation"]].forEach(([id,pk])=>{{
    const n=byPrevAll[pk]||0, s=byPrevSales[pk]||0, prev=prevByPrevAll[pk]||0;
    const prevS=prevByPrevSales[pk]||0;
    const convPct     = n    ? Math.round((s/n)*100)    : 0;
    const prevConvPct = prev ? Math.round((prevS/prev)*100) : 0;
    const ppDiff = convPct - prevConvPct;
    document.getElementById(`kpi${{id}}`).textContent     = s>0 ? s.toLocaleString() : '—';
    document.getElementById(`kpi${{id}}Mom`).innerHTML    = ppBadge(ppDiff, prev);
    document.getElementById(`kpi${{id}}Sales`).textContent= n ? "out of "+n.toLocaleString() : "";
    document.getElementById(`kpi${{id}}Bar`).style.width  = convPct+"%";
    document.getElementById(`kpi${{id}}Conv`).textContent = n ? convPct+"% converted" : "";
  }});

  // ── Pivot 1: Bucket sizes with MoM indicator per cell ──
  const pivot={{}};
  prevKeys.forEach(pk=>{{ pivot[pk]={{}}; months.forEach(m=>{{ pivot[pk][m]={{total:0,sales:0}}; }}); }});
  RAW.filter(r=>!tiers||tiers.includes(r.tier)).forEach(r=>{{
    if(!pivot[r.prev]||pivot[r.prev][r.month]===undefined) return;
    pivot[r.prev][r.month].total+=r.gps;
    if(r.curr==="Sales Active") pivot[r.prev][r.month].sales+=r.gps;
  }});
  const colTot={{}};
  months.forEach(m=>{{ colTot[m]={{total:0}}; prevKeys.forEach(pk=>{{ colTot[m].total+=pivot[pk][m].total; }}); }});
  const recentMonths = months.slice(-13).reverse();

  document.getElementById("pivotTable").innerHTML = `
    <thead><tr>
      <th class="prev-lbl" style="min-width:136px">Retention Bucket</th>
      ${{recentMonths.map(m=>`<th class="month-hdr">${{fmtM(m)}}</th>`).join("")}}
    </tr></thead>
    <tbody>
      ${{prevKeys.map(pk=>`
        <tr>
          <td class="prev-lbl">${{pillHtml(pk)}}</td>
          ${{recentMonths.map(m=>{{
            const d=pivot[pk][m]; if(d.total===0) return `<td class="pv-cell empty">—</td>`;
            const mIdxL=months.indexOf(m); const pm=mIdxL>0?months[mIdxL-1]:null;
            const prevVal=pm?pivot[pk][pm].total:0;
            const momH=prevVal?momBadge(d.total,prevVal):'';
            return `<td class="pv-cell"><span class="pv-total">${{d.total.toLocaleString()}}</span><span class="pv-mom">${{momH}}</span></td>`;
          }}).join("")}}
        </tr>`).join("")}}
      <tr class="tr-total">
        <td class="prev-lbl" style="font-weight:700">Total</td>
        ${{recentMonths.map(m=>{{
          const mIdxL=months.indexOf(m); const pm=mIdxL>0?months[mIdxL-1]:null;
          const momH=pm?momBadge(colTot[m].total,colTot[pm].total):'';
          return `<td class="pv-cell"><span class="pv-total">${{colTot[m].total.toLocaleString()}}</span><span class="pv-mom">${{momH}}</span></td>`;
        }}).join("")}}
      </tr>
    </tbody>`;

  // ── Pivot 2: Sales Active + conversion % ──
  const pivotSales={{}};
  prevKeys.forEach(pk=>{{ pivotSales[pk]={{}}; months.forEach(m=>{{ pivotSales[pk][m]=0; }}); }});
  const colSalesTot={{}};
  months.forEach(m=>{{ colSalesTot[m]=0; }});
  RAW.filter(r=>(!tiers||tiers.includes(r.tier))&&r.curr==="Sales Active").forEach(r=>{{
    if(pivotSales[r.prev]&&pivotSales[r.prev][r.month]!==undefined) {{
      pivotSales[r.prev][r.month]+=r.gps; colSalesTot[r.month]+=r.gps;
    }}
  }});

  document.getElementById("pivotSalesTable").innerHTML = `
    <thead><tr>
      <th class="prev-lbl" style="min-width:136px">Retention Bucket</th>
      ${{recentMonths.map(m=>`<th class="month-hdr">${{fmtM(m)}}</th>`).join("")}}
    </tr></thead>
    <tbody>
      ${{prevKeys.map(pk=>`
        <tr>
          <td class="prev-lbl">${{pillHtml(pk)}}</td>
          ${{recentMonths.map(m=>{{
            const v=pivotSales[pk][m]; const tot=pivot[pk][m].total;
            if(v===0) return `<td class="pv-cell empty">—</td>`;
            const pct=tot?((v/tot)*100).toFixed(0)+'%':'';
            return `<td class="pv-cell"><span class="pv-total" style="color:var(--teal)">${{v.toLocaleString()}}</span><span class="pv-sales">${{pct}}</span></td>`;
          }}).join("")}}
        </tr>`).join("")}}
      <tr class="tr-total">
        <td class="prev-lbl" style="font-weight:700">Total Sales Active</td>
        ${{recentMonths.map((m,i)=>{{
          const nextM=recentMonths[i-1];
          const nextM1=nextM?pivot["M1 Active"][nextM].total:null;
          const match=nextM1!==null&&Math.abs(colSalesTot[m]-nextM1)/(nextM1||1)<0.1;
          const totAll=colTot[m].total;
          const overallPct=totAll?((colSalesTot[m]/totAll)*100).toFixed(1)+'%':'';
          return `<td class="pv-cell">
            <span class="pv-total" style="color:var(--teal)">${{colSalesTot[m].toLocaleString()}}</span>
            <span class="pv-sales">${{overallPct}}</span>
            ${{nextM1!==null?`<span class="pv-sales" style="color:${{match?'var(--green)':'var(--coral)'}}">\u2192${{nextM1}} M1</span>`:''}}
          </td>`;
        }}).join("")}}
      </tr>
    </tbody>`;

  // ── Detail Table ──
  const filtered      = filterData({{tiers, month, curr:currSel}});
  const monthFiltered = filtered.filter(r=>r.month===month);
  let detailTotal=0, detailPayout=0;
  monthFiltered.forEach(r=>{{detailTotal+=r.gps;detailPayout+=r.payout;}});
  const detailRowMap={{}};
  monthFiltered.forEach(r=>{{
    if(!detailRowMap[r.prev]) detailRowMap[r.prev]={{gps:0,payout:0}};
    detailRowMap[r.prev].gps+=r.gps; detailRowMap[r.prev].payout+=r.payout;
  }});

  document.getElementById("detailTable").innerHTML = prevKeys.map(pk=>{{
    const d=detailRowMap[pk]||{{gps:0,payout:0}};
    const bucketTotal=byPrevAll[pk]||0;
    const salesInBucket=byPrevSales[pk]||0;
    const convPct=bucketTotal?((salesInBucket/bucketTotal)*100).toFixed(1)+'%':'—';
    return `<tr>
      <td>${{pillHtml(pk)}}</td>
      <td>${{currSel==="all"?"All Activity":currSel}}</td>
      <td class="num">${{fmtN(d.gps)}}</td>
      <td class="pct">${{detailTotal?((d.gps/detailTotal)*100).toFixed(1)+"%":"—"}}</td>
      <td class="conv">${{convPct}}</td>
      <td class="num">${{fmtR(d.payout)}}</td>
      <td class="num">${{d.gps&&d.payout?fmtR(d.payout/d.gps):"—"}}</td>
    </tr>`;
  }}).join("")+`<tr class="tr-total"><td colspan="2">Total</td><td class="num">${{detailTotal.toLocaleString()}}</td><td class="pct">100%</td><td class="conv">—</td><td class="num">${{fmtR(detailPayout)}}</td><td class="num">${{detailTotal?fmtR(detailPayout/detailTotal):"—"}}</td></tr>`;

  // ── Pie Chart ──
  destroyChart("pie");
  const prevLabels=Object.keys(byPrevAll).sort((a,b)=>(PREV_ORDER[a]??9)-(PREV_ORDER[b]??9));
  charts["pie"]=new Chart(document.getElementById("pieChart"),{{
    type:"doughnut",
    data:{{labels:prevLabels,datasets:[{{data:prevLabels.map(l=>byPrevAll[l]),backgroundColor:prevLabels.map(l=>PREV_COLOR[l]||"#666"),borderWidth:1,borderColor:"#0d111c"}}]}},
    options:{{plugins:{{legend:{{labels:{{color:"#9ca3af",font:{{size:11}}}}}},tooltip:{{callbacks:{{label:ctx=>` ${{ctx.label}}: ${{ctx.raw.toLocaleString()}} (${{total?((ctx.raw/total)*100).toFixed(1):0}}%)`}}}}}}}}
  }});

  // ── Payout Bar with labels ──
  destroyChart("payout");
  const payoutByPrev={{}};
  salesFiltered.forEach(r=>{{if(!payoutByPrev[r.prev])payoutByPrev[r.prev]={{gps:0,pay:0}};payoutByPrev[r.prev].gps+=r.gps;payoutByPrev[r.prev].pay+=r.payout;}});
  const pavgLabels=Object.keys(payoutByPrev).sort((a,b)=>(PREV_ORDER[a]??9)-(PREV_ORDER[b]??9));
  const pavgData=pavgLabels.map(l=>payoutByPrev[l].gps?Math.round(payoutByPrev[l].pay/payoutByPrev[l].gps):0);
  charts["payout"]=new Chart(document.getElementById("payoutChart"),{{
    type:"bar",
    data:{{labels:pavgLabels,datasets:[{{label:"Avg Payout (₹)",data:pavgData,backgroundColor:pavgLabels.map(l=>PREV_COLOR[l]||"#666"),borderRadius:4}}]}},
    options:{{layout:{{padding:{{top:20}}}},scales:{{x:{{ticks:{{color:"#6b7280"}},grid:{{color:"#1f2937"}}}},y:{{ticks:{{color:"#6b7280",callback:v=>fmtR(v)}},grid:{{color:"#1f2937"}}}}}},plugins:{{legend:{{display:false}}}}}},
    plugins:[barLabelPlugin]
  }});

  // ── M1 Trend ──
  destroyChart("trend");
  const m1Pct=months.map(m=>{{
    const mData=filterData({{tiers,month:m,curr:"Sales Active"}});
    const tot=mData.reduce((s,r)=>s+r.gps,0);
    const m1=mData.filter(r=>r.prev==="M1 Active").reduce((s,r)=>s+r.gps,0);
    return tot?parseFloat(((m1/tot)*100).toFixed(1)):null;
  }});
  charts["trend"]=new Chart(document.getElementById("trendChart"),{{
    type:"line",
    data:{{labels:months.map(fmtM),datasets:[{{label:"M1 Active %",data:m1Pct,borderColor:"#60a5fa",backgroundColor:"#60a5fa22",fill:true,tension:.3,pointRadius:3}}]}},
    options:{{scales:{{x:{{ticks:{{color:"#6b7280",maxRotation:45}},grid:{{color:"#1f2937"}}}},y:{{min:0,max:100,ticks:{{color:"#6b7280",callback:v=>v+"%"}},grid:{{color:"#1f2937"}}}}}},plugins:{{legend:{{display:false}},tooltip:{{callbacks:{{label:ctx=>`M1 %: ${{ctx.raw}}%`}}}}}}}}
  }});

  // ── Historical multi-line ──
  destroyChart("hist");
  const histPrevKeys=["M1 Active","M2 Active","M3 Active","Re-activation"];
  const histDatasets=histPrevKeys.map(pk=>{{
    const data=months.map(m=>{{
      const mData=filterData({{tiers,month:m,curr:"Sales Active"}});
      const tot=mData.reduce((s,r)=>s+r.gps,0);
      const n=mData.filter(r=>r.prev===pk).reduce((s,r)=>s+r.gps,0);
      return tot?parseFloat(((n/tot)*100).toFixed(1)):null;
    }});
    return {{label:pk,data,borderColor:PREV_COLOR[pk],backgroundColor:"transparent",tension:.3,pointRadius:3}};
  }});
  charts["hist"]=new Chart(document.getElementById("histChart"),{{
    type:"line",
    data:{{labels:months.map(fmtM),datasets:histDatasets}},
    options:{{scales:{{x:{{ticks:{{color:"#6b7280",maxRotation:45}},grid:{{color:"#1f2937"}}}},y:{{min:0,ticks:{{color:"#6b7280",callback:v=>v+"%"}},grid:{{color:"#1f2937"}}}}}},plugins:{{legend:{{labels:{{color:"#9ca3af",font:{{size:10}}}}}}}}}}
  }});

  // ── Tier Table ──
  const allTiers=[...new Set(RAW.filter(r=>r.month===month).map(r=>r.tier))].sort((a,b)=>(TIER_ORDER[a]??9)-(TIER_ORDER[b]??9));
  document.getElementById("tierTable").innerHTML=allTiers.map(t=>{{
    const all=RAW.filter(r=>r.month===month&&r.tier===t);
    const sales=all.filter(r=>r.curr==="Sales Active");
    const tot=all.reduce((s,r)=>s+r.gps,0);
    const sGps=sales.reduce((s,r)=>s+r.gps,0);
    const sPay=sales.reduce((s,r)=>s+r.payout,0);
    const curPct=tot?(sGps/tot*100):0;
    let momStr='—';
    if(prevMonth) {{
      const pAll=RAW.filter(r=>r.month===prevMonth&&r.tier===t);
      const pTot=pAll.reduce((s,r)=>s+r.gps,0);
      const pSales=pAll.filter(r=>r.curr==="Sales Active").reduce((s,r)=>s+r.gps,0);
      if(pTot) {{
        const pp=pSales/pTot*100; const diff=curPct-pp;
        const cls=diff>0?'mom-up':diff<0?'mom-dn':'mom-flat';
        momStr=`<span class="${{cls}}">${{diff>0?'▲':'▼'}} ${{Math.abs(diff).toFixed(1)}}pp</span>`;
      }}
    }}
    return `<tr><td>${{t}}</td><td class="num">${{tot.toLocaleString()}}</td><td class="num">${{sGps.toLocaleString()}}</td><td class="pct">${{curPct.toFixed(1)}}%</td><td class="pct">${{momStr}}</td><td class="num">${{sGps?fmtR(sPay/sGps):"—"}}</td></tr>`;
  }}).join("");

  // Cache state for download functions
  _lastRenderState = {{tiers,months,prevKeys,pivot,pivotSales,byPrevAll,byPrevSales,
    prevByPrevAll,prevByPrevSales,total,totalSales,totalPayout,detailTotal,detailPayout,
    detailRowMap,currSel,month,prevMonth,salesFiltered}};
}}

// ── Init ────────────────────────────────────────────────────────────────────
window.onload = () => {{
  const months = getMonths();
  const sel = document.getElementById("selMonth");
  months.slice().reverse().forEach(m => {{
    const o=document.createElement("option"); o.value=m; o.textContent=fmtM(m); sel.appendChild(o);
  }});
  syncAllCheckbox();
  render();
}};
</script>
</body>
</html>"""
    return html


if __name__ == "__main__":
    print("Fetching data from Redshift...")
    data = fetch_data()
    print(f"Fetched {len(data)} rows.")
    html = build_html(data)
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Dashboard written to {OUTPUT_PATH}")
