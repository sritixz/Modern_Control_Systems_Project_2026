"""Interactive 60fps HTML5/SVG SCADA P&ID animation and stage-by-stage control block diagrams."""
import json
import numpy as np
import streamlit.components.v1 as components


def _downsample_trajectory(result, max_frames=240):
    t = result["t"]
    n = len(t)
    idx = np.unique(np.linspace(0, n - 1, min(n, max_frames), dtype=int))
    flows_lpm = result["flows"][idx] * 60000.0  # m3/s -> L/min
    return {
        "t": np.round(t[idx], 2).tolist(),
        "h1": np.round(result["x"][idx, 0], 4).tolist(),
        "h2": np.round(result["x"][idx, 1], 4).tolist(),
        "T2": np.round(result["x"][idx, 2], 2).tolist(),
        "h1_ref": np.round(result["ref"][idx, 0], 4).tolist(),
        "h2_ref": np.round(result["ref"][idx, 1], 4).tolist(),
        "T2_ref": np.round(result["ref"][idx, 2], 2).tolist(),
        "u1": np.round(result["u"][idx, 0], 3).tolist(),
        "u2": np.round(result["u"][idx, 1], 3).tolist(),
        "valve": np.round(result["u"][idx, 2], 3).tolist(),
        "heater": np.round(result["u"][idx, 3], 2).tolist(),
        "q1": np.round(flows_lpm[:, 0], 3).tolist(),
        "q12": np.round(flows_lpm[:, 1], 3).tolist(),
        "qv": np.round(flows_lpm[:, 2], 3).tolist(),
        "qd": np.round(flows_lpm[:, 3], 3).tolist(),
        "interlock": [bool(v) for v in result["interlock"][idx]],
        "H1": float(result["params"]["H1"]),
        "H2": float(result["params"]["H2"]),
        "heaterMax": float(result["params"]["heaterMax"]),
        "heaterMinLevel": float(result["params"]["heaterMinLevel"]),
    }


def render_animated_pid(result, theme: dict, speed: float = 1.0, height: int = 510):
    """Render a smooth JS/SVG SCADA P&ID animation synchronized to the simulation trajectory."""
    data_json = json.dumps(_downsample_trajectory(result))
    t_json = json.dumps(theme)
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
  .scrubber {{ flex: 1; min-width: 160px; accent-color: {theme['accent']}; cursor: pointer; }}
  .readout-pill {{
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 12px; padding: 4px 10px; border-radius: 6px;
    background: {theme['surface_alt']}; border: 1px solid {theme['border']};
  }}
  .kpi-strip {{
    display: grid; grid-template-columns: repeat(6, minmax(90px, 1fr));
    gap: 8px; margin-top: 10px;
  }}
  .kpi-box {{
    background: {theme['bg_secondary']}; border: 1px solid {theme['border']};
    border-radius: 8px; padding: 7px 10px;
  }}
  .kpi-lbl {{ font-size: 10px; text-transform: uppercase; color: {theme['text_muted']}; letter-spacing: 0.04em; }}
  .kpi-num {{ font-size: 14px; font-weight: 700; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
  .status-ok {{ color: {theme['success']}; }}
  .status-trip {{ color: {theme['danger']}; }}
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
    <span class="readout-pill status-ok" id="interlockBadge">HEATER INTERLOCK: OK</span>
  </div>

  <svg id="pidSvg" viewBox="0 0 980 315" width="100%" height="315" style="display:block;">
    <defs>
      <linearGradient id="tankGlass" x1="0" x2="1" y1="0" y2="0">
        <stop offset="0%" stop-color="{theme['text']}" stop-opacity="0.06"/>
        <stop offset="50%" stop-color="{theme['text']}" stop-opacity="0.01"/>
        <stop offset="100%" stop-color="{theme['text']}" stop-opacity="0.08"/>
      </linearGradient>
    </defs>

    <!-- Background Grid Dots -->
    <rect x="0" y="0" width="980" height="315" rx="8" fill="{theme['bg_secondary']}" />

    <!-- Reservoir -->
    <rect x="20" y="195" width="95" height="90" rx="6" fill="{theme['water_cool']}" fill-opacity="0.35" stroke="{theme['tank_stroke']}" stroke-width="2.5"/>
    <text x="67" y="185" text-anchor="middle" fill="{theme['text']}" font-size="12" font-weight="700">RESERVOIR</text>
    <text x="67" y="245" text-anchor="middle" fill="{theme['text']}" font-size="11">Supply Water</text>

    <!-- Pipe: Reservoir -> Pump 1 -> Tank 1 -->
    <polyline points="115,240 165,240 165,105 245,105" fill="none" stroke="{theme['pipe']}" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/>
    <polyline id="pipe1Active" points="115,240 165,240 165,105 245,105" fill="none" stroke="{theme['pipe_active']}" stroke-width="4" stroke-dasharray="10 10" stroke-linecap="round" stroke-linejoin="round"/>

    <!-- Pump 1 (P-101) -->
    <g id="pump1Group" transform="translate(165, 175)">
      <circle cx="0" cy="0" r="20" fill="{theme['surface']}" stroke="{theme['accent']}" stroke-width="2.5"/>
      <g id="pump1Rotor">
        <line x1="-11" y1="0" x2="11" y2="0" stroke="{theme['accent']}" stroke-width="2.5"/>
        <line x1="0" y1="-11" x2="0" y2="11" stroke="{theme['accent']}" stroke-width="2.5"/>
      </g>
      <text x="-28" y="4" text-anchor="end" fill="{theme['text']}" font-size="11" font-weight="700">P-101</text>
      <text id="p1Txt" x="-28" y="18" text-anchor="end" fill="{theme['accent']}" font-size="11" font-family="monospace">50%</text>
    </g>

    <!-- Tank 1 (T-101) -->
    <g transform="translate(245, 55)">
      <text x="70" y="-12" text-anchor="middle" fill="{theme['text']}" font-size="13" font-weight="700">TANK 1 (T-101 Buffer)</text>
      <rect x="0" y="0" width="140" height="215" rx="6" fill="url(#tankGlass)" stroke="{theme['tank_stroke']}" stroke-width="3"/>
      <rect id="t1Water" x="2" y="108" width="136" height="105" rx="3" fill="{theme['water_cool']}" fill-opacity="0.82"/>
      <line id="t1SpLine" x1="0" y1="108" x2="140" y2="108" stroke="{theme['warning']}" stroke-width="2" stroke-dasharray="5 4"/>
      <text id="t1SpTxt" x="145" y="111" fill="{theme['warning']}" font-size="10" font-family="monospace">SP</text>
      <text id="t1LvlTxt" x="70" y="165" text-anchor="middle" fill="#ffffff" font-size="14" font-weight="700" font-family="monospace">0.200 m</text>
      <!-- LT-101 tag -->
      <circle cx="70" cy="238" r="14" fill="{theme['surface']}" stroke="{theme['accent']}" stroke-width="1.8"/>
      <text x="70" y="242" text-anchor="middle" fill="{theme['text']}" font-size="9" font-weight="700">LT-1</text>
    </g>

    <!-- Pipe: Tank 1 -> Pump 2 -> Tank 2 -->
    <polyline points="385,235 470,235 470,105 555,105" fill="none" stroke="{theme['pipe']}" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/>
    <polyline id="pipe2Active" points="385,235 470,235 470,105 555,105" fill="none" stroke="{theme['pipe_active']}" stroke-width="4" stroke-dasharray="10 10" stroke-linecap="round" stroke-linejoin="round"/>

    <!-- Pump 2 (P-102) -->
    <g id="pump2Group" transform="translate(470, 175)">
      <circle cx="0" cy="0" r="20" fill="{theme['surface']}" stroke="{theme['accent_2']}" stroke-width="2.5"/>
      <g id="pump2Rotor">
        <line x1="-11" y1="0" x2="11" y2="0" stroke="{theme['accent_2']}" stroke-width="2.5"/>
        <line x1="0" y1="-11" x2="0" y2="11" stroke="{theme['accent_2']}" stroke-width="2.5"/>
      </g>
      <text x="-28" y="4" text-anchor="end" fill="{theme['text']}" font-size="11" font-weight="700">P-102</text>
      <text id="p2Txt" x="-28" y="18" text-anchor="end" fill="{theme['accent_2']}" font-size="11" font-family="monospace">50%</text>
    </g>

    <!-- Tank 2 (T-102 Heated Vessel) -->
    <g transform="translate(555, 55)">
      <text x="75" y="-12" text-anchor="middle" fill="{theme['text']}" font-size="13" font-weight="700">TANK 2 (T-102 Heated Vessel)</text>
      <rect x="0" y="0" width="150" height="215" rx="6" fill="url(#tankGlass)" stroke="{theme['tank_stroke']}" stroke-width="3"/>
      <rect id="t2Water" x="2" y="108" width="146" height="105" rx="3" fill="{theme['water_mid']}" fill-opacity="0.85"/>
      <!-- Immersion Heater Coil (E-101) -->
      <polyline id="heaterCoil" points="22,195 38,180 54,195 70,180 86,195 102,180 118,195" fill="none" stroke="{theme['warning']}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
      <line id="t2SpLine" x1="0" y1="108" x2="150" y2="108" stroke="{theme['warning']}" stroke-width="2" stroke-dasharray="5 4"/>
      <text id="t2LvlTxt" x="75" y="140" text-anchor="middle" fill="#ffffff" font-size="14" font-weight="700" font-family="monospace">0.200 m</text>
      <text id="t2TempTxt" x="75" y="160" text-anchor="middle" fill="#ffffff" font-size="13" font-weight="700" font-family="monospace">40.0 °C</text>
      <!-- LT-2 and TT-2 tags -->
      <circle cx="48" cy="238" r="14" fill="{theme['surface']}" stroke="{theme['accent_2']}" stroke-width="1.8"/>
      <text x="48" y="242" text-anchor="middle" fill="{theme['text']}" font-size="9" font-weight="700">LT-2</text>
      <circle cx="102" cy="238" r="14" fill="{theme['surface']}" stroke="{theme['warning']}" stroke-width="1.8"/>
      <text x="102" y="242" text-anchor="middle" fill="{theme['text']}" font-size="9" font-weight="700">TT-2</text>
    </g>

    <!-- Pipe: Tank 2 Controlled Outlet Valve CV-101 -->
    <polyline points="705,215 920,215" fill="none" stroke="{theme['pipe']}" stroke-width="10" stroke-linecap="round"/>
    <polyline id="pipeValveActive" points="705,215 920,215" fill="none" stroke="{theme['pipe_active']}" stroke-width="4" stroke-dasharray="10 10" stroke-linecap="round"/>
    <g transform="translate(800, 215)">
      <polygon points="-14,-11 0,0 -14,11" fill="{theme['surface']}" stroke="{theme['accent']}" stroke-width="2"/>
      <polygon points="14,-11 0,0 14,11" fill="{theme['surface']}" stroke="{theme['accent']}" stroke-width="2"/>
      <line x1="0" y1="0" x2="0" y2="-18" stroke="{theme['accent']}" stroke-width="2"/>
      <rect x="-12" y="-26" width="24" height="9" rx="2" fill="{theme['accent']}"/>
      <text x="0" y="-32" text-anchor="middle" fill="{theme['text']}" font-size="11" font-weight="700">CV-101</text>
      <text id="valveTxt" x="0" y="26" text-anchor="middle" fill="{theme['accent']}" font-size="11" font-family="monospace">25%</text>
    </g>
    <text x="926" y="219" fill="{theme['text']}" font-size="11" font-weight="600">OUTLET</text>

    <!-- Pipe: Independent Consumer Demand Withdrawal -->
    <polyline points="705,130 920,130" fill="none" stroke="{theme['pipe']}" stroke-width="8" stroke-linecap="round"/>
    <polyline id="pipeDemandActive" points="705,130 920,130" fill="none" stroke="{theme['warning']}" stroke-width="3.5" stroke-dasharray="8 8" stroke-linecap="round"/>
    <text x="810" y="116" text-anchor="middle" fill="{theme['warning']}" font-size="11" font-weight="700">CONSUMER DEMAND (qd)</text>
    <text id="qdTxt" x="810" y="149" text-anchor="middle" fill="{theme['warning']}" font-size="11" font-family="monospace">0.020 L/min</text>
  </svg>

  <div class="kpi-strip">
    <div class="kpi-box"><div class="kpi-lbl">Tank 1 Level (h1)</div><div class="kpi-num" id="kpiH1">0.200 m</div></div>
    <div class="kpi-box"><div class="kpi-lbl">Tank 2 Level (h2)</div><div class="kpi-num" id="kpiH2">0.200 m</div></div>
    <div class="kpi-box"><div class="kpi-lbl">Tank 2 Temp (T2)</div><div class="kpi-num" id="kpiT2">40.0 °C</div></div>
    <div class="kpi-box"><div class="kpi-lbl">Flow q1 / q12</div><div class="kpi-num" id="kpiQ">0.10 / 0.10 L/m</div></div>
    <div class="kpi-box"><div class="kpi-lbl">Heater Power (Ph)</div><div class="kpi-num" id="kpiPh">0.0 W</div></div>
    <div class="kpi-box"><div class="kpi-lbl">Demand / Valve</div><div class="kpi-num" id="kpiOut">0.02 / 0.08 L/m</div></div>
  </div>
</div>

<script>
(function() {{
  const D = {data_json};
  const N = D.t.length;
  let idx = 0;
  let playing = true;
  let speed = {float(speed)};
  let angle1 = 0, angle2 = 0;
  let dash1 = 0, dash2 = 0, dashV = 0, dashD = 0;
  let lastTs = null;
  let accum = 0;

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

  function tempToColor(T) {{
    // Smooth blue (15C) -> cyan (35C) -> amber (55C) -> red (80C)
    const x = Math.max(0, Math.min(1, (T - 15) / 65));
    let r, g, b;
    if (x < 0.4) {{
      const k = x / 0.4;
      r = Math.round(14 + k * (14 - 14));
      g = Math.round(116 + k * (165 - 116));
      b = Math.round(233 + k * (233 - 233));
    }} else if (x < 0.72) {{
      const k = (x - 0.4) / 0.32;
      r = Math.round(14 + k * (245 - 14));
      g = Math.round(165 + k * (158 - 165));
      b = Math.round(233 + k * (11 - 233));
    }} else {{
      const k = (x - 0.72) / 0.28;
      r = Math.round(245 + k * (239 - 245));
      g = Math.round(158 + k * (68 - 158));
      b = Math.round(11 + k * (68 - 11));
    }}
    return `rgb(${{r}},${{g}},${{b}})`;
  }}

  function renderFrame(i) {{
    const h1 = D.h1[i], h2 = D.h2[i], T2 = D.T2[i];
    const h1Frac = Math.max(0, Math.min(1, h1 / D.H1));
    const h2Frac = Math.max(0, Math.min(1, h2 / D.H2));
    const tankH = 211;

    const y1 = 2 + tankH * (1 - h1Frac);
    el("t1Water").setAttribute("y", y1.toFixed(1));
    el("t1Water").setAttribute("height", Math.max(2, tankH * h1Frac).toFixed(1));

    const sp1Y = 2 + tankH * (1 - Math.max(0, Math.min(1, D.h1_ref[i] / D.H1)));
    el("t1SpLine").setAttribute("y1", sp1Y.toFixed(1));
    el("t1SpLine").setAttribute("y2", sp1Y.toFixed(1));
    el("t1SpTxt").setAttribute("y", (sp1Y + 3).toFixed(1));

    const y2 = 2 + tankH * (1 - h2Frac);
    el("t2Water").setAttribute("y", y2.toFixed(1));
    el("t2Water").setAttribute("height", Math.max(2, tankH * h2Frac).toFixed(1));
    el("t2Water").setAttribute("fill", tempToColor(T2));

    const sp2Y = 2 + tankH * (1 - Math.max(0, Math.min(1, D.h2_ref[i] / D.H2)));
    el("t2SpLine").setAttribute("y1", sp2Y.toFixed(1));
    el("t2SpLine").setAttribute("y2", sp2Y.toFixed(1));

    el("t1LvlTxt").textContent = h1.toFixed(3) + " m";
    el("t2LvlTxt").textContent = h2.toFixed(3) + " m";
    el("t2TempTxt").textContent = T2.toFixed(1) + " °C";

    el("p1Txt").textContent = Math.round(D.u1[i] * 100) + "%";
    el("p2Txt").textContent = Math.round(D.u2[i] * 100) + "%";
    el("valveTxt").textContent = Math.round(D.valve[i] * 100) + "%";
    el("qdTxt").textContent = D.qd[i].toFixed(3) + " L/min";

    const heatRatio = Math.max(0, Math.min(1, D.heater[i] / Math.max(1, D.heaterMax)));
    el("heaterCoil").setAttribute("stroke", D.interlock[i] ? "{theme['danger']}" : (heatRatio > 0.05 ? "#fb923c" : "{theme['text_muted']}"));
    el("heaterCoil").setAttribute("stroke-width", (2.5 + 3.5 * heatRatio).toFixed(1));

    el("timeBadge").textContent = `t = ${{D.t[i].toFixed(1)}} s`;
    const ilBadge = el("interlockBadge");
    if (D.interlock[i]) {{
      ilBadge.textContent = "HEATER INTERLOCK: TRIPPED";
      ilBadge.className = "readout-pill status-trip";
    }} else {{
      ilBadge.textContent = "HEATER INTERLOCK: OK";
      ilBadge.className = "readout-pill status-ok";
    }}

    el("kpiH1").textContent = h1.toFixed(3) + " m";
    el("kpiH2").textContent = h2.toFixed(3) + " m";
    el("kpiT2").textContent = T2.toFixed(2) + " °C";
    el("kpiQ").textContent = `${{D.q1[i].toFixed(2)}} / ${{D.q12[i].toFixed(2)}} L/m`;
    el("kpiPh").textContent = D.heater[i].toFixed(1) + " W";
    el("kpiOut").textContent = `${{D.qd[i].toFixed(3)}} / ${{D.qv[i].toFixed(2)}} L/m`;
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

    // Smooth impeller & pipe flow animation even when paused on a non-zero flow
    const f1 = D.u1[idx], f2 = D.u2[idx], fv = D.qv[idx], fd = D.qd[idx];
    angle1 = (angle1 + f1 * 9 * speed) % 360;
    angle2 = (angle2 + f2 * 9 * speed) % 360;
    el("pump1Rotor").setAttribute("transform", `rotate(${{angle1.toFixed(1)}})`);
    el("pump2Rotor").setAttribute("transform", `rotate(${{angle2.toFixed(1)}})`);

    dash1 -= f1 * 1.4 * speed;
    dash2 -= f2 * 1.4 * speed;
    dashV -= Math.min(2.0, fv * 6.0) * speed;
    dashD -= Math.min(2.0, fd * 12.0) * speed;
    el("pipe1Active").setAttribute("stroke-dashoffset", dash1.toFixed(1));
    el("pipe2Active").setAttribute("stroke-dashoffset", dash2.toFixed(1));
    el("pipeValveActive").setAttribute("stroke-dashoffset", dashV.toFixed(1));
    el("pipeDemandActive").setAttribute("stroke-dashoffset", dashD.toFixed(1));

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


def render_block_diagram(stage: str, result: dict, theme: dict, mode: str = "PID", sensor_mask=(True, True, True), height: int = 330):
    """Render an interactive SVG Control Block Diagram for a specific stage of the case study."""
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
        title = "Stage 1 — Nonlinear Thermal-Hydraulic Plant & Physical Constraints"
        body = (
            box(25, 45, 165, 65, "Inputs u(t)", f"u1={u_last[0]:.2f} u2={u_last[1]:.2f} a={u_last[2]:.2f}", theme["accent"])
            + box(25, 145, 165, 65, "Disturbance & Heater", f"Ph={u_last[3]:.1f}W qd={result['qd'][-1]*6e4:.3f}L/m", theme["warning"])
            + arrow(190, 77, 255, 110, "Actuators")
            + arrow(190, 177, 255, 145, "Thermal/Load")
            + box(255, 70, 265, 120, "Nonlinear Plant Dynamics", "q12~sqrt(head), qv~sqrt(2gh2), rho(T2)", theme["accent_2"])
            + arrow(520, 130, 585, 130, "RK4")
            + box(585, 70, 185, 120, "Safety & Saturation", "0<=u<=1, h2>=0.03m Interlock", theme["danger"] if result["interlock"][-1] else theme["success"])
            + arrow(770, 130, 825, 130, "x(t)")
            + box(825, 70, 140, 120, "States [h1,h2,T2]", f"{x_last[0]:.3f}m, {x_last[1]:.3f}m, {x_last[2]:.1f}C", theme["accent"])
        )
    elif stage == "linearization":
        title = "Stage 2 — Jacobian Linearization, Controllability & Observability"
        ob_color = theme["success"] if obsv["is_observable"] else theme["danger"]
        ct_color = theme["success"] if ctrb["is_controllable"] else theme["danger"]
        s_txt = f"Sensors: h1={'ON' if sensor_mask[0] else 'OFF'} h2={'ON' if sensor_mask[1] else 'OFF'} T2={'ON' if sensor_mask[2] else 'OFF'}"
        body = (
            box(25, 95, 135, 65, "δu(t), δd(t)", "Input & Demand Dev.", theme["accent"])
            + arrow(160, 127, 220, 127, "B, E")
            + box(220, 75, 240, 105, "Linearized State-Space", "δẋ = A δx + B δu + E δd", theme["accent_2"])
            + arrow(460, 127, 520, 127, "δx")
            + box(520, 75, 200, 105, "Output Matrix C", s_txt, ob_color)
            + arrow(720, 127, 775, 127, "δy")
            + box(775, 45, 190, 68, "Controllability C", f"Rank {ctrb['rank']}/{ctrb['n']} ({'FULL' if ctrb['is_controllable'] else 'DEFICIENT'})", ct_color)
            + box(775, 140, 190, 68, "Observability O", f"Rank {obsv['rank']}/{obsv['n']} ({'FULL' if obsv['is_observable'] else 'UNOBS'})", ob_color)
        )
    elif stage == "controller":
        title = f"Stage 3 — Closed-Loop Control Architecture ({mode})"
        ctrl_sub = "3-Loop Decoupled PI/PID" if mode == "PID" else ("u = u_ss - K(x - r) + Ki∫e" if mode == "LQI" else "u = u_ss - K(x - r)")
        body = (
            box(20, 85, 130, 65, "Setpoints r(t)", f"SP: {result['ref'][-1][0]:.2f}, {result['ref'][-1][1]:.2f}, {result['ref'][-1][2]:.1f}", theme["warning"])
            + arrow(150, 117, 195, 117, "+")
            + f'<circle cx="212" cy="117" r="16" fill="{theme["surface"]}" stroke="{theme["accent"]}" stroke-width="2"/><text x="212" y="122" text-anchor="middle" fill="{theme["text"]}" font-size="14" font-weight="700">Σ</text>'
            + arrow(228, 117, 275, 117, f"e={e_last[1]:.3f}")
            + box(275, 80, 195, 75, f"{mode} Controller", ctrl_sub, theme["accent"])
            + arrow(470, 117, 525, 117, "u(t)")
            + box(525, 80, 210, 75, "Nonlinear Plant + Sat", f"P1={u_last[0]:.2f} P2={u_last[1]:.2f} Ph={u_last[3]:.0f}W", theme["accent_2"])
            + arrow(735, 117, 795, 117, "y(t)")
            + box(795, 80, 165, 75, "Measured Outputs", f"h1={x_last[0]:.3f} h2={x_last[1]:.3f} T2={x_last[2]:.1f}", theme["success"])
            + f'<polyline points="877,155 877,225 212,225 212,135" fill="none" stroke="{theme["accent"]}" stroke-width="2" marker-end="url(#arr)"/>'
            + f'<text x="545" y="218" text-anchor="middle" fill="{theme["accent"]}" font-size="10.5" font-family="monospace">State / Output Feedback Loop</text>'
        )
    else:  # observer
        title = "Stage 4 — Luenberger Observer & Fault-Tolerant Virtual Sensing"
        ob_color = theme["success"] if obsv["is_observable"] else theme["danger"]
        body = (
            box(25, 50, 170, 65, "Plant + Faulty Sensor", f"Obsv Rank: {obsv['rank']}/{obsv['n']}", ob_color)
            + arrow(195, 82, 260, 82, "y(t)")
            + f'<circle cx="277" cy="82" r="16" fill="{theme["surface"]}" stroke="{theme["accent"]}" stroke-width="2"/><text x="277" y="87" text-anchor="middle" fill="{theme["text"]}" font-size="14" font-weight="700">Σ</text>'
            + arrow(293, 82, 350, 82, "y - Cx̂")
            + box(350, 50, 145, 65, "Observer Gain L", "Place Poles(A',C')", theme["accent"])
            + arrow(495, 82, 555, 82, "L·innov")
            + box(555, 50, 220, 115, "State Estimator", "x̂̇ = Aδx̂ + Bδu + Eδd + L(y-Cx̂)", theme["accent_2"])
            + arrow(775, 107, 830, 107, "x̂(t)")
            + box(830, 55, 140, 105, "Virtual Estimate", f"||x - x̂|| = {obs_err:.4f}", ob_color)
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
  .bd-title {{
    font-size: 13px; font-weight: 700; color: {theme['text']};
    margin-bottom: 6px;
  }}
  .blk rect {{ transition: filter 0.15s ease; }}
  .blk:hover rect {{ filter: brightness(1.12); }}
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
