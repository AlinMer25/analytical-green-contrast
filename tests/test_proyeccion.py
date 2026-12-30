"""Tests de las proyecciones que aprenden (spec 05, sección 10)."""

import pandas as pd
import pytest

from src import config as cfg
from src import modules
from src import proyeccion as pry
from src.semanas import limites, semanas


def mes(periodo: str, por_semana: list[float]) -> pd.DataFrame:
    """Un mes inventado: el total de cada semana, repartido parejo por día."""
    dias = pd.Period(periodo, freq="M").days_in_month
    t = pd.DataFrame(0.0, index=range(1, dias + 1), columns=list(pry.METRICAS))
    for (a, b), monto in zip(limites(dias), por_semana):
        t.loc[a:b, "facturacion"] = monto / (b - a + 1)
        t.loc[a:b, "ganancia_neta"] = monto * 0.25 / (b - a + 1)
        t.loc[a:b, "operaciones"] = monto / 100 / (b - a + 1)
    return t


FORMA = [100.0, 200.0, 300.0, 400.0]          # siempre crece hacia fin de mes


@pytest.fixture
def historia():
    return {f"2026-0{i}": mes(f"2026-0{i}", [x * i for x in FORMA]) for i in range(1, 7)}


@pytest.mark.parametrize("dias,ultima", [(28, 28), (29, 29), (30, 30), (31, 31)])
def test_las_semanas_cubren_todo_el_mes(dias, ultima):
    assert limites(dias) == [(1, 7), (8, 14), (15, 21), (22, ultima)]


def test_semanas_suman_el_mes(sinteticos):
    t = semanas(sinteticos, "2026-09")
    esperado = pry.diario_por_mes(sinteticos)["2026-09"].sum()
    assert t["facturacion"].sum() == pytest.approx(esperado["facturacion"])
    assert t["ganancia_neta"].sum() == pytest.approx(esperado["ganancia_neta"])


def test_perfil_aprende_la_forma_y_no_el_tamano(historia):
    # Los meses venden de 1.000 a 6.000, pero todos se reparten igual.
    forma = pry.perfil(historia)
    assert forma is not None
    assert forma["facturacion"].tolist() == pytest.approx([.1, .2, .3, .4])


def test_sin_dos_meses_no_hay_perfil(historia):
    """Invariante P8."""
    assert pry.perfil({"2026-01": historia["2026-01"]}) is None
    r = pry.proyectar_mes({"2026-01": historia["2026-01"], "2026-02": historia["2026-02"]},
                          "2026-02", 14)
    assert r.elegida.metodo == "lineal" and len(r.todas) == 1
    with pytest.raises(ValueError, match="al menos 2 meses"):
        pry.proyectar_mes({"2026-02": historia["2026-02"]}, "2026-02", 14, "semanal")


def test_lineal_es_ritmo_por_dias_del_mes(historia):
    r = pry.proyectar_mes(historia, "2026-06", 14, "lineal")
    assert r.elegida.total["facturacion"] == pytest.approx(300 * 6 / 14 * 30)


def test_semanal_acierta_si_el_patron_se_repite(historia):
    for dia in (7, 10, 14, 21, 25, 30):       # también a mitad de semana
        r = pry.proyectar_mes(historia, "2026-06", dia, "semanal")
        assert r.elegida.total["facturacion"] == pytest.approx(6000)
        assert r.elegida.margen == pytest.approx(25)


def test_auto_elige_el_que_menos_se_equivoco(historia):
    r = pry.proyectar_mes(historia, "2026-06", 14)
    assert r.elegida.metodo == "semanal" and r.elegida.error_historico == pytest.approx(0)


def test_auto_elige_lineal_si_el_ritmo_es_parejo_y_el_perfil_engana():
    h = {"2026-01": mes("2026-01", FORMA), "2026-02": mes("2026-02", FORMA)}
    for i in range(3, 7):
        p = f"2026-0{i}"
        h[p] = mes(p, [100.0 * (b - a + 1) for a, b in limites(len(mes(p, FORMA)))])
    assert pry.proyectar_mes(h, "2026-06", 7).elegida.metodo == "lineal"


def test_backtest_no_espia_el_futuro(historia):
    """Invariante P6: cambiar un mes posterior no mueve el error de uno anterior."""
    antes = pry.backtest(historia)
    historia["2026-06"] = mes("2026-06", [9000.0, 1.0, 1.0, 1.0])
    despues = pry.backtest(historia)
    a, d = (t[t["periodo"] < "2026-06"].reset_index(drop=True) for t in (antes, despues))
    pd.testing.assert_frame_equal(a, d)


def test_la_proyeccion_no_ve_lo_posterior_al_corte(historia):
    antes = pry.proyectar_mes(historia, "2026-06", 15).elegida.total
    historia["2026-06"].loc[16:] = 99999.0
    pd.testing.assert_series_equal(antes, pry.proyectar_mes(historia, "2026-06", 15).elegida.total)


def test_error_promedio_no_se_compensa():
    bt = pd.DataFrame({"periodo": ["a", "b"], "corte": 7, "metodo": "lineal",
                       "error_facturacion": [10.0, -10.0]})
    assert pry.precision(bt)["error_facturacion"].tolist() == [10.0]


def test_febrero_no_se_prueba_al_dia_28(historia):
    h = {"2025-12": historia["2026-01"], **historia}
    bt = pry.backtest(h)
    assert set(bt[bt["periodo"] == "2026-02"]["corte"]) == {7, 14, 21}


def test_historia_desde_y_anio_mal_tipeado(sinteticos, monkeypatch):
    monkeypatch.setattr(cfg, "HISTORIA_DESDE", "2026-09")
    assert min(pry.diario_por_mes(sinteticos)) == "2026-09"
    d = sinteticos.copy()
    d[cfg.FECHA] = d[cfg.FECHA].astype(object)
    d.loc[d.index[0], cfg.FECHA] = "25/10/0206"
    assert all(len(k) == 7 for k in pry.diario_por_mes(d))


def test_registro_solo_agrega(historia, tmp_path):
    """Invariante P7."""
    ruta = tmp_path / "r" / "registro.csv"
    r = pry.proyectar_mes(historia, "2026-06", 15)
    assert pry.registrar(ruta, r, "2026-06", 15, "ambos") == 2       # una por método
    primero = ruta.read_text()
    assert pry.registrar(ruta, r, "2026-06", 15, "ambos") == 0       # igual: no repite
    historia["2026-06"].loc[3] *= 2                                  # se reparó una fila
    r2 = pry.proyectar_mes(historia, "2026-06", 15)
    assert pry.registrar(ruta, r2, "2026-06", 15, "ambos") == 2
    assert ruta.read_text().startswith(primero)                      # lo viejo, intacto


def test_comparar_con_cierre_marca_la_semana(historia, tmp_path):
    ruta = tmp_path / "registro.csv"
    pry.registrar(ruta, pry.proyectar_mes(historia, "2026-06", 14), "2026-06", 14, "ambos")
    cierre = mes("2026-06", [600.0, 1200.0, 1800.0, 4400.0])         # explotó la S4
    t = pry.comparar_con_cierre(pry.leer_registro(ruta), cierre, "2026-06", "ambos")
    usada = t[t["usado"]].iloc[0]
    assert usada["semana"] == "S4" and usada["error_facturacion"] == pytest.approx(-25)
    assert usada["error_margen"] == pytest.approx(0, abs=1e-6)


def test_mod_proyecciones_condicion_de_entrada(sinteticos):
    assert modules.mod_proyecciones(sinteticos, "2026-09") is None
    r = pry.proyectar_mes(pry.diario_por_mes(sinteticos), "2026-09", 15)
    pry.registrar(cfg.DIR_PROYECCIONES / "registro.csv", r, "2026-09", 15,
                  modules._canal_de(sinteticos))
    s = modules.mod_proyecciones(sinteticos, "2026-09")
    assert s is not None and len(s.tablas["proyecciones"]) == len(r.todas)
