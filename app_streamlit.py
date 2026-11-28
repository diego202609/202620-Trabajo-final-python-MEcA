"""Tablero interactivo de veeduría ciudadana — A contra(luz): PAA vs. SECOP II (2022–2025).

Ejecución local desde la raíz del proyecto:
    streamlit run app_streamlit.py
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import streamlit as st

from src.config import (
    ARCHIVO_AUDITORIA_CALIDAD,
    ARCHIVO_DASH_CONCENTRACION,
    ARCHIVO_DASH_FRANJAS_CUANTIA,
    ARCHIVO_DASH_MODALIDADES,
    ARCHIVO_DASH_RESUMEN_ANUAL,
    ARCHIVO_DASH_RUBRO5_COMPARATIVA,
    ARCHIVO_DASH_RUBRO5_JSON,
    ARCHIVO_DASH_SEGMENTOS_UNSPSC,
    ARCHIVO_DASH_TOP_PROVEEDORES,
)
from src.visualizacion import (
    graficar_concentracion_hhi,
    graficar_contratacion_directa_entidades,
    graficar_distribucion_franjas_cuantia,
    graficar_ejecucion_por_anio,
    graficar_evolucion_tasa_ejecucion,
    graficar_planeado_vs_ejecutado_entidad,
    graficar_rubro5_antes_despues_ipc,
    graficar_rubro5_ejecucion_vs_duncan,
    graficar_top_brechas_unspsc,
)

st.set_page_config(
    page_title="A contra(luz) — Planeación PAA vs. Ejecución SECOP II",
    page_icon="🔎",
    layout="wide",
)


@st.cache_data(show_spinner=False)
def cargar_contratos_dashboard() -> dict[str, object]:
    """Carga únicamente los contratos validados de data/dashboard_data/ y auditoría JSON."""
    resumen = pd.read_csv(ARCHIVO_DASH_RESUMEN_ANUAL, dtype={"codigo_entidad": str})
    modalidades = pd.read_csv(ARCHIVO_DASH_MODALIDADES, dtype={"codigo_entidad": str})
    concentracion = pd.read_csv(ARCHIVO_DASH_CONCENTRACION, dtype={"codigo_entidad": str})
    top_prov = pd.read_csv(
        ARCHIVO_DASH_TOP_PROVEEDORES,
        dtype={"codigo_entidad": str, "id_proveedor_limpio": str},
    )
    segmentos = pd.read_csv(
        ARCHIVO_DASH_SEGMENTOS_UNSPSC,
        dtype={"codigo_entidad": str, "codigo_segmento": str},
    )
    franjas = pd.read_csv(ARCHIVO_DASH_FRANJAS_CUANTIA)
    rubro5_df = pd.read_csv(ARCHIVO_DASH_RUBRO5_COMPARATIVA, dtype={"codigo_entidad": str})
    auditoria = json.loads(ARCHIVO_AUDITORIA_CALIDAD.read_text(encoding="utf-8"))
    rubro5_json = (
        json.loads(ARCHIVO_DASH_RUBRO5_JSON.read_text(encoding="utf-8"))
        if ARCHIVO_DASH_RUBRO5_JSON.exists()
        else {}
    )
    return {
        "resumen": resumen,
        "modalidades": modalidades,
        "concentracion": concentracion,
        "top_proveedores": top_prov,
        "segmentos": segmentos,
        "franjas": franjas,
        "rubro5_df": rubro5_df,
        "auditoria": auditoria,
        "rubro5_json": rubro5_json,
    }


def formatear_mm(valor_cop: float) -> str:
    """Formatea valores en pesos colombianos a miles de millones ($ MM)."""
    return f"${valor_cop / 1e9:,.2f} MM"


def renderizar_app() -> None:
    """Construye el tablero ejecutivo interactivo de A contra(luz)."""
    datos = cargar_contratos_dashboard()
    df_resumen: pd.DataFrame = datos["resumen"]  # type: ignore[assignment]
    df_mod: pd.DataFrame = datos["modalidades"]  # type: ignore[assignment]
    df_conc: pd.DataFrame = datos["concentracion"]  # type: ignore[assignment]
    df_top_prov: pd.DataFrame = datos["top_proveedores"]  # type: ignore[assignment]
    df_seg: pd.DataFrame = datos["segmentos"]  # type: ignore[assignment]
    df_franjas: pd.DataFrame = datos["franjas"]  # type: ignore[assignment]
    df_rubro5: pd.DataFrame = datos["rubro5_df"]  # type: ignore[assignment]
    auditoria: dict = datos["auditoria"]  # type: ignore[assignment]
    rubro5_json: dict = datos["rubro5_json"]  # type: ignore[assignment]

    # --- Barra lateral de filtros ---
    st.sidebar.title("🔎 Filtros de Veeduría")
    todas_entidades = sorted(df_resumen["sigla_entidad"].unique().tolist())
    entidades_sel = st.sidebar.multiselect(
        "Entidades nacionales (nivel central):",
        options=todas_entidades,
        default=todas_entidades,
    )
    rango_anios = st.sidebar.slider(
        "Vigencias fiscales:",
        min_value=int(df_resumen["anio"].min()),
        max_value=int(df_resumen["anio"].max()),
        value=(2022, 2025),
        step=1,
    )
    modo_precios = st.sidebar.radio(
        "Expresión monetaria:",
        options=[
            "Pesos constantes de 2025 (ajustados por inflación IPC DANE)",
            "Pesos corrientes (valores nominales de cada año)",
        ],
        index=0,
    )
    usar_constantes_2025 = modo_precios.startswith("Pesos constantes")

    modo_paa = st.sidebar.radio(
        "Base del Plan Anual de Adquisiciones (PAA):",
        options=[
            "Ajustada (sin cuasi-duplicado atípico >= $50.000 millones)",
            "Bruta publicada en SECOP II",
        ],
        index=0,
    )
    usar_base_ajustada = modo_paa.startswith("Ajustada")

    st.sidebar.markdown("---")
    st.sidebar.caption(
        "**Grupo 3 — Trabajo final de Python (Uniandes 2026-II)**\n\n"
        "- Diego Andrés Niño Estupiñán (`201719748`)\n"
        "- Juan Sebastián Puerto Sanz (`201532975`)\n"
        "- Nathalia Alexandra Acero Pérez (`202524470`)"
    )

    if not entidades_sel:
        st.warning("Selecciona al menos una entidad en el panel izquierdo para visualizar indicadores.")
        return

    filtro_res = df_resumen[
        df_resumen["sigla_entidad"].isin(entidades_sel)
        & df_resumen["anio"].between(rango_anios[0], rango_anios[1])
    ].copy()
    filtro_mod = df_mod[
        df_mod["sigla_entidad"].isin(entidades_sel)
        & df_mod["anio"].between(rango_anios[0], rango_anios[1])
    ].copy()
    filtro_conc = df_conc[
        df_conc["sigla_entidad"].isin(entidades_sel)
        & df_conc["anio"].between(rango_anios[0], rango_anios[1])
    ].copy()
    filtro_seg = df_seg[
        df_seg["sigla_entidad"].isin(entidades_sel)
        & df_seg["anio"].between(rango_anios[0], rango_anios[1])
    ].copy()

    # --- Encabezado e hilo conductor ---
    st.title("A contra(luz): análisis y veeduría de la contratación pública en Colombia")
    st.markdown(
        "**Pregunta central:** *¿Qué tanto se desvía la contratación ejecutada en el Sistema Electrónico para la "
        "Contratación Pública (SECOP II) frente a lo planeado en el Plan Anual de Adquisiciones (PAA) entre 2022 y 2025 "
        "en seis entidades nacionales del nivel central (`ANCP`, `MinHacienda`, `MinAmbiente`, `MinEducación`, "
        "`MinCulturas` y `DNP`), y en qué entidades, modalidades, proveedores o categorías de bienes y servicios se "
        "concentra dicha desviación?*"
    )

    # --- Tarjetas KPI dinámicas ---
    if usar_constantes_2025:
        col_paa_kpi = (
            "valor_paa_ajustado_real_2025_cop"
            if usar_base_ajustada
            else "valor_paa_vigencia_real_2025_cop"
        )
        col_ejec_kpi = "valor_ejecutado_real_2025_cop"
        unidad_kpi = "COP constantes 2025"
    else:
        col_paa_kpi = (
            "valor_paa_vigencia_sin_dup_atipico" if usar_base_ajustada else "valor_paa_vigencia"
        )
        col_ejec_kpi = "valor_ejecutado"
        unidad_kpi = "COP corrientes"

    total_paa = float(filtro_res[col_paa_kpi].sum())
    total_ejec = float(filtro_res[col_ejec_kpi].sum())
    brecha_total = total_ejec - total_paa
    tasa_global = 100.0 * total_ejec / total_paa if total_paa > 0 else np.nan
    peso_directa_val = (
        100.0
        * float(filtro_res["valor_directa_cop"].sum())
        / max(float(filtro_res["valor_ejecutado"].sum()), 1.0)
    )
    duncan_medio = float(filtro_res["duncan_pct"].mean()) if not filtro_res.empty else np.nan

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric(f"Planeado PAA ({unidad_kpi})", formatear_mm(total_paa))
    k2.metric(
        f"Ejecutado SECOP II ({unidad_kpi})",
        formatear_mm(total_ejec),
        delta=f"{brecha_total / 1e9:+,.2f} MM vs. PAA",
    )
    k3.metric("Tasa de ejecución acumulada", f"{tasa_global:.1f}%")
    k4.metric("Peso contratación directa ($)", f"{peso_directa_val:.1f}%")
    k5.metric("Reasignación sectorial (Duncan)", f"{duncan_medio:.1f}%")

    # --- 4 Vistas tipo Dashboard Ejecutivo ---
    tabs = st.tabs(
        [
            "📊 1. Vista General Ejecutiva",
            "🏢 2. Proveedores, HHI y Sectores (UNSPSC)",
            "🔍 3. Calidad de Datos y Cuantías",
            "🤖 4. Mejoras con IA: Inflación y Duncan (Rubro 5)",
        ]
    )

    with tabs[0]:
        f1_izq, f1_der = st.columns(2)
        with f1_izq:
            st.plotly_chart(
                graficar_planeado_vs_ejecutado_entidad(
                    filtro_res,
                    usar_base_ajustada=usar_base_ajustada,
                    usar_precios_constantes_2025=usar_constantes_2025,
                ),
                width="stretch",
            )
            st.markdown(
                "**Hallazgo por entidad:** La brecha agregada no es uniforme; mientras **MinCulturas (`100,4%`)** y "
                "**DNP (`90,8%`)** ejecutan montos cercanos a su plan anual, **ANCP (`52,6%`)** y **MinHacienda (`58,3%`)** "
                "muestran las mayores subejecuciones relativas frente al presupuesto planeado."
            )
        with f1_der:
            st.plotly_chart(
                graficar_ejecucion_por_anio(
                    filtro_res,
                    usar_base_ajustada=usar_base_ajustada,
                    usar_precios_constantes_2025=usar_constantes_2025,
                ),
                width="stretch",
            )
            st.markdown(
                "**Hallazgo por año:** En 2023 se observa el pico más alto de contratación de la muestra (`$2.880 MM` corrientes; "
                "`$3.184 MM` constantes de 2025), impulsado por convenios de infraestructura educativa y capitalizaciones, "
                "mientras que 2024 exhibe la mayor brecha relativa frente a lo planeado (`73%`)."
            )

        f2_izq, f2_der = st.columns(2)
        with f2_izq:
            st.plotly_chart(
                graficar_evolucion_tasa_ejecucion(filtro_res, usar_base_ajustada=usar_base_ajustada),
                width="stretch",
            )
            st.markdown(
                "**Por qué hay tasas superiores al 100%:** El Plan Anual de Adquisiciones es indicativo y modificable "
                "(Decreto 1082 de 2015). Además, en SECOP II un contrato financiado con **vigencias futuras** registra su "
                "valor plurianual completo en el año de firma, lo que se suma a adiciones legales (Ley 80 de 1993, art. 40) "
                "y traslados presupuestales."
            )
        with f2_der:
            st.plotly_chart(graficar_contratacion_directa_entidades(filtro_res), width="stretch")
            st.markdown(
                "**Conteo vs. dinero en contratación directa:** Aunque cerca del 91,5% de los contratos se firman de manera "
                "directa (principalmente prestación de servicios profesionales), al medir por pesos comprometidos las "
                "licitaciones y selecciones competitivas recuperan protagonismo en **MinHacienda** (`37,2%` directa) y "
                "**MinCulturas** (`46,8%` directa)."
            )

        st.subheader("Detalle por modalidad de contratación y resumen anual")
        col_t1, col_t2 = st.columns([1.15, 1])
        with col_t1:
            resumen_mod = (
                filtro_mod.groupby("modalidad_homologada", as_index=False)
                .agg(
                    items_paa=("items_paa", "sum"),
                    planeado_mm=("valor_paa_ajustado_cop", lambda s: round(float(s.sum()) / 1e9, 2)),
                    contratos_ejec=("n_contratos_con_cuantia", "sum"),
                    ejecutado_mm=("valor_ejecutado_cop", lambda s: round(float(s.sum()) / 1e9, 2)),
                )
                .sort_values("ejecutado_mm", ascending=False)
                .rename(
                    columns={
                        "modalidad_homologada": "Modalidad de contratación",
                        "items_paa": "Ítems planeados (PAA)",
                        "planeado_mm": "Planeado ($ MM)",
                        "contratos_ejec": "Contratos ejecutados",
                        "ejecutado_mm": "Ejecutado ($ MM)",
                    }
                )
            )
            st.dataframe(resumen_mod, width="stretch", hide_index=True)
            st.caption(
                "Lectura de modalidades: la Contratación directa concentra el 65,1% del valor ejecutado, seguida por "
                "Régimen especial (15,4%) y Licitación pública / Acuerdos Marco de Precios (10,6%)."
            )
        with col_t2:
            tabla_anual_vista = (
                filtro_res[
                    [
                        "sigla_entidad",
                        "anio",
                        "pct_ejecucion_sobre_vigencia_sin_dup",
                        "pct_valor_contratacion_directa",
                        "hhi_proveedores",
                        "duncan_pct",
                    ]
                ]
                .sort_values(["anio", "sigla_entidad"], ascending=[False, True])
                .rename(
                    columns={
                        "sigla_entidad": "Entidad",
                        "anio": "Año",
                        "pct_ejecucion_sobre_vigencia_sin_dup": "Ejecución PAA (%)",
                        "pct_valor_contratacion_directa": "Directa en $ (%)",
                        "hhi_proveedores": "Índice HHI",
                        "duncan_pct": "Reasignación Duncan (%)",
                    }
                )
            )
            st.dataframe(tabla_anual_vista, width="stretch", hide_index=True)
            st.download_button(
                "⬇️ Descargar resumen Entidad × Año filtrado (CSV)",
                data=filtro_res.to_csv(index=False).encode("utf-8"),
                file_name="resumen_entidad_anio_filtrado.csv",
                mime="text/csv",
            )

    with tabs[1]:
        c_hhi, c_unspsc = st.columns([1, 1.15])
        with c_hhi:
            st.plotly_chart(graficar_concentracion_hhi(filtro_conc), width="stretch")
            st.markdown(
                "**Hallazgo de concentración (Índice Herfindahl-Hirschman, HHI):** Bajo los umbrales estándar de competencia "
                "(< 1.500 baja, 1.500–2.500 moderada, > 2.500 alta), **22 de las 24 combinaciones entidad-año** operan sin "
                "concentración excesiva. Los dos picos de 2023 (**MinEducación** con `HHI = 5.714,7` y **MinAmbiente** con "
                "`HHI = 2.716,2`) responden a grandes convenios con entidades articuladoras públicas y multilaterales (**FINDETER** y **PNUD**)."
            )
        with c_unspsc:
            top_n_seg = st.slider("Número de segmentos del Clasificador UNSPSC a mostrar:", 5, 15, 10)
            st.plotly_chart(
                graficar_top_brechas_unspsc(
                    filtro_seg,
                    top_n=top_n_seg,
                    usar_precios_constantes_2025=usar_constantes_2025,
                ),
                width="stretch",
            )
            st.markdown(
                "**Hallazgo sectorial (Clasificador de Bienes y Servicios — UNSPSC):** La subejecución se concentra en "
                "servicios profesionales y de gestión (`80`) y servicios financieros y de seguros (`84`), mientras que la "
                "ejecución supera lo planeado en construcción y edificación (`72`) y servicios educativos (`86`), señal de "
                "recomposición presupuestal hacia ejecución misional."
            )

        st.subheader("Top 10 contratistas adjudicados por entidad (2022–2025)")
        entidad_prov = st.selectbox(
            "Selecciona la entidad para inspeccionar sus mayores contratistas:",
            options=entidades_sel,
        )
        sub_prov = df_top_prov[df_top_prov["sigla_entidad"] == entidad_prov].copy()
        sub_prov["valor_total_mm"] = (sub_prov["valor_total_cop"] / 1e9).round(2)
        tabla_prov_vista = sub_prov[
            [
                "ranking_entidad",
                "nombre_proveedor",
                "n_contratos",
                "anios_activos",
                "valor_total_mm",
                "participacion_entidad_pct",
                "modalidad_frecuente",
            ]
        ].rename(
            columns={
                "ranking_entidad": "Puesto",
                "nombre_proveedor": "Proveedor adjudicado",
                "n_contratos": "Contratos",
                "anios_activos": "Años activos",
                "valor_total_mm": "Valor total ($ MM)",
                "participacion_entidad_pct": "Participación (%)",
                "modalidad_frecuente": "Modalidad frecuente",
            }
        )
        st.dataframe(
            tabla_prov_vista,
            width="stretch",
            hide_index=True,
            column_config={
                "Proveedor adjudicado": st.column_config.TextColumn("Proveedor adjudicado", width="large"),
                "Valor total ($ MM)": st.column_config.NumberColumn("Valor total ($ MM)", format="$%.2f MM"),
                "Participación (%)": st.column_config.NumberColumn("Participación (%)", format="%.2f%%"),
            },
        )
        prov_sel = st.selectbox(
            "Ver ficha completa de un proveedor (sin recorte de nombre):",
            options=tabla_prov_vista["Proveedor adjudicado"].tolist(),
        )
        fila_sel = tabla_prov_vista[tabla_prov_vista["Proveedor adjudicado"] == prov_sel].iloc[0]
        st.info(
            f"**Puesto #{int(fila_sel['Puesto'])} — {fila_sel['Proveedor adjudicado']}**: "
            f"`{int(fila_sel['Contratos'])}` contrato(s) en `{int(fila_sel['Años activos'])}` año(s) activo(s), "
            f"por **`${fila_sel['Valor total ($ MM)']:,.2f} MM`** (`{fila_sel['Participación (%)']:.2f}%` del gasto "
            f"de {entidad_prov}), mediante **{fila_sel['Modalidad frecuente']}**."
        )
        st.download_button(
            "⬇️ Descargar brechas por Segmento UNSPSC (CSV)",
            data=filtro_seg.to_csv(index=False).encode("utf-8"),
            file_name="brechas_segmento_unspsc_filtrado.csv",
            mime="text/csv",
        )

    with tabs[2]:
        a_paa = auditoria.get("paa_detalle", {})
        a_cont = auditoria.get("contratos_secop2", {})
        m1, m2, m3, m4 = st.columns(4)
        m1.metric(
            "Cruce UNSPSC a Clase (6 dígitos)",
            f"{a_paa.get('tasa_match_unspsc_clase_segmento_pct', 0):.2f}% PAA / "
            f"{a_cont.get('tasa_match_unspsc_clase_segmento_pct', 0):.2f}% Contratos",
        )
        m2.metric(
            "Modalidades PAA rescatadas",
            f"{a_paa.get('items_modalidad_recuperada_de_causal', 0):,} ítems",
        )
        m3.metric(
            "Contratos en $0 o cuantía simbólica",
            f"{a_cont.get('contratos_sin_cuantia_cero', 0):,} marcados",
        )
        m4.metric(
            "Cuasi-duplicado PAA controlado",
            f"{a_paa.get('posibles_duplicados_atipicos_50mm', 0)} ($333,54 MM)",
        )

        alcance_franja = st.selectbox(
            "Seleccionar alcance para la distribución en 7 franjas de cuantía:",
            options=["TODAS"] + entidades_sel,
            index=0,
        )
        st.plotly_chart(
            graficar_distribucion_franjas_cuantia(df_franjas, sigla_entidad=alcance_franja),
            width="stretch",
        )
        sub_franjas = df_franjas[df_franjas["sigla_entidad"] == alcance_franja].copy()
        sub_franjas["valor_mm"] = (sub_franjas["valor_total_cop"] / 1e9).round(2)
        st.dataframe(
            sub_franjas[
                [
                    "franja_cuantia",
                    "regla_cop",
                    "tratamiento_limpieza",
                    "n_contratos",
                    "pct_contratos",
                    "valor_mm",
                    "pct_valor",
                    "modalidad_predominante",
                ]
            ].rename(
                columns={
                    "franja_cuantia": "Franja de cuantía",
                    "regla_cop": "Regla en pesos (COP)",
                    "tratamiento_limpieza": "Tratamiento en limpieza",
                    "n_contratos": "Número de contratos",
                    "pct_contratos": "% Contratos",
                    "valor_mm": "Valor total ($ MM)",
                    "pct_valor": "% Dinero",
                    "modalidad_predominante": "Modalidad predominante",
                }
            ),
            width="stretch",
            hide_index=True,
        )
        st.markdown(
            "**Hallazgo de calidad y asimetría contractual:** No existen contratos negativos; los `951` registros en `$0` "
            "son principalmente **Acuerdos Marco de Precios** de Colombia Compra Eficiente (donde el gasto real ocurre luego "
            "en órdenes de compra) y los `13` valores `<= $1.000 COP` son parámetros simbólicos del sistema. En los "
            "contratos con cuantía real, **apenas el 2,8% de los contratos (> $1.000 millones) concentra el 75,4% de todo "
            "el dinero contratado**."
        )

    with tabs[3]:
        st.info(
            "**Guía rápida para leer estas dos gráficas:** "
            "(1) **Deflactar con el Índice de Precios al Consumidor (IPC) del DANE** significa convertir los pesos de "
            "`2022, 2023 y 2024` a poder adquisitivo equivalente de **2025** (corrigiendo `+20,8%` de inflación acumulada) "
            "para no mezclar pesos viejos más valiosos con pesos recientes. "
            "(2) El **Índice de Disimilitud de Duncan (eje Y)** mide qué porcentaje del dinero ejecutado (`0%` a `100%`) "
            "tendría que moverse entre categorías del Clasificador UNSPSC para replicar lo planeado; valores **`Y > 20%`** "
            "alertan que, aunque el monto total parezca cumplirse, hubo una reasignación interna alta entre rubros."
        )
        st.plotly_chart(graficar_rubro5_antes_despues_ipc(df_rubro5), width="stretch")
        st.markdown(
            "**Efecto de la Mejora #1 (Precios constantes 2025):** Al descontar la inflación, la subejecución acumulada "
            "de las 6 entidades se amplía de `-$1.563,73 MM` nominales a **`-$1.657,48 MM` reales (`-$93,75 MM` ocultos)**, "
            "y el supuesto estancamiento nominal de **DNP (`-2,4%`)** y **MinAmbiente (`-2,8%`)** se revela como una "
            "**caída real cercana al `-19,5%`** en su capacidad de compra."
        )

        st.plotly_chart(graficar_rubro5_ejecucion_vs_duncan(filtro_res), width="stretch")
        st.markdown(
            "**Efecto de la Mejora #2 (Índice de Duncan):** Queda en evidencia la compensación entre rubros: **MinCulturas** "
            "aparenta ejecutar casi exactamente su presupuesto total (`100,4%`), pero su Índice de Duncan promedia **`32,1%`** "
            "(hasta `45,1%` en 2023), y en **MinHacienda** alcanza **`40,3%`** promedio (`55,9%` en 2023)."
        )

        tabla_r5 = df_rubro5[
            [
                "nombre_entidad_corto",
                "brecha_nominal_mm",
                "brecha_real_2025_mm",
                "cambio_brecha_real_vs_nominal_mm",
                "crecimiento_ejec_nominal_2022_2025_pct",
                "crecimiento_ejec_real_2022_2025_pct",
                "duncan_promedio_pct",
                "duncan_max_pct",
            ]
        ].rename(
            columns={
                "nombre_entidad_corto": "Entidad / Alcance",
                "brecha_nominal_mm": "Brecha nominal ($ MM)",
                "brecha_real_2025_mm": "Brecha real 2025 ($ MM)",
                "cambio_brecha_real_vs_nominal_mm": "Ajuste inflación ($ MM)",
                "crecimiento_ejec_nominal_2022_2025_pct": "Crec. nominal 22→25 (%)",
                "crecimiento_ejec_real_2022_2025_pct": "Crec. real 22→25 (%)",
                "duncan_promedio_pct": "Duncan promedio (%)",
                "duncan_max_pct": "Duncan máximo (%)",
            }
        )
        st.dataframe(tabla_r5, width="stretch", hide_index=True)

        if rubro5_json:
            with st.expander("Ver Prompt literal enviado a la IA"):
                st.code(rubro5_json.get("prompt_enviado", ""), language="text")
            with st.expander("Ver Respuesta completa de la IA (sin recortes)"):
                st.markdown(rubro5_json.get("respuesta_ia_completa", ""))
            with st.expander("Ver Evaluación crítica del equipo (mejoras aceptadas vs. descartadas)"):
                st.markdown(rubro5_json.get("evaluacion_critica_equipo", ""))


if __name__ == "__main__":
    renderizar_app()
