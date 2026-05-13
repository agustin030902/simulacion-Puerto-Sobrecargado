"""
Puerto Sobrecargado — Frontend Streamlit
========================================
Problema 2 · Simulación Basada en Eventos Discretos
3 muelles · 1 remolcador · Motor DES en src/

Arquitectura:
  src/          → motor DES puro (sin cambios)
  backend/      → capa API (snapshots + log + funciones para UI)
  app.py        → este frontend Streamlit
"""
import time

import streamlit as st # type: ignore
import plotly.graph_objects as go # type: ignore
import pandas as pd # type: ignore

from backend.harbor_api import (
    run_one_with_log,
    run_many,
    SHIP_LABELS,
    SHIP_COLORS,
    SHIP_EMOJI,
    _LOADING_PARAMS,
)

# ══════════════════════════════════════════════════════════════════════════════
#  Configuración de página
# ══════════════════════════════════════════════════════════════════════════════
st.set_page_config(
    page_title="Puerto Sobrecargado · DES",
    page_icon="⚓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS ────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* ── global ── */
.stApp                          { background:#0d1b2a; color:#e8f4f8; }
.block-container                { padding-top:1rem; }

/* ── sidebar ── */
section[data-testid="stSidebar"]     { background:#0b1929; }
section[data-testid="stSidebar"] *   { color:#b8d8f0 !important; }
section[data-testid="stSidebar"] hr  { border-color:#1e3a5c; }

/* ── métrica ── */
div[data-testid="metric-container"] {
    background:#112233; border:1px solid #1e4d7a;
    border-radius:10px; padding:12px 16px;
}
div[data-testid="metric-container"] label
    { color:#6ea8cc !important; font-size:.78rem; }
div[data-testid="metric-container"] [data-testid="stMetricValue"]
    { color:#f0f8ff !important; font-size:1.45rem; font-weight:700; }
div[data-testid="metric-container"] [data-testid="stMetricDelta"]
    { color:#06d6a0 !important; font-size:.85rem; }

/* ── tabs ── */
button[data-baseweb="tab"]          { color:#7ab8d9 !important; }
button[data-baseweb="tab"][aria-selected="true"]
    { color:#fff !important; border-bottom:2px solid #4a9eca !important; }

/* ── títulos ── */
h1,h2,h3 { color:#4a9eca !important; }

/* ── separadores ── */
hr { border-color:#1e3a5c !important; }

/* ── botones ── */
div.stButton>button {
    background:#1a5c9e; color:#fff; border:none;
    border-radius:8px; padding:.45rem 1.4rem; font-weight:600;
}
div.stButton>button:hover { background:#2a7cc8; }

/* ── dataframe ── */
[data-testid="stDataFrame"] { border-radius:8px; overflow:hidden; }

/* ── helpers propios ── */
.card {
    background:#112233; border:1.5px solid #1e4d7a;
    border-radius:12px; padding:16px; margin-bottom:8px;
}
.card-green  { border-color:#06d6a0 !important; background:#081c14 !important; }
.card-yellow { border-color:#ffd166 !important; background:#1a1400 !important; }
.pill {
    display:inline-block; border-radius:20px; padding:2px 10px;
    font-size:.78rem; font-weight:700; color:#fff; margin:2px;
}
.event-row {
    border-left:3px solid #2e6fad; padding:5px 10px;
    margin-bottom:4px; background:#0a1929; border-radius:0 6px 6px 0;
    font-size:.82rem; color:#c8dff0;
}
</style>
""", unsafe_allow_html=True)

# ══════════════════════════════════════════════════════════════════════════════
#  Paleta Plotly
# ══════════════════════════════════════════════════════════════════════════════
BG, PAPER, GRID, TXT = "#0d1b2a", "#0f2236", "#1e3a5c", "#c8dff0"
PL = dict(
    paper_bgcolor=PAPER, plot_bgcolor=BG,
    font=dict(color=TXT, size=11),
    xaxis=dict(gridcolor=GRID, zerolinecolor=GRID),
    yaxis=dict(gridcolor=GRID, zerolinecolor=GRID),
    margin=dict(l=55, r=20, t=45, b=42),
)

# ══════════════════════════════════════════════════════════════════════════════
#  Helpers HTML
# ══════════════════════════════════════════════════════════════════════════════
def pill(ship: dict) -> str:
    c = SHIP_COLORS.get(ship["size"], "#888")
    e = SHIP_EMOJI.get(ship["size"], "⚓")
    l = SHIP_LABELS.get(ship["size"], ship["size"])
    return f'<span class="pill" style="background:{c}">{e} #{ship["id"]} {l}</span>'

def dock_card(info, idx: int, t: float) -> str:
    if info is None:
        return (f'<div class="card" style="text-align:center">'
                f'<span style="color:#6ea8cc;font-size:.8rem">Muelle {idx+1}</span><br>'
                f'<span style="color:#06d6a0;font-size:1rem;font-weight:700">LIBRE ✓</span>'
                f'</div>')
    c   = SHIP_COLORS.get(info["size"], "#888")
    lbl = SHIP_LABELS.get(info["size"], info["size"])
    mu  = _LOADING_PARAMS[info["size"]]["mu"]
    elapsed = max(t - (info["loading_start"] or t), 0)
    pct = min(elapsed / mu * 100, 100)
    return (
        f'<div class="card card-green" style="text-align:center">'
        f'<span style="color:#6ea8cc;font-size:.78rem">Muelle {idx+1}</span><br>'
        f'<span style="color:{c};font-size:1.05rem;font-weight:700">'
        f'{SHIP_EMOJI.get(info["size"],"⚓")} #{info["id"]} — {lbl}</span><br>'
        f'<div style="background:#0d1b2a;border-radius:4px;height:7px;margin:6px 0">'
        f'<div style="width:{pct:.0f}%;background:#06d6a0;height:7px;border-radius:4px"></div></div>'
        f'<span style="font-size:.7rem;color:#aaa">Carga: {pct:.0f}%</span>'
        f'</div>'
    )

def tug_card(busy: bool, loc: str) -> str:
    status = "🔴 OCUPADO" if busy else "🟢 LIBRE"
    where  = "en Puerto"  if loc == "port" else "en Muelles"
    col    = "#ef5350" if busy else "#06d6a0"
    return (
        f'<div class="card" style="text-align:center">'
        f'<div style="font-size:2rem">🚤</div>'
        f'<div style="color:{col};font-weight:700;font-size:1rem">{status}</div>'
        f'<div style="color:#aaa;font-size:.82rem">{where}</div>'
        f'</div>'
    )

def kpi_card(value: str, label: str, sub: str = "", color: str = "#06d6a0") -> str:
    return (
        f'<div class="card card-green" style="text-align:center;padding:20px 10px">'
        f'<div style="color:#6ea8cc;font-size:.82rem;margin-bottom:4px">{label}</div>'
        f'<div style="color:{color};font-size:2.2rem;font-weight:800;line-height:1.1">{value}</div>'
        f'{"<div style=color:#ffd166;font-size:1rem;margin-top:4px>" + sub + "</div>" if sub else ""}'
        f'</div>'
    )

# ══════════════════════════════════════════════════════════════════════════════
#  Gráficas Plotly
# ══════════════════════════════════════════════════════════════════════════════
def fig_wait_hist(waits: list) -> go.Figure:
    if not waits:
        return go.Figure()
    mu = sum(waits) / len(waits)
    fig = go.Figure(go.Histogram(
        x=waits, nbinsx=30, name="Esperas",
        marker_color="#4a9eca", opacity=.82,
    ))
    fig.add_vline(x=mu, line_dash="dash", line_color="#ffd166",
                  annotation_text=f"Media = {mu:.3f} h",
                  annotation_font_color="#ffd166", annotation_position="top right")
    fig.update_layout(**PL,
        title="Distribución de espera antes del muelle (una réplica)",
        xaxis_title="Horas de espera", yaxis_title="Frecuencia")
    return fig

def fig_sojourn_hist(soj: list) -> go.Figure:
    if not soj:
        return go.Figure()
    mu = sum(soj) / len(soj)
    fig = go.Figure(go.Histogram(
        x=soj, nbinsx=30, marker_color="#81c784", opacity=.82, name="Sojourn"))
    fig.add_vline(x=mu, line_dash="dash", line_color="#ffd166",
                  annotation_text=f"Media = {mu:.3f} h",
                  annotation_font_color="#ffd166", annotation_position="top right")
    fig.update_layout(**PL,
        title="Tiempo total en sistema (sojourn)",
        xaxis_title="Horas", yaxis_title="Frecuencia")
    return fig

def fig_queue_timeline(snaps: list) -> go.Figure:
    t  = [s["time"]             for s in snaps]
    pq = [len(s["port_queue"])  for s in snaps]
    lq = [len(s["leave_queue"]) for s in snaps]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=t, y=pq, mode="lines", name="Cola entrada",
        fill="tozeroy", line=dict(color="#4a9eca", width=1.5),
        fillcolor="rgba(74,158,202,.18)"))
    fig.add_trace(go.Scatter(x=t, y=lq, mode="lines", name="Cola salida",
        fill="tozeroy", line=dict(color="#ffd166", width=1.5),
        fillcolor="rgba(255,209,102,.14)"))
    fig.update_layout(**PL,
        title="Tamaño de colas a lo largo del tiempo",
        xaxis_title="Tiempo (h)", yaxis_title="Barcos en cola",
        legend=dict(bgcolor=PAPER, bordercolor=GRID))
    return fig

def fig_dock_occ(snaps: list) -> go.Figure:
    t = [s["time"] for s in snaps]
    colors = ["#4a9eca", "#06d6a0", "#ffd166"]
    fig = go.Figure()
    for di in range(3):
        occ = [1 if s["docks"][di] else 0 for s in snaps]
        fig.add_trace(go.Scatter(
            x=t, y=[v + di * 1.6 for v in occ],
            mode="lines", name=f"Muelle {di+1}",
            line=dict(color=colors[di], width=2),
        ))
    fig.update_layout(**PL,
        title="Ocupación de muelles (1 = ocupado, 0 = libre)",
        xaxis_title="Tiempo (h)", yaxis_title="Estado (desplazado por muelle)",
        legend=dict(bgcolor=PAPER, bordercolor=GRID))
    return fig

def fig_avg_wait_live(snaps: list) -> go.Figure:
    t  = [s["time"]      for s in snaps]
    aw = [s["avg_wait_h"] for s in snaps]
    fig = go.Figure(go.Scatter(
        x=t, y=aw, mode="lines", line=dict(color="#06d6a0", width=2),
        fill="tozeroy", fillcolor="rgba(6,214,160,.12)", name="Espera media"))
    fig.update_layout(**PL,
        title="Espera media acumulada en el tiempo",
        xaxis_title="Tiempo (h)", yaxis_title="Espera media (h)")
    return fig

def fig_multi_bars(multi: dict) -> go.Figure:
    df    = pd.DataFrame(multi["runs"])
    runs  = df["Réplica"].tolist()
    waits = df["Espera media (h)"].tolist()
    gm    = multi["grand_mean_h"]
    mg    = multi["ci_margin_h"]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=runs, y=waits, name="Espera media",
        marker_color="#4a9eca", opacity=.85))
    fig.add_hline(y=gm, line_dash="dash", line_color="#ffd166",
        annotation_text=f"Media={gm:.3f}h", annotation_font_color="#ffd166")
    fig.add_hrect(y0=gm-mg, y1=gm+mg, fillcolor="rgba(255,209,102,.10)",
        line_width=0, annotation_text="IC 95%",
        annotation_font_color="#ffd166")
    fig.update_layout(**PL,
        title="Espera media por réplica con IC 95%",
        xaxis_title="Réplica", yaxis_title="Espera media (h)",
        legend=dict(bgcolor=PAPER, bordercolor=GRID))
    return fig

def fig_convergence(multi: dict) -> go.Figure:
    waits = [r["Espera media (h)"] for r in multi["runs"]]
    cum   = [sum(waits[:i+1])/(i+1) for i in range(len(waits))]
    runs  = list(range(1, len(waits)+1))
    fig = go.Figure(go.Scatter(
        x=runs, y=cum, mode="lines+markers",
        line=dict(color="#06d6a0", width=2), marker=dict(size=6)))
    fig.add_hline(y=multi["grand_mean_h"], line_dash="dot", line_color="#ffd166",
        annotation_text="Media final", annotation_font_color="#ffd166")
    fig.update_layout(**PL,
        title="Convergencia de la media (réplicas acumuladas)",
        xaxis_title="# Réplicas", yaxis_title="Media acumulada (h)")
    return fig

def fig_port_diagram(snap: dict) -> go.Figure:
    """Diagrama de planta del puerto para un snapshot dado."""
    fig = go.Figure()
    fig.update_layout(
        paper_bgcolor=PAPER, plot_bgcolor=BG,
        xaxis=dict(range=[0, 10], showgrid=False, zeroline=False,
                   showticklabels=False),
        yaxis=dict(range=[0, 8], showgrid=False, zeroline=False,
                   showticklabels=False, scaleanchor="x"),
        margin=dict(l=5, r=5, t=5, b=5),
        height=340, showlegend=False,
    )

    # ── zona mar ─────────────────────────────────────────────────────────────
    fig.add_shape(type="rect", x0=0, y0=0, x1=10, y1=8,
                  fillcolor="#0a1929", line_color="#1e3a5c", line_width=1)

    # ── puerto (izquierda) ────────────────────────────────────────────────────
    fig.add_shape(type="rect", x0=.2, y0=.4, x1=2.8, y1=7.6,
                  fillcolor="#112233", line_color="#4a9eca", line_width=1.5,
                  layer="below")
    fig.add_annotation(x=1.5, y=7.85, text="<b>PUERTO</b>",
                       font=dict(color="#4a9eca", size=11), showarrow=False)

    # barcos en cola entrada
    pq = snap["port_queue"]
    fig.add_annotation(x=1.5, y=7.35,
                       text=f"Cola: {len(pq)} barco{'s' if len(pq)!=1 else ''}",
                       font=dict(color="#7ab8d9", size=9), showarrow=False)
    for i, sh in enumerate(pq[:5]):
        cy = 6.7 - i * 1.1
        c  = SHIP_COLORS.get(sh["size"], "#888")
        fig.add_shape(type="circle", x0=1.05, y0=cy-.38,
                      x1=1.95, y1=cy+.38, fillcolor=c,
                      line_color="white", line_width=1)
        fig.add_annotation(x=1.5, y=cy,
                           text=f"#{sh['id']}", font=dict(color="white", size=8),
                           showarrow=False)
    if len(pq) > 5:
        fig.add_annotation(x=1.5, y=.9,
                           text=f"+{len(pq)-5} más",
                           font=dict(color="#aaa", size=8), showarrow=False)

    # ── muelles (centro-derecha) ──────────────────────────────────────────────
    dock_xs = [4.2, 6.0, 7.8]
    dock_ys = [1.0, 3.5, 6.0]
    for di, (dx, dy) in enumerate(zip(dock_xs, dock_ys)):
        info  = snap["docks"][di]
        color = "#0a2e22" if info else "#0f1e30"
        bord  = "#06d6a0" if info else "#1e4d7a"
        fig.add_shape(type="rect", x0=dx-.9, y0=dy-.9, x1=dx+.9, y1=dy+.9,
                      fillcolor=color, line_color=bord, line_width=1.8)
        fig.add_annotation(x=dx, y=dy+1.05, text=f"<b>M{di+1}</b>",
                           font=dict(color="#7ab8d9", size=10), showarrow=False)
        if info:
            sc = SHIP_COLORS.get(info["size"], "#888")
            fig.add_shape(type="rect", x0=dx-.65, y0=dy-.65,
                          x1=dx+.65, y1=dy+.65,
                          fillcolor=sc, line_color="white", line_width=1)
            lbl = SHIP_LABELS.get(info["size"], info["size"])
            fig.add_annotation(x=dx, y=dy,
                               text=f"#{info['id']}<br>{lbl}",
                               font=dict(color="white", size=8),
                               showarrow=False, align="center")
        else:
            fig.add_annotation(x=dx, y=dy, text="LIBRE",
                               font=dict(color="#06d6a0", size=9),
                               showarrow=False)

    # ── remolcador ────────────────────────────────────────────────────────────
    tx = 1.5 if snap["tug_loc"] == "port" else 3.3
    ty = 0.6
    tc = "#ffd166"
    fig.add_shape(type="circle", x0=tx-.45, y0=ty-.45,
                  x1=tx+.45, y1=ty+.45, fillcolor="#1a3a5c",
                  line_color=tc, line_width=2)
    fig.add_annotation(x=tx, y=ty, text="🚤",
                       font=dict(size=14), showarrow=False)
    status = "OCUP." if snap["tug_busy"] else "LIBRE"
    fig.add_annotation(x=tx, y=ty-.7, text=status,
                       font=dict(color=tc, size=8), showarrow=False)

    # ── cola salida (extremo derecho) ─────────────────────────────────────────
    lq = snap["leave_queue"]
    fig.add_annotation(x=9.4, y=7.85, text="<b>Cola salida</b>",
                       font=dict(color="#ffd166", size=10), showarrow=False)
    for i, sh in enumerate(lq[:5]):
        cy = 7.2 - i * 1.15
        c  = SHIP_COLORS.get(sh["size"], "#888")
        fig.add_shape(type="circle", x0=8.95, y0=cy-.32,
                      x1=9.85, y1=cy+.32, fillcolor=c,
                      line_color="#ffd166", line_width=1)
        fig.add_annotation(x=9.4, y=cy, text=f"#{sh['id']}",
                           font=dict(color="white", size=7), showarrow=False)

    return fig


# ══════════════════════════════════════════════════════════════════════════════
#  Sidebar
# ══════════════════════════════════════════════════════════════════════════════
with st.sidebar:
    st.title("⚓ Puerto Sobrecargado")
    st.caption("Simulación de Eventos Discretos · Problema 2")
    st.markdown("---")

    st.subheader("Parámetros")
    sim_time = st.slider("Tiempo de simulación (h)", 200, 20000, 5000, 100,
                         help="Horizonte temporal de la simulación en horas.")
    seed     = st.number_input("Semilla aleatoria", 0, value=42, step=1)

    st.markdown("---")
    st.subheader("Múltiples réplicas")
    n_runs    = st.slider("Número de réplicas", 2, 60, 15)
    base_seed = st.number_input("Semilla base", 0, value=100, step=1)

    st.markdown("---")
    st.subheader("Animación")
    max_frames = st.slider("Frames a mostrar", 40, 600, 200, 20)
    anim_fps   = st.slider("Velocidad (eventos/seg)", 1, 20, 6)

    st.markdown("---")
    st.markdown("**Parámetros del problema (fijos)**")
    st.markdown("""
    | | |
    |---|---|
    | Muelles | **3** |
    | Remolcador | **1** |
    | Llegadas | Exp(μ=8h) |
    | Remolque→muelle | Exp(μ=2h) |
    | Remolque→puerto | Exp(μ=1h) |
    | Viaje vacío | Exp(μ=15min) |
    | Carga Pequeño | N(9h,σ²=1) |
    | Carga Mediano | N(12h,σ²=2) |
    | Carga Grande | N(18h,σ²=3) |
    """)
    st.markdown("---")

    col_a, col_b = st.columns(2)
    run_btn   = col_a.button("▶ Simular",  use_container_width=True)
    multi_btn = col_b.button("📊 Réplicas", use_container_width=True)


# ══════════════════════════════════════════════════════════════════════════════
#  Estado de sesión
# ══════════════════════════════════════════════════════════════════════════════
for key in ("result", "multi"):
    if key not in st.session_state:
        st.session_state[key] = None


# ══════════════════════════════════════════════════════════════════════════════
#  Ejecutar simulaciones
# ══════════════════════════════════════════════════════════════════════════════
if run_btn:
    with st.spinner("Ejecutando simulación…"):
        st.session_state.result = run_one_with_log(
            sim_time=float(sim_time), seed=int(seed),
            max_snaps=max(max_frames, 600),
        )

if multi_btn:
    with st.spinner(f"Ejecutando {n_runs} réplicas…"):
        st.session_state.multi = run_many(
            n_runs=int(n_runs), sim_time=float(sim_time),
            base_seed=int(base_seed),
        )


# ══════════════════════════════════════════════════════════════════════════════
#  Encabezado
# ══════════════════════════════════════════════════════════════════════════════
st.title("⚓ Puerto Sobrecargado — Simulación DES")
st.caption("Problema 2 · 3 muelles · 1 remolcador · Variables aleatorias propias")

tab_res, tab_anim, tab_multi, tab_model = st.tabs([
    "📊 Resultados",
    "🎬 Simulación Dinámica",
    "🔁 Múltiples Réplicas",
    "📖 Modelo DES",
])


# ══════════════════════════════════════════════════════════════════════════════
#  TAB 1 — Resultados
# ══════════════════════════════════════════════════════════════════════════════
with tab_res:
    if st.session_state.result is None:
        st.info("Pulsa **▶ Simular** en el panel izquierdo para comenzar.")
        st.stop()

    res = st.session_state.result
    s   = res["summary"]
    snaps = res["snapshots"]

    # ── KPI principal ─────────────────────────────────────────────────────────
    avg_h   = s["avg_wait_before_dock_h"]
    avg_min = s["avg_wait_before_dock_min"]

    st.markdown(f"""
    <div class="card card-green" style="text-align:center;padding:28px 20px;margin-bottom:20px">
      <div style="color:#6ea8cc;font-size:.95rem;letter-spacing:.05em;margin-bottom:6px">
        🎯 TIEMPO PROMEDIO DE ESPERA EN LOS MUELLES
      </div>
      <div style="color:#06d6a0;font-size:3rem;font-weight:800;line-height:1.1">
        {avg_h:.4f} h
      </div>
      <div style="color:#ffd166;font-size:1.4rem;font-weight:600;margin-top:4px">
        = {avg_min:.2f} minutos
      </div>
      <div style="color:#7ab8d9;font-size:.82rem;margin-top:8px">
        Semilla: {res['seed']} &nbsp;·&nbsp; Tiempo simulado: {res['sim_time']:,.0f} h
      </div>
    </div>
    """, unsafe_allow_html=True)

    # ── Métricas secundarias ──────────────────────────────────────────────────
    st.subheader("Métricas de la simulación")
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Barcos llegados",   f"{s['total_ships_arrived']:,}")
    c2.metric("Barcos atendidos",  f"{s['ships_fully_served']:,}")
    c3.metric("Espera máxima",     f"{s['max_wait_before_dock_h']:.3f} h",
              f"{s['max_wait_before_dock_min']:.1f} min")
    c4.metric("Desv. estándar",    f"{s['std_wait_before_dock_h']:.3f} h")
    c5.metric("Percentil 90",      f"{s['p90_wait_before_dock_h']:.3f} h")
    c6.metric("Post-carga media",  f"{s['avg_wait_after_loading_h']:.3f} h")

    st.markdown("---")

    # ── Espera promedio POR MUELLE ────────────────────────────────────────────
    st.subheader("⚓ Tiempo promedio de espera por muelle")
    per_dock = s["per_dock"]
    dock_colors = ["#4a9eca", "#06d6a0", "#ffd166"]

    # Tarjetas por muelle
    dcols = st.columns(3)
    for di in range(3):
        dock_data = per_dock[di]
        c  = dock_colors[di]
        dcols[di].markdown(f"""
        <div class="card" style="border-color:{c};text-align:center;padding:18px 10px">
          <div style="color:{c};font-size:.85rem;font-weight:700;margin-bottom:8px">
            ⚓ MUELLE {di+1}
          </div>
          <div style="color:#f0f8ff;font-size:1.9rem;font-weight:800;line-height:1">
            {dock_data['avg_h']:.4f} h
          </div>
          <div style="color:#ffd166;font-size:1rem;font-weight:600;margin:4px 0">
            = {dock_data['avg_min']:.2f} min
          </div>
          <hr style="border-color:#1e3a5c;margin:10px 0">
          <table style="width:100%;font-size:.78rem;color:#b8d8f0;border-collapse:collapse">
            <tr><td>Barcos atendidos</td>
                <td style="text-align:right;font-weight:700;color:#f0f8ff">{dock_data['ships']}</td></tr>
            <tr><td>Espera máxima</td>
                <td style="text-align:right;font-weight:700">{dock_data['max_h']:.3f} h</td></tr>
            <tr><td>Espera mínima</td>
                <td style="text-align:right;font-weight:700">{dock_data['min_h']:.3f} h</td></tr>
            <tr><td>Desv. estándar</td>
                <td style="text-align:right;font-weight:700">{dock_data['std_h']:.3f} h</td></tr>
            <tr><td>Percentil 90</td>
                <td style="text-align:right;font-weight:700">{dock_data['p90_h']:.3f} h</td></tr>
          </table>
        </div>
        """, unsafe_allow_html=True)

    # Gráfica comparativa de los 3 muelles
    fig_docks_cmp = go.Figure()
    for di in range(3):
        dock_data = per_dock[di]
        fig_docks_cmp.add_trace(go.Bar(
            name=f"Muelle {di+1}",
            x=[f"Muelle {di+1}"],
            y=[dock_data["avg_h"]],
            error_y=dict(type="data", array=[dock_data["std_h"]], visible=True,
                         color=dock_colors[di]),
            marker_color=dock_colors[di],
            opacity=0.87,
            text=[f"{dock_data['avg_h']:.3f}h<br>({dock_data['avg_min']:.1f}min)"],
            textposition="outside",
            textfont=dict(color="#f0f8ff", size=11),
        ))
    # línea del promedio global
    fig_docks_cmp.add_hline(
        y=s["avg_wait_before_dock_h"],
        line_dash="dash", line_color="#ffffff", line_width=1.5,
        annotation_text=f"Promedio global = {s['avg_wait_before_dock_h']:.3f}h",
        annotation_font_color="#ffffff",
        annotation_position="top right",
    )
    fig_docks_cmp.update_layout(
        **PL,
        title="Espera media por muelle (con desviación estándar)",
        yaxis_title="Espera media (h)",
        xaxis_title="Muelle",
        showlegend=False,
        bargap=0.4,
    )

    # Histogramas superpuestos por muelle
    fig_docks_hist = go.Figure()
    for di in range(3):
        raw = per_dock[di]["raw"]
        if raw:
            fig_docks_hist.add_trace(go.Histogram(
                x=raw, name=f"Muelle {di+1}",
                marker_color=dock_colors[di],
                opacity=0.65, nbinsx=20,
            ))
    fig_docks_hist.update_layout(
        **PL,
        barmode="overlay",
        title="Distribución de esperas por muelle (superpuesto)",
        xaxis_title="Horas de espera",
        yaxis_title="Frecuencia",
        legend=dict(bgcolor=PAPER, bordercolor=GRID),
    )

    col_dc1, col_dc2 = st.columns(2)
    with col_dc1:
        st.plotly_chart(fig_docks_cmp, use_container_width=True)
    with col_dc2:
        st.plotly_chart(fig_docks_hist, use_container_width=True)

    st.markdown("---")

    # ── Gráficas ──────────────────────────────────────────────────────────────
    col_l, col_r = st.columns(2)
    with col_l:
        st.plotly_chart(fig_wait_hist(s["raw_wait_before_dock"]),
                        use_container_width=True)
    with col_r:
        st.plotly_chart(fig_sojourn_hist(s["raw_total_sojourn"]),
                        use_container_width=True)

    st.plotly_chart(fig_queue_timeline(snaps), use_container_width=True)

    col_dl, col_dr = st.columns(2)
    with col_dl:
        st.plotly_chart(fig_dock_occ(snaps), use_container_width=True)
    with col_dr:
        st.plotly_chart(fig_avg_wait_live(snaps), use_container_width=True)

    # ── Distribución por tamaño ───────────────────────────────────────────────
    sc = s["size_count"]
    total_sz = sum(sc.values()) or 1
    st.subheader("Distribución de barcos por tamaño")
    cz1, cz2, cz3 = st.columns(3)
    for col, sz in zip([cz1, cz2, cz3], ["small", "medium", "large"]):
        pct = sc[sz] / total_sz * 100
        col.metric(f"{SHIP_EMOJI[sz]} {SHIP_LABELS[sz]}",
                   f"{sc[sz]} ({pct:.1f}%)")

    # ── Log ───────────────────────────────────────────────────────────────────
    with st.expander("📋 Bitácora de eventos (hasta 500)"):
        log_df = pd.DataFrame(res["event_log"][:500])
        if not log_df.empty:
            st.dataframe(log_df, use_container_width=True, height=320)


# ══════════════════════════════════════════════════════════════════════════════
#  TAB 2 — Simulación Dinámica
# ══════════════════════════════════════════════════════════════════════════════
with tab_anim:
    if st.session_state.result is None:
        st.info("Ejecuta la simulación primero.")
        st.stop()

    res   = st.session_state.result
    snaps = res["snapshots"][:max_frames]
    N     = len(snaps)

    st.subheader("Vista del Puerto — evento a evento")
    st.caption(f"Navegando {N} snapshots de la simulación.")

    # ── Controles ─────────────────────────────────────────────────────────────
    ctrl1, ctrl2, ctrl3 = st.columns([1, 1, 3])
    play_btn = ctrl1.button("▶ Reproducir", use_container_width=True)
    stop_btn = ctrl2.button("⏹ Detener",   use_container_width=True)
    step_idx = ctrl3.slider("Evento #", 0, max(N - 1, 0), 0, key="anim_slider")

    # ── Contenedores de la animación ──────────────────────────────────────────
    ev_placeholder   = st.empty()
    prog_placeholder = st.progress(0)

    row_top  = st.columns([2, 1])         # diagrama | stats
    diag_ph  = row_top[0].empty()
    stat_ph  = row_top[1].empty()

    st.markdown("---")
    cola_ph  = st.empty()                 # cola entrada
    st.markdown("---")

    def render_snap(idx: int):
        s = snaps[idx]
        t = s["time"]
        prog_placeholder.progress((idx + 1) / N)

        # ── evento ────────────────────────────────────────────────────────────
        ev_placeholder.markdown(
            f'<div class="event-row">'
            f'🕐 <b>t = {t:.4f} h</b> &nbsp;|&nbsp; {s["event"]}'
            f'</div>',
            unsafe_allow_html=True,
        )

        # ── diagrama del puerto ───────────────────────────────────────────────
        diag_ph.plotly_chart(fig_port_diagram(s),
                             use_container_width=True, key=f"pd_{idx}")

        # ── panel de stats en vivo ────────────────────────────────────────────
        occ = sum(1 for d in s["docks"] if d)
        stat_ph.markdown(f"""
        <div class="card" style="padding:14px">
          <table style="width:100%;color:#d8eef8;font-size:.88rem;border-collapse:collapse">
            <tr><td style="padding:4px 0">⏱ Tiempo</td>
                <td style="text-align:right;font-weight:700">{t:.3f} h</td></tr>
            <tr><td>⚓ Muelles ocupados</td>
                <td style="text-align:right;font-weight:700">{occ}/3</td></tr>
            <tr><td>🚢 Cola entrada</td>
                <td style="text-align:right;font-weight:700">{len(s["port_queue"])}</td></tr>
            <tr><td>🏁 Cola salida</td>
                <td style="text-align:right;font-weight:700">{len(s["leave_queue"])}</td></tr>
            <tr><td>📈 Llegados</td>
                <td style="text-align:right;font-weight:700">{s["total_arrived"]}</td></tr>
            <tr><td>✅ Atendidos</td>
                <td style="text-align:right;font-weight:700">{s["total_served"]}</td></tr>
            <tr><td style="color:#06d6a0">⏱ Espera media</td>
                <td style="text-align:right;font-weight:700;color:#06d6a0">
                {s["avg_wait_h"]:.3f} h<br>
                <span style="font-size:.75rem;color:#7ab8d9">{s["avg_wait_h"]*60:.1f} min</span>
                </td></tr>
          </table>
        </div>
        """, unsafe_allow_html=True)

        # ── remolcador + muelles + colas ──────────────────────────────────────
        html = '<div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:6px">'

        # remolcador
        html += tug_card(s["tug_busy"], s["tug_loc"])

        # muelles
        for di in range(3):
            html += dock_card(s["docks"][di], di, t)

        html += '</div>'

        # colas
        html += '<div style="margin-top:10px">'
        html += '<span style="color:#4a9eca;font-size:.85rem;font-weight:600">🚢 Cola entrada: </span>'
        if s["port_queue"]:
            html += " ".join(pill(sh) for sh in s["port_queue"][:12])
            if len(s["port_queue"]) > 12:
                html += f' <span style="color:#aaa;font-size:.75rem">+{len(s["port_queue"])-12} más</span>'
        else:
            html += '<span style="color:#555;font-size:.82rem">vacía</span>'
        html += '<br><span style="color:#ffd166;font-size:.85rem;font-weight:600">🏁 Cola salida: </span>'
        if s["leave_queue"]:
            html += " ".join(pill(sh) for sh in s["leave_queue"][:12])
        else:
            html += '<span style="color:#555;font-size:.82rem">vacía</span>'
        html += '</div>'

        cola_ph.markdown(html, unsafe_allow_html=True)

    # ── Modo manual ───────────────────────────────────────────────────────────
    if not play_btn:
        render_snap(step_idx)

    # ── Modo reproducción ─────────────────────────────────────────────────────
    if play_btn and not stop_btn:
        delay = 1.0 / max(anim_fps, 1)
        for i in range(N):
            render_snap(i)
            time.sleep(delay)
            if stop_btn:
                break


# ══════════════════════════════════════════════════════════════════════════════
#  TAB 3 — Múltiples Réplicas
# ══════════════════════════════════════════════════════════════════════════════
with tab_multi:
    if st.session_state.multi is None:
        st.info("Pulsa **📊 Réplicas** en el panel izquierdo.")
        st.stop()

    multi = st.session_state.multi
    gm_h  = multi["grand_mean_h"]
    gm_m  = multi["grand_mean_min"]
    mg_h  = multi["ci_margin_h"]
    mg_m  = multi["ci_margin_min"]

    # ── KPI principal ─────────────────────────────────────────────────────────
    st.markdown(f"""
    <div class="card card-green" style="text-align:center;padding:28px 20px;margin-bottom:20px">
      <div style="color:#6ea8cc;font-size:.95rem;letter-spacing:.05em;margin-bottom:6px">
        🎯 TIEMPO PROMEDIO DE ESPERA EN LOS MUELLES
        &nbsp;({multi["n_runs"]} réplicas · {sim_time:,.0f} h c/u)
      </div>
      <div style="color:#06d6a0;font-size:3rem;font-weight:800;line-height:1.1">
        {gm_h:.4f} h
      </div>
      <div style="color:#ffd166;font-size:1.4rem;font-weight:600;margin-top:4px">
        = {gm_m:.2f} minutos
      </div>
      <div style="color:#7ab8d9;font-size:.88rem;margin-top:10px">
        IC 95 %: [{(gm_h-mg_h):.4f} h , {(gm_h+mg_h):.4f} h]
        &nbsp;=&nbsp; [{(gm_m-mg_m):.2f} min , {(gm_m+mg_m):.2f} min]
      </div>
    </div>
    """, unsafe_allow_html=True)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Media global",    f"{gm_h:.4f} h",  f"{gm_m:.2f} min")
    c2.metric("Margen IC 95%",   f"± {mg_h:.4f} h", f"± {mg_m:.2f} min")
    c3.metric("Desv. estándar",  f"{multi['std_h']:.4f} h")
    c4.metric("Réplicas",        str(multi["n_runs"]))

    st.markdown("---")

    # ── Gráficas ──────────────────────────────────────────────────────────────
    col_g1, col_g2 = st.columns(2)
    with col_g1:
        st.plotly_chart(fig_multi_bars(multi), use_container_width=True)
    with col_g2:
        st.plotly_chart(fig_convergence(multi), use_container_width=True)

    # ── Tabla ─────────────────────────────────────────────────────────────────
    st.subheader("Detalle por réplica")
    df = pd.DataFrame(multi["runs"])
    st.dataframe(df, use_container_width=True, height=380)

    # ── Histograma de medias ──────────────────────────────────────────────────
    waits_all = [r["Espera media (h)"] for r in multi["runs"]]
    fig_hm = go.Figure(go.Histogram(
        x=waits_all, nbinsx=10, marker_color="#81c784", opacity=.85))
    fig_hm.add_vline(x=gm_h, line_dash="dash", line_color="#ffd166",
                     annotation_text=f"Media={gm_h:.3f}h",
                     annotation_font_color="#ffd166")
    fig_hm.update_layout(**PL,
        title="Distribución de medias de espera por réplica",
        xaxis_title="Espera media (h)", yaxis_title="Frecuencia")
    st.plotly_chart(fig_hm, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════════════
#  TAB 4 — Modelo DES
# ══════════════════════════════════════════════════════════════════════════════
with tab_model:
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Sistema y entidades")
        st.markdown("""
        | Componente | Descripción |
        |---|---|
        | **Muelles** | 3 puestos de carga simultánea |
        | **Remolcador** | 1 (recurso compartido crítico) |
        | **Cola entrada** | FIFO ilimitada (esperan muelle + tug) |
        | **Cola salida** | FIFO ilimitada (terminaron carga) |
        """)

        st.subheader("Distribuciones de probabilidad")
        st.markdown("""
        | Proceso | Distribución | Parámetro |
        |---|---|---|
        | Llegada de barcos | Exponencial | μ = 8 h |
        | Remolque → muelle | Exponencial | μ = 2 h |
        | Remolque → puerto | Exponencial | μ = 1 h |
        | Viaje vacío remolcador | Exponencial | μ = 15 min |
        | Carga Pequeño | Normal | μ=9 h, σ²=1 |
        | Carga Mediano | Normal | μ=12 h, σ²=2 |
        | Carga Grande | Normal | μ=18 h, σ²=3 |
        """)

    with col2:
        st.subheader("Probabilidades de tamaño")
        st.markdown("""
        | Tamaño | P(arribo) | Representación |
        |---|---|---|
        | 🔵 Pequeño | 25 % | N(9h, σ²=1) |
        | 🟢 Mediano | 25 % | N(12h, σ²=2) |
        | 🔴 Grande  | 50 % | N(18h, σ²=3) |
        """)

        st.subheader("Reglas de prioridad del remolcador")
        st.markdown("""
        **Tras llevar un barco al muelle:**
        1. Si hay barco en cola salida → sacarlo primero
        2. Si hay muelle libre + cola entrada → ir al puerto
        3. Quedarse en muelles (idle)

        **Tras llevar un barco al puerto:**
        1. Si hay cola entrada + muelle libre → traer barco
        2. Quedarse en puerto (idle)

        **Viaje vacío:** cuando el tug está en el lado incorrecto,
        realiza un viaje vacío ~Exp(15 min) antes de la operación.
        """)

    st.markdown("---")
    st.subheader("Tipos de eventos del motor DES (`src/`)")
    st.markdown("""
    | Evento | Descripción | Payload |
    |---|---|---|
    | `SHIP_ARRIVE` | Llegada de un tanquero | — |
    | `LOADING_DONE` | Fin de carga en el muelle | (tanker, dock_id) |
    | `TUG_ARRIVE_DOCK` | Remolcador llega al muelle con barco | (tanker, dock_id) |
    | `TUG_ARRIVE_PORT` | Remolcador llega al puerto con barco | (tanker, dock_id) |
    | `TUG_ARRIVE_DOCK_EMPTY` | Remolcador llega a muelles sin barco | — |
    | `TUG_ARRIVE_PORT_EMPTY` | Remolcador llega al puerto sin barco | — |
    """)

    st.markdown("---")
    st.subheader("Arquitectura del proyecto")
    st.code("""
puerto-sobrecargado/
├── src/                    ← Motor DES puro (sin modificar)
│   ├── simulation.py       ← Clase base Simulation (heapq)
│   ├── event.py            ← Clase Event
│   ├── event_queue.py      ← Cola de prioridad
│   ├── entities.py         ← Tanker + distribuciones
│   ├── random_vars.py      ← Exp, Normal, Uniforme, Poisson (from scratch)
│   ├── stats.py            ← HarborStats (acumuladores)
│   └── main.py             ← HarborSimulation + CLI
├── backend/                ← Capa API (sin tocar src/)
│   ├── __init__.py
│   └── harbor_api.py       ← HarborSimWithLog + run_one_with_log + run_many
├── app.py                  ← Frontend Streamlit (este archivo)
└── simulacion_dinamica.ipynb
    """, language="")

    st.subheader("Objetivo")
    st.info(
        "**Determinar el tiempo promedio de espera en los muelles**, "
        "definido como el tiempo desde la llegada del barco al sistema "
        "hasta el inicio de su proceso de carga (incluye tiempo en cola "
        "de entrada + tiempo de remolque hacia el muelle)."
    )
