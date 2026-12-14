"""Interactive 60fps HTML5/SVG Solar-PHES Digital Twin animation and control block diagrams."""
import json
import numpy as np
import streamlit.components.v1 as components


def _downsample_trajectory(result, max_frames=240):
    t = result["t"]
    n = len(t)
    idx = np.unique(np.linspace(0, n - 1, min(n, max_frames), dtype=int))
    return {
        "t": np.round(t[idx], 1).tolist(),
        "h_u": np.round(result["x"][idx, 0], 4).tolist(),
        "h_l": np.round(result["x"][idx, 1], 4).tolist(),
        "omega": np.round(result["x"][idx, 2], 2).tolist(),
        "hu_ref": np.round(result["ref"][idx, 0], 4).tolist(),
        "u_p": np.round(result["u"][idx, 0], 3).tolist(),
        "a_t": np.round(result["u"][idx, 1], 3).tolist(),
        "Q_p": np.round(result["Q_p"][idx] * 1000.0, 3).tolist(),  # L/s
        "Q_t": np.round(result["Q_t"][idx] * 1000.0, 3).tolist(),  # L/s
        "P_solar": np.round(result["P_solar"][idx], 1).tolist(),
        "P_load": np.round(result["P_load"][idx], 1).tolist(),
        "P_pump": np.round(result["P_pump"][idx], 1).tolist(),
        "P_gen": np.round(result["P_gen"][idx], 1).tolist(),
        "E_stored": np.round(result["E_stored"][idx], 2).tolist(),
        "modes": [result["modes"][i] for i in idx],
        "interlock": [bool(result["interlock"][i]) for i in idx],
        "Hu": float(result["params"]["Hu"]),
        "Hl": float(result["params"]["Hl"]),
    }


def render_animated_pid(result, theme: dict, speed: float = 1.0, height: int = 560):
    """Render an animated SVG digital-twin process diagram of the Solar-PHES system."""
    data_json = json.dumps(_downsample_trajectory(result))
    html = f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
  body {{ margin: 0; padding: 0; background: transparent; color: {theme['text']}; }}
  .pid-shell {{
    background: {theme['surface']};
    border: 1px solid {theme['border']};
    border-radius: 12px;
    padding: 12px 14px;
  }}
  .pid-toolbar {{
    display: flex; flex-wrap: wrap; align-items: center; gap: 10px;
    margin-bottom: 10px; padding-bottom: 10px;
    border-bottom: 1px solid {theme['border']};
  }}
  .btn {{
    background: {theme['surface_alt']}; color: {theme['text']};
    border: 1px solid {theme['border']}; border-radius: 7px;
    padding: 5px 12px; font-size: 13px; font-weight: 600; cursor: pointer;
  }}
  .btn-primary {{
    background: {theme['accent']}; color: #0b1120; border-color: {theme['accent']};
  }}
  .scrubber {{ flex: 1; min-width: 150px; accent-color: {theme['accent']}; cursor: pointer; }}
  .readout-pill {{
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 12px; padding: 4px 10px; border-radius: 6px;
    background: {theme['surface_alt']}; border: 1px solid {theme['border']};
  }}
  .mode-pump {{ color: {theme['accent']}; border-color: {theme['accent']}; font-weight: 700; }}
  .mode-gen {{ color: {theme['success']}; border-color: {theme['success']}; font-weight: 700; }}
  .mode-warn {{ color: {theme['warning']}; border-color: {theme['warning']}; font-weight: 700; }}
  .mode-idle {{ color: {theme['text_muted']}; border-color: {theme['border']}; font-weight: 700; }}
  .kpi-strip {{
    display: grid; grid-template-columns: repeat(6, minmax(90px, 1fr));
    gap: 8px; margin-top: 10px;
  }}
  .kpi-box {{
    background: {theme['bg_secondary']}; border: 1px solid {theme['border']};
    border-radius: 8px; padding: 7px 10px;
  }}
  .kpi-lbl {{ font-size: 10px; text-transform: uppercase; color: {theme['text_muted']}; letter-spacing: 0.04em; }}
  .kpi-num {{ font-size: 13.5px; font-weight: 700; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
  @media (max-width: 780px) {{
    .kpi-strip {{ grid-template-columns: repeat(3, 1fr); }}
  }}
</style>
</head>
<body>
<div class="pid-shell">
  <div class="pid-toolbar">
    <button class="btn btn-primary" id="playBtn">▶ Play</button>
    <button class="btn" id="pauseBtn">⏸ Pause</button>
    <button class="btn" id="resetBtn">↺ Reset</button>
    <label style="font-size:12px;color:{theme['text_muted']};">Speed
      <select id="speedSel" class="btn" style="padding:3px 6px;">
        <option value="0.5">0.5x</option>
        <option value="1" selected>1x</option>
        <option value="2">2x</option>
        <option value="4">4x</option>
      </select>
    </label>
    <input type="range" id="scrubber" class="scrubber" min="0" max="1" value="0" />
    <span class="readout-pill" id="timeBadge">t = 0.0 s</span>
    <span class="readout-pill mode-idle" id="modeBadge">IDLE</span>
  </div>

  <svg id="pidSvg" viewBox="0 0 980 355" width="100%" height="355" style="display:block;">
    <defs>
      <linearGradient id="tankGlass" x1="0" x2="1" y1="0" y2="0">
        <stop offset="0%" stop-color="{theme['text']}" stop-opacity="0.06"/>
        <stop offset="50%" stop-color="{theme['text']}" stop-opacity="0.01"/>
        <stop offset="100%" stop-color="{theme['text']}" stop-opacity="0.08"/>
      </linearGradient>
      <marker id="arrBlue" markerWidth="7" markerHeight="7" refX="6" refY="3" orient="auto">
        <path d="M0,0 L0,6 L6,3 z" fill="{theme['accent']}" />
      </marker>
      <marker id="arrGreen" markerWidth="7" markerHeight="7" refX="6" refY="3" orient="auto">
        <path d="M0,0 L0,6 L6,3 z" fill="{theme['success']}" />
      </marker>
      <marker id="arrSolar" markerWidth="7" markerHeight="7" refX="6" refY="3" orient="auto">
        <path d="M0,0 L0,6 L6,3 z" fill="{theme['warning']}" />
      </marker>
    </defs>

    <!-- Background -->
    <rect x="0" y="0" width="980" height="355" rx="8" fill="{theme['bg_secondary']}" />

    <!-- 1. Solar PV Panel (Top Left) -->
    <g transform="translate(24, 22)">
      <rect x="0" y="0" width="145" height="72" rx="8" fill="{theme['surface']}" stroke="{theme['warning']}" stroke-width="2.2"/>
      <!-- PV cells grid -->
      <rect x="12" y="10" width="121" height="30" rx="3" fill="#1e3a8a" stroke="{theme['warning']}" stroke-width="1.2"/>
      <line x1="52" y1="10" x2="52" y2="40" stroke="{theme['warning']}" stroke-width="0.9" opacity="0.7"/>
      <line x1="92" y1="10" x2="92" y2="40" stroke="{theme['warning']}" stroke-width="0.9" opacity="0.7"/>
      <line x1="12" y1="25" x2="133" y2="25" stroke="{theme['warning']}" stroke-width="0.9" opacity="0.7"/>
      <text x="72" y="55" text-anchor="middle" fill="{theme['warning']}" font-size="11" font-weight="700">SOLAR PV ARRAY</text>
      <text id="solarTxt" x="72" y="67" text-anchor="middle" fill="{theme['text']}" font-size="11" font-family="monospace">800 W</text>
    </g>

    <!-- Wire: Solar PV -> Power Management Unit -->
    <polyline points="169,58 245,58" fill="none" stroke="{theme['pipe']}" stroke-width="5"/>
    <polyline id="wireSolar" points="169,58 245,58" fill="none" stroke="{theme['warning']}" stroke-width="3" stroke-dasharray="8 8" marker-end="url(#arrSolar)"/>

    <!-- 2. Electrical Power Management Unit (Top Center) -->
    <g transform="translate(250, 20)">
      <rect x="0" y="0" width="215" height="76" rx="8" fill="{theme['surface']}" stroke="{theme['accent']}" stroke-width="2.2"/>
      <text x="107" y="22" text-anchor="middle" fill="{theme['text']}" font-size="11.5" font-weight="700">POWER MANAGEMENT UNIT</text>
      <text x="107" y="39" text-anchor="middle" fill="{theme['text_muted']}" font-size="10">Surplus Detection &amp; Dispatch</text>
      <text id="pmuTxt" x="107" y="59" text-anchor="middle" fill="{theme['accent']}" font-size="11" font-family="monospace">MODE: IDLE</text>
    </g>

    <!-- Wire: PMU -> Pump Motor -->
    <polyline points="315,96 315,195 270,195" fill="none" stroke="{theme['pipe']}" stroke-width="4.5"/>
    <polyline id="wirePump" points="315,96 315,195 270,195" fill="none" stroke="{theme['warning']}" stroke-width="2.5" stroke-dasharray="7 7"/>

    <!-- Wire: PMU -> Electrical Load -->
    <polyline points="465,58 785,58" fill="none" stroke="{theme['pipe']}" stroke-width="5"/>
    <polyline id="wireLoad" points="465,58 785,58" fill="none" stroke="{theme['success']}" stroke-width="3" stroke-dasharray="8 8" marker-end="url(#arrGreen)"/>

    <!-- 9. Electrical Load (Top Right) -->
    <g transform="translate(790, 22)">
      <rect x="0" y="0" width="165" height="72" rx="8" fill="{theme['surface']}" stroke="{theme['success']}" stroke-width="2.2"/>
      <text x="82" y="24" text-anchor="middle" fill="{theme['success']}" font-size="11.5" font-weight="700">ELECTRICAL LOAD</text>
      <text id="loadTxt" x="82" y="44" text-anchor="middle" fill="{theme['text']}" font-size="12" font-weight="700" font-family="monospace">400 W</text>
      <text id="loadStatusTxt" x="82" y="61" text-anchor="middle" fill="{theme['text_muted']}" font-size="10">Served by Solar / Hydro</text>
    </g>

    <!-- 4. Lower Reservoir (Bottom Left) -->
    <g transform="translate(28, 225)">
      <text x="85" y="-8" text-anchor="middle" fill="{theme['text']}" font-size="12" font-weight="700">LOWER RESERVOIR</text>
      <rect x="0" y="0" width="170" height="108" rx="6" fill="url(#tankGlass)" stroke="{theme['tank_stroke']}" stroke-width="2.8"/>
      <rect id="hlWater" x="2" y="54" width="166" height="52" rx="3" fill="{theme['water_cool']}" fill-opacity="0.82"/>
      <text id="hlTxt" x="85" y="84" text-anchor="middle" fill="#ffffff" font-size="13" font-weight="700" font-family="monospace">1.000 m</text>
    </g>

    <!-- Pumping Pipe: Lower Reservoir -> Pump -> Upper Reservoir -->
    <polyline points="198,275 245,275 245,155 435,155" fill="none" stroke="{theme['pipe']}" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/>
    <polyline id="pipePumpActive" points="198,275 245,275 245,155 435,155" fill="none" stroke="{theme['accent']}" stroke-width="4" stroke-dasharray="10 10" stroke-linecap="round" stroke-linejoin="round"/>
    <text x="340" y="143" text-anchor="middle" fill="{theme['accent']}" font-size="10.5" font-weight="700">PUMPING PATH (↑)</text>

    <!-- 3. Pump Motor (P-101) -->
    <g id="pumpGroup" transform="translate(245, 200)">
      <circle cx="0" cy="0" r="22" fill="{theme['surface']}" stroke="{theme['accent']}" stroke-width="2.5"/>
      <g id="pumpRotor">
        <line x1="-12" y1="0" x2="12" y2="0" stroke="{theme['accent']}" stroke-width="2.5"/>
        <line x1="0" y1="-12" x2="0" y2="12" stroke="{theme['accent']}" stroke-width="2.5"/>
      </g>
      <text x="-30" y="2" text-anchor="end" fill="{theme['text']}" font-size="11" font-weight="700">PUMP</text>
      <text id="pumpCmdTxt" x="-30" y="16" text-anchor="end" fill="{theme['accent']}" font-size="10.5" font-family="monospace">0%</text>
    </g>

    <!-- 5. Upper Reservoir (Elevated Center-Right) -->
    <g transform="translate(435, 112)">
      <text x="95" y="-8" text-anchor="middle" fill="{theme['text']}" font-size="12.5" font-weight="700">UPPER RESERVOIR (Gravitational Storage)</text>
      <rect x="0" y="0" width="190" height="120" rx="6" fill="url(#tankGlass)" stroke="{theme['tank_stroke']}" stroke-width="2.8"/>
      <rect id="huWater" x="2" y="60" width="186" height="58" rx="3" fill="{theme['water_mid']}" fill-opacity="0.86"/>
      <line id="huSpLine" x1="0" y1="60" x2="190" y2="60" stroke="{theme['warning']}" stroke-width="2" stroke-dasharray="5 4"/>
      <text id="huSpTxt" x="195" y="63" fill="{theme['warning']}" font-size="10" font-family="monospace">SP</text>
      <text id="huTxt" x="95" y="88" text-anchor="middle" fill="#ffffff" font-size="13.5" font-weight="700" font-family="monospace">1.000 m</text>
      <text id="estoredTxt" x="95" y="106" text-anchor="middle" fill="#e0f2fe" font-size="10.5" font-family="monospace">0.0 Wh</text>
    </g>

    <!-- 6. Penstock Pipe: Upper Reservoir -> Turbine -> Lower Reservoir -->
    <polyline points="625,205 745,205 745,305 198,305" fill="none" stroke="{theme['pipe']}" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/>
    <polyline id="pipeTurbActive" points="625,205 745,205 745,305 198,305" fill="none" stroke="{theme['success']}" stroke-width="4" stroke-dasharray="10 10" stroke-linecap="round" stroke-linejoin="round"/>
    <text x="685" y="193" text-anchor="middle" fill="{theme['success']}" font-size="10.5" font-weight="700">PENSTOCK (↓)</text>
    <text x="470" y="324" text-anchor="middle" fill="{theme['success']}" font-size="10.5" font-weight="700">TURBINE RETURN TO LOWER RESERVOIR (←)</text>

    <!-- Turbine Gate Valve -->
    <g transform="translate(680, 205)">
      <polygon points="-10,-8 0,0 -10,8" fill="{theme['surface']}" stroke="{theme['success']}" stroke-width="1.8"/>
      <polygon points="10,-8 0,0 10,8" fill="{theme['surface']}" stroke="{theme['success']}" stroke-width="1.8"/>
      <text id="gateTxt" x="0" y="22" text-anchor="middle" fill="{theme['success']}" font-size="10" font-family="monospace">Gate 0%</text>
    </g>

    <!-- 7. Hydro Turbine -->
    <g transform="translate(745, 245)">
      <circle cx="0" cy="0" r="22" fill="{theme['surface']}" stroke="{theme['success']}" stroke-width="2.5"/>
      <g id="turbRotor">
        <line x1="-13" y1="0" x2="13" y2="0" stroke="{theme['success']}" stroke-width="2.5"/>
        <line x1="0" y1="-13" x2="0" y2="13" stroke="{theme['success']}" stroke-width="2.5"/>
        <line x1="-9" y1="-9" x2="9" y2="9" stroke="{theme['success']}" stroke-width="1.8"/>
      </g>
      <text x="30" y="-2" text-anchor="start" fill="{theme['text']}" font-size="11" font-weight="700">TURBINE</text>
      <text id="omegaTxt" x="30" y="13" text-anchor="start" fill="{theme['success']}" font-size="10.5" font-family="monospace">0.0 rad/s</text>
    </g>

    <!-- Mechanical Shaft: Turbine -> Generator -->
    <line x1="767" y1="245" x2="835" y2="245" stroke="{theme['text_muted']}" stroke-width="4" stroke-dasharray="4 2"/>

    <!-- 8. Electrical Generator -->
    <g transform="translate(835, 215)">
      <rect x="0" y="0" width="115" height="60" rx="8" fill="{theme['surface']}" stroke="{theme['success']}" stroke-width="2.2"/>
      <text x="57" y="23" text-anchor="middle" fill="{theme['text']}" font-size="11.5" font-weight="700">GENERATOR</text>
      <text id="pgenTxt" x="57" y="43" text-anchor="middle" fill="{theme['success']}" font-size="12" font-weight="700" font-family="monospace">0 W</text>
    </g>

    <!-- Wire: Generator -> Electrical Load -->
    <polyline points="892,215 892,94" fill="none" stroke="{theme['pipe']}" stroke-width="5"/>
    <polyline id="wireGenLoad" points="892,215 892,94" fill="none" stroke="{theme['success']}" stroke-width="3" stroke-dasharray="8 8" marker-end="url(#arrGreen)"/>
  </svg>

  <div class="kpi-strip">
    <div class="kpi-box"><div class="kpi-lbl">Solar Available</div><div class="kpi-num" id="kpiSolar">0 W</div></div>
    <div class="kpi-box"><div class="kpi-lbl">Load Demand</div><div class="kpi-num" id="kpiLoad">0 W</div></div>
    <div class="kpi-box"><div class="kpi-lbl">Pump / Gen Power</div><div class="kpi-num" id="kpiPwr">0 / 0 W</div></div>
    <div class="kpi-box"><div class="kpi-lbl">Upper Level (hu)</div><div class="kpi-num" id="kpiHu">1.000 m</div></div>
    <div class="kpi-box"><div class="kpi-lbl">Lower Level (hl)</div><div class="kpi-num" id="kpiHl">1.000 m</div></div>
    <div class="kpi-box"><div class="kpi-lbl">Stored Energy</div><div class="kpi-num" id="kpiEstored">0.0 Wh</div></div>
  </div>
</div>

<script>
(function() {{
  const D = {data_json};
  const N = D.t.length;
  let idx = 0;
  let playing = true;
  let speed = {float(speed)};
  let angP = 0, angT = 0;
  let dPump = 0, dTurb = 0, dSol = 0, dGen = 0;
  let lastTs = null, accum = 0;

  const el = (id) => document.getElementById(id);
  const scrubber = el("scrubber");
  scrubber.max = Math.max(0, N - 1);

  const speedSel = el("speedSel");
  speedSel.value = String(speed);
  speedSel.addEventListener("change", () => {{ speed = parseFloat(speedSel.value); }});

  el("playBtn").addEventListener("click", () => {{ playing = true; }});
  el("pauseBtn").addEventListener("click", () => {{ playing = false; }});
  el("resetBtn").addEventListener("click", () => {{ idx = 0; playing = true; renderFrame(0); }});
  scrubber.addEventListener("input", () => {{
    playing = false;
    idx = parseInt(scrubber.value, 10);
    renderFrame(idx);
  }});

  function renderFrame(i) {{
    const hu = D.h_u[i], hl = D.h_l[i];
    const huFrac = Math.max(0, Math.min(1, hu / D.Hu));
    const hlFrac = Math.max(0, Math.min(1, hl / D.Hl));

    const huH = 116;
    const yu = 2 + huH * (1 - huFrac);
    el("huWater").setAttribute("y", yu.toFixed(1));
    el("huWater").setAttribute("height", Math.max(2, huH * huFrac).toFixed(1));

    const spY = 2 + huH * (1 - Math.max(0, Math.min(1, D.hu_ref[i] / D.Hu)));
    el("huSpLine").setAttribute("y1", spY.toFixed(1));
    el("huSpLine").setAttribute("y2", spY.toFixed(1));
    el("huSpTxt").setAttribute("y", (spY + 3).toFixed(1));

    const hlH = 104;
    const yl = 2 + hlH * (1 - hlFrac);
    el("hlWater").setAttribute("y", yl.toFixed(1));
    el("hlWater").setAttribute("height", Math.max(2, hlH * hlFrac).toFixed(1));

    el("huTxt").textContent = hu.toFixed(3) + " m";
    el("hlTxt").textContent = hl.toFixed(3) + " m";
    el("estoredTxt").textContent = D.E_stored[i].toFixed(1) + " Wh";

    el("solarTxt").textContent = D.P_solar[i].toFixed(0) + " W";
    el("loadTxt").textContent = D.P_load[i].toFixed(0) + " W";
    el("pumpCmdTxt").textContent = Math.round(D.u_p[i] * 100) + "%";
    el("gateTxt").textContent = "Gate " + Math.round(D.a_t[i] * 100) + "%";
    el("omegaTxt").textContent = D.omega[i].toFixed(1) + " rad/s";
    el("pgenTxt").textContent = D.P_gen[i].toFixed(0) + " W";

    const modeStr = D.modes[i];
    el("pmuTxt").textContent = "MODE: " + modeStr;
    const mb = el("modeBadge");
    mb.textContent = modeStr;
    mb.className = "readout-pill " + (
      modeStr.includes("PUMPING") ? "mode-pump" :
      modeStr.includes("GENERATING") ? "mode-gen" :
      (modeStr.includes("LOW") || modeStr.includes("DEFICIT")) ? "mode-warn" : "mode-idle"
    );

    el("timeBadge").textContent = `t = ${{D.t[i].toFixed(1)}} s`;
    el("kpiSolar").textContent = D.P_solar[i].toFixed(0) + " W";
    el("kpiLoad").textContent = D.P_load[i].toFixed(0) + " W";
    el("kpiPwr").textContent = `${{D.P_pump[i].toFixed(0)}} / ${{D.P_gen[i].toFixed(0)}} W`;
    el("kpiHu").textContent = hu.toFixed(3) + " m";
    el("kpiHl").textContent = hl.toFixed(3) + " m";
    el("kpiEstored").textContent = D.E_stored[i].toFixed(1) + " Wh";
    scrubber.value = i;
  }}

  function tick(ts) {{
    if (lastTs === null) lastTs = ts;
    const dtMs = ts - lastTs;
    lastTs = ts;
    if (playing) {{
      accum += dtMs * speed;
      const stepMs = 45;
      while (accum >= stepMs) {{
        accum -= stepMs;
        idx = (idx + 1) % N;
      }}
      renderFrame(idx);
    }}
    const up = D.u_p[idx], at = D.a_t[idx], om = D.omega[idx];
    const pSol = D.P_solar[idx], pGen = D.P_gen[idx];

    angP = (angP + up * 10 * speed) % 360;
    angT = (angT + Math.min(18, om * 0.25) * speed) % 360;
    el("pumpRotor").setAttribute("transform", `rotate(${{angP.toFixed(1)}})`);
    el("turbRotor").setAttribute("transform", `rotate(${{angT.toFixed(1)}})`);

    dPump -= up * 1.8 * speed;
    dTurb -= at * 1.8 * speed;
    dSol -= (pSol > 10 ? 1.2 : 0.0) * speed;
    dGen -= (pGen > 10 ? 1.5 : 0.0) * speed;

    el("pipePumpActive").setAttribute("stroke-dashoffset", dPump.toFixed(1));
    el("pipePumpActive").setAttribute("opacity", up > 0.01 ? "1" : "0.18");
    el("wirePump").setAttribute("stroke-dashoffset", dPump.toFixed(1));
    el("wirePump").setAttribute("opacity", up > 0.01 ? "1" : "0.15");

    el("pipeTurbActive").setAttribute("stroke-dashoffset", dTurb.toFixed(1));
    el("pipeTurbActive").setAttribute("opacity", at > 0.01 ? "1" : "0.18");
    el("wireGenLoad").setAttribute("stroke-dashoffset", dGen.toFixed(1));
    el("wireGenLoad").setAttribute("opacity", pGen > 5 ? "1" : "0.15");

    el("wireSolar").setAttribute("stroke-dashoffset", dSol.toFixed(1));
    el("wireLoad").setAttribute("stroke-dashoffset", dSol.toFixed(1));

    requestAnimationFrame(tick);
  }}

  renderFrame(0);
  requestAnimationFrame(tick);
}})();
</script>
</body>
</html>
"""
    components.html(html, height=height, scrolling=False)


def render_block_diagram(stage: str, result: dict, theme: dict, mode: str = "LQR", sensor_mask=(True, True, True), height: int = 330):
    """Render an interactive SVG Control Block Diagram for the Solar-PHES system."""
    x_last = result["x"][-1]
    u_last = result["u"][-1]
    e_last = result["error"][-1]
    ctrb = result["ctrb_info"]
    obsv = result["obsv_info"]
    obs_err = float(np.linalg.norm(result["x"][-1] - result["xhat"][-1]))

    def box(x, y, w, h, title, sub, accent=theme["accent"]):
        return f"""
        <g class="blk">
          <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{theme['surface']}" stroke="{accent}" stroke-width="2"/>
          <text x="{x+w/2}" y="{y+22}" text-anchor="middle" fill="{theme['text']}" font-size="12" font-weight="700">{title}</text>
          <text x="{x+w/2}" y="{y+42}" text-anchor="middle" fill="{theme['text_muted']}" font-size="10.5" font-family="monospace">{sub}</text>
        </g>"""

    def arrow(x1, y1, x2, y2, label="", color=theme["text_muted"]):
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2 - 6
        return f"""
        <line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="2" marker-end="url(#arr)"/>
        <text x="{mx}" y="{my}" text-anchor="middle" fill="{color}" font-size="10" font-family="monospace">{label}</text>"""

    if stage == "nonlinear":
        title = "Stage 1 — Nonlinear Solar-PHES Plant & Hydraulic-Mechanical Coupling"
        body = (
            box(25, 45, 165, 65, "Actuators u(t)", f"u_p={u_last[0]:.2f}  a_t={u_last[1]:.2f}", theme["accent"])
            + box(25, 145, 165, 65, "Solar & Load d(t)", f"Ps={result['P_solar'][-1]:.0f}W Pl={result['P_load'][-1]:.0f}W", theme["warning"])
            + arrow(190, 77, 255, 110, "Pump / Gate")
            + arrow(190, 177, 255, 145, "Power Bal.")
            + box(255, 70, 265, 120, "Nonlinear PHES Dynamics", "Qp, Qt ~ sqrt(H_net), Jω̇=Tt-Tg-Bω", theme["accent_2"])
            + arrow(520, 130, 585, 130, "RK4")
            + box(585, 70, 185, 120, "Safety & Bounds", "hu,hl in [0.1,2.0]m, No Sim. P/G", theme["danger"] if result["interlock"][-1] else theme["success"])
            + arrow(770, 130, 825, 130, "x(t)")
            + box(825, 70, 145, 120, "States [hu,hl,ω]", f"{x_last[0]:.2f}m, {x_last[1]:.2f}m, {x_last[2]:.1f}", theme["accent"])
        )
    elif stage == "linearization":
        title = "Stage 2 — Jacobian Linearization, Controllability & Observability"
        ob_color = theme["success"] if obsv["is_observable"] else theme["danger"]
        ct_color = theme["success"] if ctrb["is_controllable"] else theme["danger"]
        s_txt = f"Sensors: hu={'ON' if sensor_mask[0] else 'OFF'} hl={'ON' if sensor_mask[1] else 'OFF'} ω={'ON' if sensor_mask[2] else 'OFF'}"
        body = (
            box(25, 95, 135, 65, "δu(t), δd(t)", "Pump, Gate, Solar/Load", theme["accent"])
            + arrow(160, 127, 220, 127, "B, E")
            + box(220, 75, 240, 105, "Linearized State-Space", "δẋ = A δx + B δu + E δd", theme["accent_2"])
            + arrow(460, 127, 520, 127, "δx")
            + box(520, 75, 200, 105, "Output Matrix C", s_txt, ob_color)
            + arrow(720, 127, 775, 127, "δy")
            + box(775, 45, 190, 68, "Controllability (Sub)", f"Rank {ctrb['rank']}/{ctrb['n']} ({'FULL' if ctrb['is_controllable'] else 'DEFICIENT'})", ct_color)
            + box(775, 140, 190, 68, "Observability O", f"Rank {obsv['rank']}/{obsv['n']} ({'FULL' if obsv['is_observable'] else 'UNOBS'})", ob_color)
        )
    elif stage == "controller":
        title = f"Stage 3 — Closed-Loop Energy & Storage Control Architecture ({mode})"
        ctrl_sub = "PID + Anti-Windup" if mode == "PID" else ("u = -K(x - r) + Ki∫e" if mode == "LQI" else "u = -K(x - r)")
        body = (
            box(20, 85, 135, 65, "Storage Target r(t)", f"hu_ref = {result['ref'][-1][0]:.2f} m", theme["warning"])
            + arrow(155, 117, 195, 117, "+")
            + f'<circle cx="212" cy="117" r="16" fill="{theme["surface"]}" stroke="{theme["accent"]}" stroke-width="2"/><text x="212" y="122" text-anchor="middle" fill="{theme["text"]}" font-size="14" font-weight="700">Σ</text>'
            + arrow(228, 117, 275, 117, f"e={e_last[0]:+.3f}")
            + box(275, 80, 200, 75, f"{mode} + Dispatch", ctrl_sub, theme["accent"])
            + arrow(475, 117, 525, 117, "u(t)")
            + box(525, 80, 210, 75, "PHES Plant + Bounds", f"up={u_last[0]:.2f} at={u_last[1]:.2f}", theme["accent_2"])
            + arrow(735, 117, 795, 117, "y(t)")
            + box(795, 80, 170, 75, "Measured States", f"hu={x_last[0]:.2f} hl={x_last[1]:.2f} ω={x_last[2]:.1f}", theme["success"])
            + f'<polyline points="880,155 880,225 212,225 212,135" fill="none" stroke="{theme["accent"]}" stroke-width="2" marker-end="url(#arr)"/>'
            + f'<text x="545" y="218" text-anchor="middle" fill="{theme["accent"]}" font-size="10.5" font-family="monospace">State / Level Feedback Loop</text>'
        )
    else:
        title = "Stage 4 — Luenberger Observer & Sensor-Fault State Estimation"
        ob_color = theme["success"] if obsv["is_observable"] else theme["danger"]
        body = (
            box(25, 50, 170, 65, "Plant + Sensor Mask", f"Obsv Rank: {obsv['rank']}/{obsv['n']}", ob_color)
            + arrow(195, 82, 260, 82, "y(t)")
            + f'<circle cx="277" cy="82" r="16" fill="{theme["surface"]}" stroke="{theme["accent"]}" stroke-width="2"/><text x="277" y="87" text-anchor="middle" fill="{theme["text"]}" font-size="14" font-weight="700">Σ</text>'
            + arrow(293, 82, 350, 82, "y - Cx̂")
            + box(350, 50, 145, 65, "Observer Gain L", "Place Poles(A',C')", theme["accent"])
            + arrow(495, 82, 555, 82, "L·innov")
            + box(555, 50, 220, 115, "State Estimator", "x̂̇ = Aδx̂ + Bδu + Eδd + L(y-Cx̂)", theme["accent_2"])
            + arrow(775, 107, 830, 107, "x̂(t)")
            + box(830, 55, 140, 105, "Estimated State", f"||x - x̂|| = {obs_err:.4f}", ob_color)
            + f'<polyline points="665,165 665,215 277,215 277,100" fill="none" stroke="{theme["warning"]}" stroke-width="2" stroke-dasharray="6 4" marker-end="url(#arr)"/>'
            + f'<text x="470" y="208" text-anchor="middle" fill="{theme["warning"]}" font-size="10.5" font-family="monospace">Output Prediction Feedback C·x̂</text>'
        )

    html = f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  body {{ margin: 0; padding: 0; background: transparent; font-family: Inter, -apple-system, sans-serif; }}
  .bd-wrap {{
    background: {theme['surface']};
    border: 1px solid {theme['border']};
    border-radius: 12px;
    padding: 10px 14px;
  }}
  .bd-title {{ font-size: 13px; font-weight: 700; color: {theme['text']}; margin-bottom: 6px; }}
</style>
</head>
<body>
<div class="bd-wrap">
  <div class="bd-title">{title}</div>
  <svg viewBox="0 0 990 250" width="100%" height="250" style="display:block;">
    <defs>
      <marker id="arr" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto" markerUnits="strokeWidth">
        <path d="M0,0 L0,6 L7,3 z" fill="{theme['text_muted']}" />
      </marker>
    </defs>
    <rect x="0" y="0" width="990" height="250" rx="8" fill="{theme['bg_secondary']}" />
    {body}
  </svg>
</div>
</body>
</html>
"""
    components.html(html, height=height, scrolling=False)
