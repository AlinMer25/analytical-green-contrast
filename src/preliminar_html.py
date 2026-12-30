"""
preliminar_html.py — Escribe el análisis preliminar como una página HTML.

Recibe los objetos `Preliminar` ya calculados por preliminar.py y los vuelca
a un solo archivo .html, con los gráficos interactivos de Plotly embebidos.
No calcula nada: si un número está mal, el error está en preliminar.py.

El archivo se abre con doble clic, sin servidor y sin internet: la librería
de gráficos va adentro del mismo HTML (por eso pesa unos 4 MB).

Uso interno: el anexo tiene nombres de clientes. Va a output/, que está en
.gitignore, y nunca se publica (invariante P1 del spec).
"""

from __future__ import annotations

import html
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs

from . import config as cfg
from . import metrics as m
from .preliminar import Preliminar
from .semanas import limites
from .sections import UMBRAL_RELEVANCIA, nombre_periodo, pct, pesos, porcentaje, pp

VERDE, VERDE_CLARO, GRIS, ROJO, AMBAR = "#1B5E3F", "#8DB8A0", "#6B6B6B", "#B3402F", "#D9A21B"
NOMBRES_CANAL = {"ambos": "Todo el canal", "canal_verde": "Canal Verde",
                 "stock_verde": "Stock Verde"}


# ──────────────────────────────────────────────────────────────────────
# Piezas chicas
# ──────────────────────────────────────────────────────────────────────

def _e(x) -> str:
    """Escapa texto para HTML. Un cliente llamado "<b>Ana</b>" se muestra
    tal cual y no rompe la página."""
    return html.escape(str(x))


def _tabla(df: pd.DataFrame, clase: str = "", id_: str = "") -> str:
    """Un DataFrame (ya formateado como texto) como <table> de HTML."""
    cab = "".join(f"<th>{_e(c)}</th>" for c in df.columns)
    filas = "".join("<tr>" + "".join(f"<td>{_e(v)}</td>" for v in fila) + "</tr>"
                    for fila in df.itertuples(index=False))
    atributos = (f' class="{clase}"' if clase else "") + (f' id="{id_}"' if id_ else "")
    return f"<table{atributos}><thead><tr>{cab}</tr></thead><tbody>{filas}</tbody></table>"


def _variacion(x, unidad: str) -> str:
    if x is None or pd.isna(x):
        return "—"
    return pp(x) if unidad == "pp" else pct(x)


def _figura(fig: go.Figure) -> str:
    """Una figura de Plotly como <div>, sin volver a incluir la librería."""
    fig.update_layout(template="simple_white", margin=dict(l=10, r=10, t=40, b=10),
                      font=dict(family="Calibri, Arial, sans-serif", size=12),
                      height=360)
    return fig.to_html(full_html=False, include_plotlyjs=False,
                       config={"displaylogo": False, "responsive": True})


# ──────────────────────────────────────────────────────────────────────
# Bloques
# ──────────────────────────────────────────────────────────────────────

def _b1_cabecera(p: Preliminar) -> str:
    aviso = (f'<div class="aviso">⚠ {_e(p.advertencia_ultimo_dia)}</div>'
             if p.advertencia_ultimo_dia else "")
    if p.ventas_excluidas:
        aviso += (f'<div class="aviso">{p.ventas_excluidas} venta(s) por '
                  f'{pesos(p.monto_excluido)} (con IVA) no se cuentan porque les falta un dato '
                  'clave. Buscá R19 en el anexo para ver cuál.</div>')
    return f"""
    <div class="kpis">
      <div><b>Día {p.dia_corte} de {p.dias_mes}</b><span>día de corte</span></div>
      <div><b>{porcentaje(p.avance, 1)}</b><span>del mes transcurrido</span></div>
      <div><b>{p.ventas_analizadas}</b><span>ventas analizadas</span></div>
      <div><b>{p.ventas_excluidas}</b><span>excluidas por datos incompletos</span></div>
    </div>{aviso}"""


def _b2_igual_dia(p: Preliminar) -> str:
    t = p.igual_dia
    fmt = {"Ventas": lambda x: f"{x:,.0f}".replace(",", "."),
           "Margen neto": porcentaje}
    filas = pd.DataFrame({
        "Métrica": t["metrica"],
        f"{nombre_periodo(p.periodo).capitalize()} (1–{p.dia_corte})":
            [fmt.get(mt, pesos)(x) for mt, x in zip(t["metrica"], t["actual"])],
        f"{nombre_periodo(p.anterior).capitalize()} (mismo tramo)":
            [fmt.get(mt, pesos)(x) for mt, x in zip(t["metrica"], t["anterior"])],
        "Variación": [_variacion(v, u) for v, u in zip(t["variacion"], t["unidad"])],
    })
    return _tabla(filas)


def _b3_proyeccion(p: Preliminar) -> str:
    t = p.proyeccion
    def f(metrica, x, decimales=0):
        """Ventas como cantidad (con decimales solo en los ritmos); el resto en pesos."""
        if x is None or pd.isna(x):
            return "—"
        if metrica == "Margen neto":
            return porcentaje(x)
        if metrica != "Ventas":
            return pesos(x)
        return f"{x:,.{decimales}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    filas = pd.DataFrame({
        "Métrica": t["metrica"],
        "Acumulado": [f(mt, x) for mt, x in zip(t["metrica"], t["acumulado"])],
        "Proyección al cierre": [f(mt, x) for mt, x in zip(t["metrica"], t["proyeccion"])],
        f"{nombre_periodo(p.anterior).capitalize()} completo":
            [f(mt, x) for mt, x in zip(t["metrica"], t["mes_anterior"])],
        "Variación proyectada": [_variacion(x, "pp" if mt == "Margen neto" else "%")
                                 for mt, x in zip(t["metrica"], t["variacion"])],
        "Ritmo diario actual": [f(mt, x, 1) for mt, x in zip(t["metrica"], t["ritmo_actual"])],
        "Ritmo para igualar": [f(mt, x, 1) for mt, x in zip(t["metrica"], t["ritmo_igualar"])],
        f"Ritmo para superar (+{cfg.META_SUPERAR_PCT:.0f}%)":
            [f(mt, x, 1) for mt, x in zip(t["metrica"], t["ritmo_superar"])],
    })
    e = p.aprendido.elegida
    como = {"lineal": f"supone que el resto del mes sigue al ritmo promedio de los días 1 a "
                      f"{p.dia_corte}",
            "semanal": f"supone que el mes se reparte entre semanas como en los "
                       f"{len(p.aprendido.meses)} meses cerrados anteriores"}[e.metodo]
    error = ""
    if e.error_historico is not None and p.dia_corte < p.dias_mes:
        # Rango = proyección ± error promedio, sin bajar de lo que ya se vendió.
        total, desvio = float(e.total["facturacion"]), e.error_historico / 100
        piso = max(total * (1 - desvio), float(e.real["facturacion"].sum()))
        error = (f" En el pasado se equivocó en promedio un "
                 f"{porcentaje(e.error_historico, 1)} en facturación: un rango razonable "
                 f"para el cierre va de {pesos(piso)} a {pesos(total * (1 + desvio))}.")
    nota = (f'<p class="nota"><b>Método {e.metodo}</b>: {como}. Se usó porque {_e(e.motivo)}.'
            f'{error} Es una estimación, no un resultado.</p>')
    return _tabla(filas) + nota


def _b3_aprendizaje(p: Preliminar) -> str:
    """Lo que hace auditable a la proyección: el perfil y el backtest."""
    a = p.aprendido
    if a.perfil is None:
        return ""
    nombres = {"facturacion": "Facturación", "ganancia_neta": "Ganancia neta",
               "operaciones": "Ventas"}
    forma = pd.DataFrame({"Semana": ["S1 (1-7)", "S2 (8-14)", "S3 (15-21)", "S4 (22-fin)"],
                          **{n: [porcentaje(x * 100, 1) for x in a.perfil[c]]
                             for c, n in nombres.items()}})
    html_ = (f"<details><summary>Qué aprendió el motor ({a.meses[0]} a {a.meses[-1]}) y cuánto "
             f"se equivoca</summary><h4>Qué parte del mes se vende en cada semana</h4>"
             f"{_tabla(forma)}")
    if not a.precision.empty:
        t = a.precision
        html_ += "<h4>Precisión histórica: error promedio contra el cierre real</h4>" + _tabla(
            pd.DataFrame({
                "Corte": [f"Día {x}" for x in t["corte"]], "Método": t["metodo"],
                "Facturación": [porcentaje(x, 1) for x in t["error_facturacion"]],
                "Ganancia neta": [porcentaje(x, 1) for x in t["error_ganancia_neta"]],
                "Ventas": [porcentaje(x, 1) for x in t["error_operaciones"]],
                "Margen": [f"{x:.2f} pp".replace(".", ",") for x in t["error_margen"]],
                "Meses probados": t["meses"]}))
    return html_ + "</details>"


def _b3_seguimiento(p: Preliminar) -> str:
    """Proyecciones ya registradas: las de este mes y las del mes que cerró."""
    partes = []
    if not p.previas.empty:
        t = p.previas.sort_values(["dia_corte", "generado"])
        partes.append("<h3>Proyecciones anteriores de este mes</h3>" + _tabla(pd.DataFrame({
            "Generada": t["generado"], "Corte": [f"Día {int(x)}" for x in t["dia_corte"]],
            "Método": [f"{x}{' (usado)' if y else ''}" for x, y in zip(t["metodo"], t["usado"])],
            "Facturación": [pesos(x) for x in t["facturacion"]],
            "Ganancia neta": [pesos(x) for x in t["ganancia_neta"]],
            "Margen": [porcentaje(x) for x in t["margen_neto"]]})))
    if not p.cierre_anterior.empty:
        t = p.cierre_anterior
        partes.append(f"<h3>Cómo le fue a las proyecciones de {_e(nombre_periodo(p.anterior))}"
                      "</h3>" + _tabla(pd.DataFrame({
            "Corte": [f"Día {x}" for x in t["dia_corte"]],
            "Método": [f"{x}{' (usado)' if y else ''}" for x, y in zip(t["metodo"], t["usado"])],
            "Proyectó": [pesos(x) for x in t["proyectado"]],
            "Cerró en": [pesos(x) for x in t["real"]],
            "Error facturación": [pct(x) for x in t["error_facturacion"]],
            "Error ganancia": [pct(x) for x in t["error_ganancia_neta"]],
            "Error ventas": [pct(x) for x in t["error_operaciones"]],
            "Error margen": [pp(x) for x in t["error_margen"]],
            "Semana que más lo explica": [f"{s} ({pesos(d)})" for s, d in
                                          zip(t["semana"], t["dif_semana"])]})))
    return "".join(partes)


def _b4_movimientos(p: Preliminar) -> str:
    t = p.movimientos
    if t.empty:
        return "<p>No hay datos suficientes para comparar.</p>"

    def vista(df: pd.DataFrame) -> pd.DataFrame:
        return pd.DataFrame({
            "Dimensión": df["dimension"], "Nombre": df["nombre"],
            "Aporte a la variación": [pesos(x) for x in df["aporte"]],
            "Variación": [_variacion(x, "%") for x in df["variacion"]],
            "Margen actual": [porcentaje(x) if pd.notna(x) else "—" for x in df["margen_actual"]],
            "Δ margen": [_variacion(x, "pp") for x in df["margen_pp"]],
        })

    acelera = t[t["aporte"] > 0].head(3)
    frena = t[t["aporte"] < 0].sort_values("aporte").head(3)
    return f"""
    <div class="dos">
      <div><h4>▲ Lo que más acelera</h4>{_tabla(vista(acelera))}</div>
      <div><h4>▼ Lo que más frena</h4>{_tabla(vista(frena))}</div>
    </div>
    <details><summary>Ver todas (participación ≥ {UMBRAL_RELEVANCIA:.0f}%)</summary>
    {_tabla(vista(t))}</details>"""


# ──────────────────────────────────────────────────────────────────────
# Gráficos
# ──────────────────────────────────────────────────────────────────────

def _g_acumulado(p: Preliminar) -> str:
    t = p.diario
    fig = go.Figure()
    fig.add_scatter(x=t["dia"], y=t["anterior"], name=nombre_periodo(p.anterior),
                    line=dict(color=GRIS, width=2))
    fig.add_scatter(x=t["dia"], y=t["actual"], name=nombre_periodo(p.periodo),
                    line=dict(color=VERDE, width=3))
    fig.add_scatter(x=t["dia"], y=t["proyeccion"], name=f"Proyección ({p.aprendido.elegida.metodo})",
                    line=dict(color=VERDE, width=2, dash="dot"))
    fig.update_layout(title="Facturación acumulada día por día",
                      xaxis_title="Día del mes", yaxis_title="Facturación",
                      hovermode="x unified", legend=dict(orientation="h", y=-0.2))
    return _figura(fig)


def _g_semanal(p: Preliminar) -> str:
    """Un par de barras por semana. Pleno: vendido. Claro: proyectado."""
    e = p.aprendido.elegida
    ejes = [f"S{n} ({a}-{b})" for n, (a, b) in enumerate(limites(p.dias_mes), start=1)]
    fig = go.Figure()
    for grupo, (col, nombre, color, claro) in enumerate((
            ("facturacion", "Facturación", VERDE_CLARO, "#DCEAE2"),
            ("ganancia_neta", "Ganancia neta", VERDE, "#A9C2B5"))):
        fig.add_bar(x=ejes, y=e.real[col].tolist(), name=nombre, marker_color=color,
                    offsetgroup=grupo)
        if p.dia_corte < p.dias_mes:
            # base = desde dónde arranca la barra: se apoya sobre lo ya vendido.
            fig.add_bar(x=ejes, y=e.falta[col].tolist(), base=e.real[col].tolist(),
                        name=f"{nombre} proyectada", offsetgroup=grupo,
                        marker=dict(color=claro, line=dict(color=color, width=1)),
                        customdata=(e.real[col] + e.falta[col]).tolist(),
                        hovertemplate="falta %{y:,.0f}<br>semana completa %{customdata:,.0f}")
    fig.update_layout(title="Facturación y ganancia neta por semana del mes",
                      barmode="group", hovermode="x unified",
                      legend=dict(orientation="h", y=-0.2))
    return _figura(fig)


def _g_proveedores(actual: pd.DataFrame) -> str:
    t = m.por_dimension(actual, cfg.PROVEEDOR).reset_index()
    t = t[t["ganancia_neta"] > 0]
    fig = go.Figure(go.Scatter(
        x=t["facturacion"], y=t["margen_neto"], mode="markers+text",
        text=t[cfg.PROVEEDOR], textposition="top center",
        marker=dict(size=t["ganancia_neta"], sizemode="area",
                    sizeref=2 * t["ganancia_neta"].max() / 60 ** 2 if len(t) else 1,
                    color=VERDE_CLARO, line=dict(color=VERDE, width=1)),
        hovertemplate="%{text}<br>Facturación %{x:,.0f}<br>Margen %{y:.2f}%<extra></extra>"))
    fig.update_layout(title="Proveedores: facturación, margen y ganancia (tamaño)",
                      xaxis_title="Facturación", yaxis_title="Margen neto (%)")
    return _figura(fig)


def _g_plataformas(actual: pd.DataFrame) -> str:
    t = m.por_dimension(actual, cfg.PLATAFORMA)
    t = t[t["participacion"] >= UMBRAL_RELEVANCIA].sort_values("margen_neto")
    promedio = m.resumen(actual)["margen_neto"]
    colores = [ROJO if x < cfg.PISO_MARGEN_ALARMA_2 else AMBAR if x < cfg.PISO_MARGEN_ALARMA_1
               else VERDE for x in t["margen_neto"]]
    fig = go.Figure(go.Bar(x=t["margen_neto"], y=[str(i) for i in t.index],
                           orientation="h", marker_color=colores,
                           hovertemplate="%{y}: %{x:.2f}%<extra></extra>"))
    fig.add_vline(x=promedio, line_dash="dot", line_color=GRIS,
                  annotation_text=f"promedio {porcentaje(promedio)}",
                  annotation_position="bottom right")
    fig.update_layout(title=f"Margen neto por plataforma (participación ≥ {UMBRAL_RELEVANCIA:.0f}%)",
                      xaxis_title="Margen neto (%)")
    return _figura(fig)


def _g_categorias(actual: pd.DataFrame) -> str:
    t = m.por_dimension(actual, cfg.CATEGORIA).iloc[::-1]
    nombres = [str(i) for i in t.index]
    fig = go.Figure()
    fig.add_bar(y=nombres, x=t["facturacion"], name="Facturación",
                orientation="h", marker_color=VERDE_CLARO)
    fig.add_bar(y=nombres, x=t["ganancia_neta"], name="Ganancia neta",
                orientation="h", marker_color=VERDE)
    fig.update_layout(title="Facturación y ganancia neta por categoría", barmode="group",
                      legend=dict(orientation="h", y=-0.2))
    return _figura(fig)


def _top_productos(actual: pd.DataFrame) -> str:
    t = m.por_dimension(actual, cfg.PRODUCTO).sort_values("ganancia_neta", ascending=False).head(10)
    return _tabla(pd.DataFrame({
        "Producto": [str(i) for i in t.index],
        "Ventas": t["operaciones"].astype(int),
        "Facturación": [pesos(x) for x in t["facturacion"]],
        "Ganancia neta": [pesos(x) for x in t["ganancia_neta"]],
        "Margen neto": [porcentaje(x) for x in t["margen_neto"]],
    }))


# ──────────────────────────────────────────────────────────────────────
# B5 · Limpieza (una sola vez, para todo el canal)
# ──────────────────────────────────────────────────────────────────────

def _b5_limpieza(p: Preliminar) -> str:
    if not p.hallazgos:
        return "<p>✔ No hay filas a reparar en lo que va del mes.</p>"
    orden = {"alta": 0, "media": 1, "baja": 2}
    resumen = pd.DataFrame([{"Regla": h.id, "Qué detecta": h.nombre,
                             "Severidad": h.severidad, "Filas": h.cantidad,
                             "Qué hacer": h.accion}
                            for h in sorted(p.hallazgos, key=lambda h: orden[h.severidad])])
    reglas = "".join(f'<option value="{_e(h.id)}">{_e(h.id)} · {_e(h.nombre)}</option>'
                     for h in sorted(p.hallazgos, key=lambda h: h.id))
    filtros = f"""
    <div class="filtros">
      <input id="buscar" type="search" placeholder="Buscar por cliente, producto, fila…">
      <select id="regla"><option value="">Todas las reglas</option>{reglas}</select>
      <span id="contador"></span>
    </div>"""
    return (_tabla(resumen) + f"<h3>Anexo · {len(p.revisar)} filas a revisar en la planilla</h3>"
            + filtros + _tabla(p.revisar, clase="anexo", id_="anexo"))


# ──────────────────────────────────────────────────────────────────────
# La página
# ──────────────────────────────────────────────────────────────────────

ESTILO = """
:root { --verde:#1B5E3F; --gris:#6B6B6B; --fondo:#F7F8F7; --linea:#E3E7E4; }
* { box-sizing: border-box; }
body { margin:0; background:var(--fondo); color:#222; font-family:Calibri, Arial, sans-serif; }
header { background:var(--verde); color:#fff; padding:20px 24px; }
header h1 { margin:0 0 4px; font-size:22px; }
header p { margin:0; opacity:.9; font-size:13px; }
main { max-width:1100px; margin:0 auto; padding:16px; }
section { background:#fff; border:1px solid var(--linea); border-radius:8px; padding:16px 20px; margin:16px 0; }
h2 { color:var(--verde); font-size:18px; margin:0 0 12px; }
h3 { font-size:15px; margin:18px 0 8px; }
h4 { margin:4px 0 8px; font-size:14px; }
table { border-collapse:collapse; width:100%; font-size:13px; margin:6px 0; }
th { background:var(--verde); color:#fff; text-align:left; padding:6px 8px; font-weight:600; }
td { padding:5px 8px; border-bottom:1px solid var(--linea); }
tbody tr:nth-child(even) { background:#F2F5F3; }
.kpis { display:flex; flex-wrap:wrap; gap:12px; }
.kpis div { flex:1 1 180px; border:1px solid var(--linea); border-radius:8px; padding:10px 14px; }
.kpis b { display:block; font-size:22px; color:var(--verde); }
.kpis span { font-size:12px; color:var(--gris); }
.aviso { margin-top:12px; background:#FFF4D6; border-left:4px solid #D9A21B; padding:8px 12px; font-size:13px; }
.nota { font-size:12px; color:var(--gris); }
.dos { display:flex; flex-wrap:wrap; gap:16px; } .dos > div { flex:1 1 420px; }
.pestanas { display:flex; gap:8px; margin:16px 0 0; flex-wrap:wrap; }
.pestanas button { border:1px solid var(--verde); background:#fff; color:var(--verde);
  padding:6px 14px; border-radius:16px; cursor:pointer; font-size:13px; }
.pestanas button.activa { background:var(--verde); color:#fff; }
.panel { display:none; } .panel.activo { display:block; }
.filtros { display:flex; gap:8px; flex-wrap:wrap; align-items:center; margin:8px 0; }
.filtros input, .filtros select { padding:6px 8px; border:1px solid var(--linea); border-radius:6px; font-size:13px; }
.filtros input { flex:1 1 260px; }
#contador { font-size:12px; color:var(--gris); }
details summary { cursor:pointer; color:var(--verde); font-size:13px; margin:8px 0; }
.anexo td:last-child { min-width:280px; }
"""

SCRIPT = """
function mostrar(id) {
  document.querySelectorAll('.panel').forEach(p => p.classList.toggle('activo', p.id === id));
  document.querySelectorAll('.pestanas button').forEach(b =>
    b.classList.toggle('activa', b.dataset.panel === id));
  // Un gráfico dibujado en un panel oculto queda sin ancho: se reacomoda al mostrarlo.
  document.querySelectorAll('#' + id + ' .js-plotly-plot').forEach(g => Plotly.Plots.resize(g));
}
function filtrar() {
  const texto = (document.getElementById('buscar')?.value || '').toLowerCase();
  const regla = document.getElementById('regla')?.value || '';
  let visibles = 0;
  document.querySelectorAll('#anexo tbody tr').forEach(tr => {
    const contenido = tr.innerText.toLowerCase();
    const ok = contenido.includes(texto) && (!regla || tr.lastElementChild.innerText.includes(regla));
    tr.style.display = ok ? '' : 'none';
    if (ok) visibles++;
  });
  const c = document.getElementById('contador');
  if (c) c.textContent = visibles + ' filas';
}
document.addEventListener('DOMContentLoaded', () => {
  document.getElementById('buscar')?.addEventListener('input', filtrar);
  document.getElementById('regla')?.addEventListener('change', filtrar);
  filtrar();
});
"""


def _panel(clave: str, p: Preliminar, activo: bool) -> str:
    return f"""
    <div class="panel{' activo' if activo else ''}" id="panel-{clave}">
      <section><h2>Avance del mes</h2>{_b1_cabecera(p)}</section>
      <section><h2>A igual día</h2>{_b2_igual_dia(p)}</section>
      <section><h2>Proyección al cierre</h2>{_b3_proyeccion(p)}{_g_semanal(p)}
        {_g_acumulado(p)}{_b3_aprendizaje(p)}{_b3_seguimiento(p)}</section>
      <section><h2>Qué acelera y qué frena</h2>{_b4_movimientos(p)}</section>
      <section><h2>Proveedores, plataformas y categorías</h2>
        <div class="dos"><div>{_g_proveedores(p.actual)}</div><div>{_g_plataformas(p.actual)}</div></div>
        {_g_categorias(p.actual)}
        <h3>Top 10 productos por ganancia neta</h3>{_top_productos(p.actual)}
      </section>
    </div>"""


def escribir(analisis: dict[str, Preliminar], ruta: Path) -> Path:
    """analisis: {'ambos': Preliminar, 'canal_verde': ..., 'stock_verde': ...}.

    Cada sub-canal es un panel; los botones de arriba cambian cuál se ve.
    El anexo de limpieza va una sola vez, con el canal completo: la planilla
    se repara entera, no por sub-canal.
    """
    claves = list(analisis)
    base = analisis[claves[0]]
    botones = "".join(f'<button data-panel="panel-{c}" class="{"activa" if i == 0 else ""}" '
                      f'onclick="mostrar(\'panel-{c}\')">{NOMBRES_CANAL.get(c, c)}</button>'
                      for i, c in enumerate(claves)) if len(claves) > 1 else ""
    paneles = "".join(_panel(c, analisis[c], i == 0) for i, c in enumerate(claves))

    pagina = f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Preliminar {nombre_periodo(base.periodo)} · día {base.dia_corte}</title>
<style>{ESTILO}</style>
<script>{get_plotlyjs()}</script>
</head><body>
<header>
  <h1>Análisis preliminar · {_e(nombre_periodo(base.periodo).capitalize())}</h1>
  <p>Días 1 a {base.dia_corte} contra el mismo tramo de {_e(nombre_periodo(base.anterior))}
   · solo ventas con datos completos · generado el {date.today():%d/%m/%Y} · uso interno</p>
</header>
<main>
  <div class="pestanas">{botones}</div>
  {paneles}
  <section><h2>Limpieza de datos</h2>{_b5_limpieza(base)}</section>
</main>
<script>{SCRIPT}</script>
</body></html>"""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(pagina, encoding="utf-8")
    return ruta
