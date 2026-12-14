import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from scipy.stats import t as student_t
from simulation import run_experiment

st.set_page_config(page_title="Simulation Analytics | Expedição", page_icon="📦", layout="wide")
st.title("📦 Simulation Analytics — Expedição logística")
st.caption("Simulação de eventos discretos · SimPy · análise estatística e experimentação operacional")

PRESETS = {
    "Cenário base": dict(n_cais=2, intervalo=20.0, carga=60.0, duracao=480.0),
    "Época baixa": dict(n_cais=2, intervalo=40.0, carga=60.0, duracao=480.0),
    "Operação de 45 min": dict(n_cais=2, intervalo=20.0, carga=45.0, duracao=480.0),
    "3 cais e operação de 45 min": dict(n_cais=3, intervalo=20.0, carga=45.0, duracao=480.0),
    "Época alta": dict(n_cais=3, intervalo=10.0, carga=45.0, duracao=480.0),
}

# Cenários do relatório são referências protegidas; apenas experiências podem ser eliminadas.
PROTECTED_SCENARIOS = tuple(PRESETS.keys())
if "saved" not in st.session_state: st.session_state.saved = {}  # experiências do utilizador
if "reference_results" not in st.session_state: st.session_state.reference_results = {}
if "last_result" not in st.session_state: st.session_state.last_result = None

with st.sidebar:
    st.header("Configuração")
    preset = st.selectbox("Carregar cenário", list(PRESETS) + ["Personalizado"])
    defaults = PRESETS.get(preset, PRESETS["Cenário base"])
    n_cais = st.number_input("Número de cais", 1, 20, int(defaults["n_cais"]), key=f"cais_{preset}")
    intervalo = st.number_input("Intervalo médio entre chegadas (min)", 0.1, 1000.0, float(defaults["intervalo"]), 0.5, key=f"intervalo_{preset}")
    carga = st.number_input("Tempo médio de operação (min)", 0.1, 1000.0, float(defaults["carga"]), 0.5, key=f"carga_{preset}")
    duracao = st.number_input("Duração do turno (min)", 30.0, 10000.0, float(defaults["duracao"]), 30.0, key=f"duracao_{preset}")
    modelo = st.selectbox("Modelo de chegadas/serviço", ["D/D/c", "M/D/c", "M/M/c"], index=2,
                          help="D = determinístico; M = exponencial (Markoviano).")
    n_rep = st.number_input("Replicações", 20, 2000, 20, 10)
    seed = st.number_input("Semente aleatória", 0, 999999, 42)
    run = st.button("▶ Executar simulação", type="primary", use_container_width=True)
    st.divider()
    st.caption("As alterações dos parâmetros são aplicadas quando executa novamente a simulação.")

if run:
    params = {"n_cais": int(n_cais), "intervalo": float(intervalo), "carga": float(carga), "duracao": float(duracao)}
    with st.spinner(f"A executar {n_rep} replicações independentes..."):
        metrics, detail, events, series = run_experiment(params, modelo, int(n_rep), int(seed))
    st.session_state.last_result = {"params": params, "modelo": modelo, "metrics": metrics,
                                    "detail": detail, "events": events, "series": series,
                                    "n_rep": int(n_rep), "seed": int(seed)}
    # Se a execução corresponde a um cenário do relatório, atualiza os seus resultados
    # sem alterar a configuração de referência nem permitir a sua eliminação.
    if preset in PROTECTED_SCENARIOS and params == PRESETS[preset]:
        st.session_state.reference_results[preset] = {
            "params": params.copy(), "modelo": modelo, "metrics": metrics.copy(),
            "n_rep": int(n_rep), "seed": int(seed)
        }
    st.success("Simulação concluída.")

res = st.session_state.last_result
if res is None:
    st.info("Escolhe os parâmetros na barra lateral e seleciona **Executar simulação**. Podes começar por carregar um dos cenários do relatório.")
    st.subheader("Cenários de referência do relatório")
    st.dataframe(pd.DataFrame([{"Cenário": k, "Cais": v['n_cais'], "Intervalo (min)": v['intervalo'],
                                "Operação (min)": v['carga'], "Turno (min)": v['duracao']} for k,v in PRESETS.items()]), hide_index=True, use_container_width=True)
    st.stop()

m = res["metrics"]
p = res["params"]
mean = m.mean(numeric_only=True); std = m.std(numeric_only=True, ddof=1).fillna(0)
traffic = (1 / p["intervalo"]) / (p["n_cais"] / p["carga"])
status = "Sobrecarga estrutural" if traffic >= 1 else ("Capacidade próxima do limite" if traffic >= .85 else "Capacidade teoricamente suficiente")
st.caption(f"Configuração ativa: **{res['modelo']}** · {p['n_cais']} cais · intervalo {p['intervalo']:g} min · operação {p['carga']:g} min · turno {p['duracao']:g} min · {res['n_rep']} replicações")

# Overview KPIs
st.subheader("1. Visão geral")
cols = st.columns(4)
for col, label, key, fmt in zip(cols,
    ["Viaturas expedidas (viaturas)", "Espera média (min)", "Fila média temporal (viaturas)", "Ocupação dos cais (%)"],
    ["expedidos", "espera_media_min", "fila_media_temporal", "ocupacao_pct"],
    [".1f", ".1f", ".2f", ".1f"]):
    col.metric(label, format(mean[key], fmt), f"DP {std[key]:.1f}" if key in std else None)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Chegadas (viaturas)", f"{mean['chegadas']:.1f} ± {std['chegadas']:.1f}")
c2.metric("Viaturas retidas (viaturas)", f"{mean['retidos']:.1f} ± {std['retidos']:.1f}")
c3.metric("Intensidade de tráfego (ρ, %)", f"{traffic*100:.1f}%")
c4.metric("Estado teórico", status)
if traffic >= 1:
    st.warning("ρ ≥ 100%: a procura média iguala ou excede a capacidade teórica. A fila tende a crescer, pelo que aumentar a duração do turno não resolve a insuficiência estrutural.")
else:
    st.success("ρ < 100%: existe capacidade média suficiente. Ainda assim, a variabilidade pode originar filas e esperas relevantes.")

# Statistical table and CI — units are carried by the indicator names.
st.subheader("2. Indicadores estatísticos")
labels = {
    "chegadas": "Chegadas (viaturas)",
    "expedidos": "Expedidos (viaturas)",
    "retidos": "Retidos (viaturas)",
    "espera_media_min": "Espera média (min)",
    "espera_max_min": "Espera máxima (min)",
    "espera_p90_min": "Percentil 90 da espera (min)",
    "espera_p95_min": "Percentil 95 da espera (min)",
    "fila_media_temporal": "Fila média temporal (viaturas)",
    "fila_maxima": "Fila máxima (viaturas)",
    "ocupacao_pct": "Ocupação dos cais (%)",
    "cais_todos_ocupados_pct": "Tempo com todos os cais ocupados (%)",
    "produtividade_h": "Produtividade (viaturas/h)",
}
rows = []
for key, label in labels.items():
    vals = m[key].astype(float)
    avg = vals.mean()
    sd = vals.std(ddof=1) if len(vals) > 1 else 0
    se = sd / np.sqrt(len(vals))
    tcrit = float(student_t.ppf(0.975, df=len(vals)-1)) if len(vals) > 1 else 0.0
    rows.append({"Indicador": label, "Média": avg, "Desvio-padrão": sd,
                 "IC 95% inferior": avg-tcrit*se, "IC 95% superior": avg+tcrit*se})
st.dataframe(pd.DataFrame(rows).round(2), hide_index=True, use_container_width=True)
st.caption("As unidades estão indicadas no nome de cada indicador. IC 95% calculado entre replicações, com distribuição t de Student e n−1 graus de liberdade.")

# Independent replication selection for each chart.
replication_ids = list(range(1, int(res["n_rep"]) + 1))
default_group_reps = replication_ids[:min(5, len(replication_ids))]
chart_key_suffix = f"{res['seed']}_{res['n_rep']}"

CHART_MODES = [
    "Média de todas as replicações",
    "Uma replicação individual",
    "Grupo de replicações individuais",
    "Média de um grupo de replicações",
]

def chart_replication_selection(chart_id: str):
    """Independent per-chart selector; the default is always the overall mean."""
    mode = st.selectbox(
        "Vista do gráfico",
        CHART_MODES,
        index=0,
        key=f"chart_mode_{chart_id}_{chart_key_suffix}",
        help=(
            "Por defeito, apresenta a média de todas as replicações. Também podes "
            "observar uma replicação, um grupo de replicações individuais ou a média de um grupo."
        ),
    )
    if mode == CHART_MODES[0]:
        return "mean_all", replication_ids
    if mode == CHART_MODES[1]:
        chosen = st.selectbox(
            "Replicação a observar", replication_ids,
            key=f"chart_single_{chart_id}_{chart_key_suffix}",
        )
        return "individual", [int(chosen)]
    if mode == CHART_MODES[2]:
        chosen = st.multiselect(
            "Replicações individuais a apresentar",
            options=replication_ids,
            default=default_group_reps,
            key=f"chart_group_{chart_id}_{chart_key_suffix}",
            help="Cada replicação é apresentada separadamente; os pontos identificam a sua origem.",
        )
        return "group_individual", sorted(chosen)
    chosen = st.multiselect(
        "Replicações a incluir na média",
        options=replication_ids,
        default=default_group_reps,
        key=f"chart_mean_group_{chart_id}_{chart_key_suffix}",
        help="É calculada uma média apenas com as replicações seleccionadas.",
    )
    return "mean_group", sorted(chosen)


def average_time_series(series_data: pd.DataFrame, selected_reps: list[int], duration: float):
    """Average right-continuous replication states on a common one-minute grid."""
    grid = np.arange(0.0, float(duration) + 1.0, 1.0)
    if len(grid) == 0 or grid[-1] < float(duration):
        grid = np.append(grid, float(duration))
    elif grid[-1] > float(duration):
        grid[-1] = float(duration)
    queue_values, busy_values = [], []
    for replication in selected_reps:
        one = series_data.loc[series_data["replicacao"] == replication].sort_values("tempo_min")
        if one.empty:
            continue
        times = one["tempo_min"].to_numpy(dtype=float)
        positions = np.searchsorted(times, grid, side="right") - 1
        positions = np.clip(positions, 0, len(one) - 1)
        queue_values.append(one["fila"].to_numpy(dtype=float)[positions])
        busy_values.append(one["cais_ocupados"].to_numpy(dtype=float)[positions])
    if not queue_values:
        return pd.DataFrame()
    return pd.DataFrame({
        "tempo_min": grid,
        "fila_media": np.mean(np.vstack(queue_values), axis=0),
        "cais_ocupados_medio": np.mean(np.vstack(busy_values), axis=0),
    })


def waits_for_replication(detail_data: pd.DataFrame, replication: int) -> pd.DataFrame:
    return detail_data.loc[
        (detail_data["replicacao"] == replication) & detail_data["espera_min"].notna()
    ].copy()


def make_wait_histogram_bins(wait_values_by_replication: dict[int, np.ndarray],
                             bin_width_min: float = 5.0,
                             zero_tolerance_min: float = 1e-9,
                             max_wait_for_bins: float | None = None):
    """Return common fixed-width bins and frequencies for every selected replication.

    Exact zero-wait observations are kept in a separate category so immediate
    service is not mixed with short, positive waiting times. Positive waits use
    right-closed intervals (0, 5], (5, 10], ... with a fixed 5-minute width.
    """
    if bin_width_min <= 0:
        raise ValueError("A largura dos intervalos tem de ser positiva.")

    clean_values = {}
    max_positive_wait = 0.0
    for replication, raw_values in wait_values_by_replication.items():
        values = np.asarray(raw_values, dtype=float)
        values = values[np.isfinite(values)]
        clean_values[replication] = values
        positive = values[values > zero_tolerance_min]
        if len(positive):
            max_positive_wait = max(max_positive_wait, float(np.max(positive)))

    if max_wait_for_bins is not None and np.isfinite(max_wait_for_bins):
        max_positive_wait = max(max_positive_wait, float(max_wait_for_bins))
    upper_limit = max(bin_width_min, float(np.ceil(max_positive_wait / bin_width_min) * bin_width_min))
    edges = np.arange(0.0, upper_limit + bin_width_min * 0.5, bin_width_min)
    if len(edges) < 2:
        edges = np.array([0.0, bin_width_min], dtype=float)

    interval_labels = ["Atendimento imediato (0 min)"] + [
        f"({lower:g}, {upper:g}] min" for lower, upper in zip(edges[:-1], edges[1:])
    ]

    counts_by_replication = {}
    for replication, values in clean_values.items():
        immediate_count = int(np.count_nonzero(np.abs(values) <= zero_tolerance_min))
        positive = values[values > zero_tolerance_min]
        interval_counts = [
            int(np.count_nonzero((positive > lower) & (positive <= upper)))
            for lower, upper in zip(edges[:-1], edges[1:])
        ]
        counts_by_replication[replication] = np.asarray(
            [immediate_count, *interval_counts], dtype=int
        )

    return interval_labels, counts_by_replication


st.subheader("3. Evolução operacional")
time_mode, time_reps = chart_replication_selection("time")
if time_reps:
    fig = go.Figure()
    if time_mode in ("mean_all", "mean_group"):
        averaged = average_time_series(res["series"], time_reps, p["duracao"])
        if not averaged.empty:
            n_averaged = len(time_reps)
            view_label = "todas as replicações" if time_mode == "mean_all" else "replicações seleccionadas"
            fig.add_trace(go.Scatter(
                x=averaged["tempo_min"], y=averaged["fila_media"],
                mode="lines", name="Fila média",
                line=dict(color="#1f77b4", width=2.8), line_shape="hv",
                hovertemplate=(
                    f"Média de {n_averaged} {view_label}<br>Tempo: %{{x:.0f}} min<br>"
                    "Fila média: %{y:.2f} viaturas<extra></extra>"
                ),
            ))
            fig.add_trace(go.Scatter(
                x=averaged["tempo_min"], y=averaged["cais_ocupados_medio"],
                mode="lines", name="Cais ocupados (média)",
                line=dict(color="#e67e22", width=2.5, dash="dash"), line_shape="hv",
                yaxis="y2",
                hovertemplate=(
                    f"Média de {n_averaged} {view_label}<br>Tempo: %{{x:.0f}} min<br>"
                    "Cais ocupados: %{y:.2f}<extra></extra>"
                ),
            ))
            st.caption(
                f"Vista agregada: média de {n_averaged} replicações. "
                "Os estados foram alinhados numa grelha temporal de 1 minuto."
            )
    else:
        palette = px.colors.qualitative.Dark24
        for idx, replication in enumerate(time_reps):
            s = res["series"].loc[res["series"]["replicacao"] == replication].copy()
            if s.empty:
                continue
            color = palette[idx % len(palette)]
            rep_custom = np.full(len(s), replication)
            fig.add_trace(go.Scatter(
                x=s["tempo_min"], y=s["fila"], mode="lines+markers",
                name=f"Fila · Rep. {replication}", legendgroup=f"rep_{replication}",
                line=dict(color=color, width=2.2), line_shape="hv", marker=dict(size=3),
                customdata=rep_custom,
                hovertemplate="Replicação %{customdata}<br>Tempo: %{x:.2f} min<br>Viaturas em fila: %{y}<extra></extra>",
            ))
            fig.add_trace(go.Scatter(
                x=s["tempo_min"], y=s["cais_ocupados"], mode="lines+markers",
                name=f"Cais ocupados · Rep. {replication}", legendgroup=f"rep_{replication}",
                line=dict(color=color, width=2, dash="dash"), line_shape="hv", marker=dict(size=3),
                yaxis="y2", customdata=rep_custom,
                hovertemplate="Replicação %{customdata}<br>Tempo: %{x:.2f} min<br>Cais ocupados: %{y}<extra></extra>",
            ))
    if fig.data:
        fig.update_layout(
            xaxis_title="Tempo de simulação (min)",
            yaxis=dict(title="Viaturas em fila (viaturas)", rangemode="tozero"),
            yaxis2=dict(title="Cais ocupados (n.º)", overlaying="y", side="right", range=[0, p["n_cais"]+0.5]),
            legend=dict(orientation="h", y=1.12), height=470, margin=dict(t=45),
            hovermode="closest",
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Não existem séries temporais para as replicações seleccionadas.")
else:
    st.info("Selecciona pelo menos uma replicação para construir a média do grupo.")

st.subheader("4. Distribuição dos tempos de espera")
st.caption(
    "Cada gráfico tem uma selecção independente. Nas vistas individuais, os pontos identificam "
    "a replicação e a viatura; nas vistas médias, são apresentados resumos agregados."
)
hist_col, box_col = st.columns(2)
with hist_col:
    hist_mode, hist_reps = chart_replication_selection("hist")
    if hist_reps:
        selected_waits = {
            replication: waits_for_replication(res["detail"], replication)["espera_min"].to_numpy(dtype=float)
            for replication in hist_reps
        }
        has_wait_observations = any(
            np.isfinite(values).any() for values in selected_waits.values()
        )
        if has_wait_observations:
            # Every replication uses the same zero origin and fixed 5-minute
            # positive intervals. A dedicated zero category distinguishes
            # immediate service from a short but positive wait.
            all_recorded_waits = pd.to_numeric(res["detail"]["espera_min"], errors="coerce").to_numpy(dtype=float)
            all_recorded_waits = all_recorded_waits[np.isfinite(all_recorded_waits)]
            max_wait_in_experiment = (
                float(np.max(all_recorded_waits[all_recorded_waits > 1e-9]))
                if np.any(all_recorded_waits > 1e-9) else 0.0
            )
            interval_labels, counts_by_rep = make_wait_histogram_bins(
                selected_waits, bin_width_min=5.0, max_wait_for_bins=max_wait_in_experiment
            )
            hist_fig = go.Figure()
            if hist_mode in ("mean_all", "mean_group"):
                count_matrix = np.vstack([counts_by_rep[replication] for replication in hist_reps])
                mean_counts = np.mean(count_matrix, axis=0)
                n_averaged = len(hist_reps)
                hist_fig.add_trace(go.Bar(
                    x=interval_labels,
                    y=mean_counts,
                    name="Frequência média",
                    marker_color="#1f77b4",
                    hovertemplate=(
                        "Intervalo de espera: %{x}<br>"
                        "Viaturas por replicação (média): %{y:.2f}<br>"
                        f"Replicações incluídas: {n_averaged}<extra></extra>"
                    ),
                ))
                hist_title = "Histograma médio das esperas"
                hist_y_title = "Viaturas por replicação (média)"
            else:
                palette = px.colors.qualitative.Dark24
                for idx, replication in enumerate(hist_reps):
                    hist_fig.add_trace(go.Bar(
                        x=interval_labels,
                        y=counts_by_rep[replication],
                        name=f"Replicação {replication}",
                        marker_color=palette[idx % len(palette)],
                        opacity=0.48,
                        hovertemplate=(
                            f"Replicação {replication}<br>"
                            "Intervalo de espera: %{x}<br>"
                            "Viaturas: %{y}<extra></extra>"
                        ),
                    ))
                hist_fig.update_layout(barmode="overlay")
                hist_title = "Histograma das esperas por replicação"
                hist_y_title = "Número de viaturas (viaturas)"

            hist_fig.update_layout(
                title=hist_title,
                xaxis_title="Intervalo do tempo de espera",
                yaxis_title=hist_y_title,
                height=440,
                legend_title="Replicação" if hist_mode not in ("mean_all", "mean_group") else None,
                xaxis=dict(type="category", tickangle=-35, automargin=True,
                           categoryorder="array", categoryarray=interval_labels),
                yaxis=dict(rangemode="tozero"),
            )
            st.caption(
                "Os tempos exactamente iguais a 0 min (atendimento imediato) têm uma classe própria. "
                "As esperas positivas usam intervalos fixos de 5 minutos: (0, 5], (5, 10], etc., "
                "iguais para todas as replicações seleccionadas."
            )
            st.plotly_chart(hist_fig, use_container_width=True)
        else:
            st.info("As replicações seleccionadas não registaram tempos de espera.")
    else:
        st.info("Selecciona pelo menos uma replicação para construir a média do histograma.")

with box_col:
    box_mode, box_reps = chart_replication_selection("box")
    if box_reps:
        box_fig = go.Figure()
        any_waits = False
        if box_mode in ("mean_all", "mean_group"):
            wait_arrays = [
                waits_for_replication(res["detail"], replication)["espera_min"].to_numpy(dtype=float)
                for replication in box_reps
            ]
            wait_arrays = [values for values in wait_arrays if len(values)]
            if wait_arrays:
                # Average the per-replication quantile curves; do not pool all
                # observations, which would weight replications unequally.
                quantile_grid = np.linspace(0.0, 1.0, 101)
                quantile_curves = np.vstack([
                    np.quantile(values, quantile_grid) for values in wait_arrays
                ])
                mean_quantiles = np.mean(quantile_curves, axis=0)
                q1, median, q3 = np.quantile(mean_quantiles, [0.25, 0.5, 0.75])
                lower_whiskers, upper_whiskers = [], []
                for values in wait_arrays:
                    one_q1, one_q3 = np.quantile(values, [0.25, 0.75])
                    iqr = one_q3 - one_q1
                    lower_candidates = values[values >= one_q1 - 1.5 * iqr]
                    upper_candidates = values[values <= one_q3 + 1.5 * iqr]
                    lower_whiskers.append(float(np.min(lower_candidates)) if len(lower_candidates) else float(np.min(values)))
                    upper_whiskers.append(float(np.max(upper_candidates)) if len(upper_candidates) else float(np.max(values)))
                n_averaged = len(wait_arrays)
                box_fig.add_trace(go.Box(
                    x=[f"Média de {n_averaged} replicações"],
                    name=f"Média de {n_averaged} replicações",
                    q1=[float(q1)], median=[float(median)], q3=[float(q3)],
                    lowerfence=[float(np.mean(lower_whiskers))],
                    upperfence=[float(np.mean(upper_whiskers))],
                    boxpoints=False, fillcolor="rgba(31,119,180,0.28)",
                    line=dict(color="#1f77b4", width=2),
                    hovertemplate=(
                        f"Resumo médio de {n_averaged} replicações<br>"
                        f"Q1 médio: {q1:.2f} min<br>Mediana média: {median:.2f} min<br>"
                        f"Q3 médio: {q3:.2f} min<extra></extra>"
                    ),
                ))
                any_waits = True
        else:
            palette = px.colors.qualitative.Dark24
            for idx, replication in enumerate(box_reps):
                d = waits_for_replication(res["detail"], replication)
                if d.empty:
                    continue
                any_waits = True
                custom = np.column_stack((
                    np.full(len(d), replication, dtype=int),
                    d["viatura"].astype(str).to_numpy(),
                ))
                color = palette[idx % len(palette)]
                box_fig.add_trace(go.Box(
                    y=d["espera_min"], name=f"Replicação {replication}",
                    boxpoints="all", jitter=0.38, pointpos=0,
                    marker=dict(color=color, size=5, opacity=0.75),
                    line=dict(color=color), customdata=custom,
                    hovertemplate="Replicação %{customdata[0]}<br>Viatura %{customdata[1]}<br>Espera: %{y:.2f} min<extra></extra>",
                ))
        if any_waits:
            box_fig.update_layout(
                title="Boxplot médio das esperas" if box_mode in ("mean_all", "mean_group") else "Boxplot das esperas por replicação",
                xaxis_title="Grupo de replicações" if box_mode in ("mean_all", "mean_group") else "Replicação",
                yaxis_title="Tempo de espera (min)", height=440, showlegend=False,
            )
            st.plotly_chart(box_fig, use_container_width=True)
            if box_mode in ("mean_all", "mean_group"):
                st.caption("Os quartis e os extremos são médias dos resumos calculados nas replicações com tempos de espera registados; não são observações individuais.")
        else:
            st.info("As replicações seleccionadas não registaram tempos de espera.")
    else:
        st.info("Selecciona pelo menos uma replicação para construir a média do boxplot.")

# Saved scenarios — referências protegidas + experiências elimináveis
st.subheader("5. Comparação de cenários")
st.markdown("**Cenários de referência do relatório** — configurações protegidas; não podem ser eliminadas nem substituídas por experiências.")
ref_rows = [{"Cenário": name, "Estado": "Resultados disponíveis" if name in st.session_state.reference_results else "A aguardar execução",
             "Cais": cfg["n_cais"], "Intervalo (min)": cfg["intervalo"],
             "Operação (min)": cfg["carga"], "Turno (min)": cfg["duracao"]}
            for name, cfg in PRESETS.items()]
st.dataframe(pd.DataFrame(ref_rows), hide_index=True, use_container_width=True)

with st.form("save_scenario"):
    scenario_name = st.text_input("Nome para guardar uma experiência", value="Nova experiência")
    save = st.form_submit_button("Guardar resultados desta experiência")
if save:
    clean_name = scenario_name.strip()
    if not clean_name:
        st.error("Indica um nome para a experiência.")
    elif clean_name in PROTECTED_SCENARIOS:
        st.error("Esse nome pertence a um cenário protegido do relatório. Escolhe outro nome.")
    else:
        st.session_state.saved[clean_name] = {"params":p.copy(), "modelo":res["modelo"],
                                             "metrics":m.copy(), "n_rep":res["n_rep"], "seed":res["seed"]}
        st.success(f"Experiência '{clean_name}' guardada nesta sessão.")

if st.session_state.saved:
    st.markdown("**Experiências criadas** — estas podem ser eliminadas.")
    del_col, btn_col = st.columns([3,1])
    with del_col:
        delete_name = st.selectbox("Selecionar experiência a eliminar", list(st.session_state.saved.keys()), key="delete_experiment")
    with btn_col:
        st.write("")
        st.write("")
        if st.button("🗑️ Eliminar", key="delete_experiment_btn", use_container_width=True):
            st.session_state.saved.pop(delete_name, None)
            st.rerun()

# Construir conjunto de cenários com resultados disponíveis para comparação.
scenarios_for_compare = {}
for name, item in st.session_state.reference_results.items():
    scenarios_for_compare[name] = item
for name, item in st.session_state.saved.items():
    scenarios_for_compare[name] = item

if scenarios_for_compare:
    compare=[]
    for name,item in scenarios_for_compare.items():
        row={"Cenário":name,"Tipo":"Referência" if name in PROTECTED_SCENARIOS else "Experiência",
             "Modelo":item["modelo"],"Cais":item["params"]["n_cais"],
             "Intervalo (min)":item["params"]["intervalo"],"Operação (min)":item["params"]["carga"],
             "ρ (%)":100*(1/item["params"]["intervalo"])/(item["params"]["n_cais"]/item["params"]["carga"])}
        for k in ["expedidos","espera_media_min","fila_media_temporal","ocupacao_pct"]:
            row[labels[k]]=item["metrics"][k].mean()
        compare.append(row)
    comp=pd.DataFrame(compare)
    st.markdown("**Resultados disponíveis para comparação**")
    st.dataframe(comp.round(2), hide_index=True, use_container_width=True)
    if len(scenarios_for_compare) >= 2:
        metric_choice = st.selectbox("Indicador para comparar", ["espera_media_min", "expedidos", "fila_media_temporal", "ocupacao_pct"],
                                     format_func=lambda x: labels[x])
        available_compare_reps = sorted({
            int(rep) for item in scenarios_for_compare.values()
            for rep in item["metrics"]["replicacao"].dropna().unique()
        })
        compare_mode = st.selectbox(
            "Vista das replicações na comparação",
            CHART_MODES,
            index=0,
            key=f"scenario_compare_mode_{metric_choice}",
            help="Por defeito, compara a média de todas as replicações de cada cenário.",
        )
        if compare_mode == CHART_MODES[0]:
            selected_compare_reps = None
        elif compare_mode == CHART_MODES[1]:
            chosen_compare_rep = st.selectbox(
                "Replicação a comparar", available_compare_reps,
                key=f"scenario_compare_single_{metric_choice}",
            )
            selected_compare_reps = [int(chosen_compare_rep)]
        else:
            default_compare_group = available_compare_reps[:min(5, len(available_compare_reps))]
            selected_compare_reps = st.multiselect(
                "Replicações a incluir",
                options=available_compare_reps,
                default=default_compare_group,
                key=f"scenario_compare_group_{metric_choice}_{compare_mode}",
            )

        chart_data = []
        for name, item in scenarios_for_compare.items():
            scenario_metrics = item["metrics"].copy()
            if selected_compare_reps is not None:
                scenario_metrics = scenario_metrics.loc[
                    scenario_metrics["replicacao"].isin(selected_compare_reps)
                ]
            for _, metric_row in scenario_metrics.iterrows():
                chart_data.append({
                    "Cenário": name,
                    "Valor": float(metric_row[metric_choice]),
                    "Replicação": int(metric_row["replicacao"]),
                })
        chart_data_df = pd.DataFrame(chart_data)
        if not chart_data_df.empty:
            if compare_mode in (CHART_MODES[0], CHART_MODES[3]):
                averaged_compare = chart_data_df.groupby("Cenário", as_index=False).agg(
                    Valor=("Valor", "mean"),
                    **{"N.º de replicações": ("Replicação", "nunique")},
                )
                compare_fig = px.bar(
                    averaged_compare, x="Cenário", y="Valor", color="Cenário",
                    hover_data={"N.º de replicações": True, "Valor": ":.2f"},
                    color_discrete_sequence=px.colors.qualitative.Bold,
                    title=("Média entre todas as replicações" if compare_mode == CHART_MODES[0]
                           else "Média do grupo de replicações seleccionado") + f" — {labels[metric_choice]}",
                )
            elif compare_mode == CHART_MODES[1]:
                compare_fig = px.scatter(
                    chart_data_df, x="Cenário", y="Valor", color="Cenário",
                    hover_data={"Replicação": True, "Valor": ":.2f"},
                    color_discrete_sequence=px.colors.qualitative.Bold,
                    title=f"Replicação {selected_compare_reps[0]} — {labels[metric_choice]}",
                )
            else:
                compare_fig = px.box(
                    chart_data_df, x="Cenário", y="Valor", color="Cenário", points="all",
                    hover_data={"Replicação": True, "Valor": ":.2f"},
                    color_discrete_sequence=px.colors.qualitative.Bold,
                    title=f"Replicações individuais — {labels[metric_choice]}",
                )
            compare_fig.update_yaxes(title=labels[metric_choice])
            st.plotly_chart(compare_fig, use_container_width=True)
        else:
            st.info("Não há replicações em comum com a selecção efectuada.")
    else:
        st.caption("Executa ou guarda pelo menos mais um cenário para comparar resultados.")
else:
    st.caption("Executa os cenários de referência ou guarda experiências para construir uma comparação lado a lado.")

# Export
st.subheader("6. Exportação")
st.markdown("Escolhe as replicações que pretendes exportar. A selecção é aplicada aos três ficheiros CSV.")
replication_ids = list(range(1, int(res["n_rep"]) + 1))
export_mode = st.radio(
    "O que pretendes exportar?",
    [
        "Uma replicação individual",
        "Todas as replicações (dados individuais)",
        "Um grupo de replicações (dados individuais)",
        "Média do grupo seleccionado",
    ],
    horizontal=True,
    key="export_mode",
)

if export_mode == "Uma replicação individual":
    chosen_replications = [st.selectbox("Replicação", replication_ids, index=0, key=f"export_single_rep_{res['n_rep']}")]
elif export_mode == "Todas as replicações (dados individuais)":
    chosen_replications = replication_ids
    st.caption(f"Serão exportados os registos individuais das {len(chosen_replications)} replicações.")
else:
    default_group = replication_ids[:min(5, len(replication_ids))]
    chosen_replications = st.multiselect(
        "Replicações a incluir no grupo",
        options=replication_ids,
        default=default_group,
        key=f"export_group_reps_{res['n_rep']}",
        help="Podes seleccionar uma parte das replicações ou todas. Na opção de média, a agregação é calculada apenas sobre as replicações seleccionadas.",
    )

valid_export = len(chosen_replications) > 0
if not valid_export:
    st.warning("Selecciona pelo menos uma replicação para preparar os ficheiros.")
else:
    chosen_replications = sorted(chosen_replications)
    selected_metrics = m.loc[m["replicacao"].isin(chosen_replications)].copy()
    selected_details = res["detail"].loc[res["detail"]["replicacao"].isin(chosen_replications)].copy()
    if "concluida_no_turno" in selected_details:
        selected_details["retida_no_turno"] = ~selected_details["concluida_no_turno"].fillna(False).astype(bool)
    else:
        selected_details["retida_no_turno"] = pd.Series(dtype=bool)
    selected_events = res["events"].loc[res["events"]["replicacao"].isin(chosen_replications)].copy()

    if export_mode == "Uma replicação individual":
        selection_label = f"Replicação {chosen_replications[0]}"
        filename_prefix = f"replicacao_{chosen_replications[0]}"
    elif export_mode == "Todas as replicações (dados individuais)":
        selection_label = f"Todas as {len(chosen_replications)} replicações"
        filename_prefix = f"todas_as_{len(chosen_replications)}_replicacoes"
    elif export_mode == "Média do grupo seleccionado":
        selection_label = f"Média de {len(chosen_replications)} replicações"
        filename_prefix = f"media_{len(chosen_replications)}_replicacoes"
    else:
        selection_label = f"Grupo de {len(chosen_replications)} replicações"
        filename_prefix = f"grupo_{len(chosen_replications)}_replicacoes"

    is_average = export_mode == "Média do grupo seleccionado"
    st.caption(f"Selecção activa: **{selection_label}** · IDs: {', '.join(map(str, chosen_replications))}")
    if is_average and len(chosen_replications) == 1:
        st.info("A média de uma única replicação coincide com os respectivos valores individuais. Para uma agregação estatística, selecciona pelo menos duas.")

    def summarise_values(values):
        values = pd.to_numeric(pd.Series(values), errors="coerce").dropna()
        return {
            "Média entre replicações (unidade do indicador)": float(values.mean()) if len(values) else np.nan,
            "Desvio-padrão entre replicações (unidade do indicador)": float(values.std(ddof=1)) if len(values) > 1 else (0.0 if len(values) == 1 else np.nan),
            "Mínimo (unidade do indicador)": float(values.min()) if len(values) else np.nan,
            "Máximo (unidade do indicador)": float(values.max()) if len(values) else np.nan,
            "Replicações válidas (n.º)": int(len(values)),
        }

    if is_average:
        replication_ids_text = ", ".join(map(str, chosen_replications))
        # KPIs: average each indicator across the selected replications.
        kpi_rows = []
        numeric_kpis = [col for col in selected_metrics.select_dtypes(include=np.number).columns if col != "replicacao"]
        for col in numeric_kpis:
            row = {"Indicador": labels.get(col, col),
                   "Replicações incluídas": replication_ids_text,
                   **summarise_values(selected_metrics[col])}
            kpi_rows.append(row)
        kpi_export = pd.DataFrame(kpi_rows)

        # Vehicle records do not have one-to-one identities across stochastic runs.
        # Summarise each replication first, then average those replication-level values.
        vehicle_replication_rows = []
        for replication in chosen_replications:
            d = selected_details.loc[selected_details["replicacao"] == replication]
            waits_rep = pd.to_numeric(d["espera_min"], errors="coerce").dropna() if "espera_min" in d else pd.Series(dtype=float)
            service_rep = pd.to_numeric(d["duracao_carga_min"], errors="coerce").dropna() if "duracao_carga_min" in d else pd.Series(dtype=float)
            completed_rep = d["concluida_no_turno"].fillna(False).astype(bool) if "concluida_no_turno" in d else pd.Series(dtype=bool)
            vehicle_replication_rows.append({
                "replicacao": replication,
                "Viaturas chegadas (viaturas)": len(d),
                "Viaturas que iniciaram carga (viaturas)": int(d["inicio_carga_min"].notna().sum()) if "inicio_carga_min" in d else 0,
                "Viaturas expedidas (viaturas)": int(completed_rep.sum()),
                "Viaturas retidas (viaturas)": len(d) - int(completed_rep.sum()),
                "Espera média (min)": waits_rep.mean() if len(waits_rep) else np.nan,
                "Mediana da espera (min)": waits_rep.median() if len(waits_rep) else np.nan,
                "Desvio-padrão das esperas na replicação (min)": waits_rep.std(ddof=1) if len(waits_rep) > 1 else (0.0 if len(waits_rep) == 1 else np.nan),
                "Percentil 90 da espera (min)": waits_rep.quantile(0.90) if len(waits_rep) else np.nan,
                "Percentil 95 da espera (min)": waits_rep.quantile(0.95) if len(waits_rep) else np.nan,
                "Espera máxima (min)": waits_rep.max() if len(waits_rep) else np.nan,
                "Duração média das cargas concluídas (min)": service_rep.mean() if len(service_rep) else np.nan,
            })
        vehicle_replication_metrics = pd.DataFrame(vehicle_replication_rows)
        vehicle_summary_rows = []
        for col in [c for c in vehicle_replication_metrics.columns if c != "replicacao"]:
            vehicle_summary_rows.append({"Indicador": col,
                                         "Replicações incluídas": replication_ids_text,
                                         **summarise_values(vehicle_replication_metrics[col])})
        vehicle_export = pd.DataFrame(vehicle_summary_rows)

        # Events have no meaningful row-by-row average. Export mean event counts and
        # mean event timing per replication, grouped by event type.
        event_summary_rows = []
        if not selected_events.empty:
            for event_type in sorted(selected_events["evento"].dropna().unique()):
                ev = selected_events.loc[selected_events["evento"] == event_type]
                counts = ev.groupby("replicacao").size().reindex(chosen_replications, fill_value=0)
                mean_times = ev.groupby("replicacao")["tempo_min"].mean().reindex(chosen_replications)
                p95_times = ev.groupby("replicacao")["tempo_min"].quantile(0.95).reindex(chosen_replications)
                event_summary_rows.append({
                    "Tipo de evento": event_type,
                    "Replicações incluídas": replication_ids_text,
                    "Eventos por replicação (eventos) — média": counts.mean(),
                    "Eventos por replicação (eventos) — DP": counts.std(ddof=1) if len(counts) > 1 else 0.0,
                    "Tempo médio de ocorrência (min) — média entre replicações": mean_times.mean(),
                    "Tempo médio de ocorrência (min) — DP entre replicações": mean_times.std(ddof=1) if mean_times.count() > 1 else (0.0 if mean_times.count() == 1 else np.nan),
                    "P95 do momento de ocorrência (min) — média entre replicações": p95_times.mean(),
                    "P95 do momento de ocorrência (min) — DP entre replicações": p95_times.std(ddof=1) if p95_times.count() > 1 else (0.0 if p95_times.count() == 1 else np.nan),
                    "Replicações (n.º)": len(chosen_replications),
                })
        event_export = pd.DataFrame(event_summary_rows)
    else:
        # Raw records retain the replication number, so several runs can be filtered later.
        kpi_export = selected_metrics
        vehicle_export = selected_details
        event_export = selected_events

    # Put measurement units in column headings (not in individual cells).
    kpi_column_names = {
        "replicacao": "Replicação",
        "modelo": "Modelo",
        "chegadas": "Chegadas (viaturas)",
        "expedidos": "Expedidos (viaturas)",
        "retidos": "Retidos (viaturas)",
        "espera_media_min": "Espera média (min)",
        "espera_max_min": "Espera máxima (min)",
        "espera_p90_min": "Percentil 90 da espera (min)",
        "espera_p95_min": "Percentil 95 da espera (min)",
        "fila_media_temporal": "Fila média temporal (viaturas)",
        "fila_maxima": "Fila máxima (viaturas)",
        "ocupacao_pct": "Ocupação dos cais (%)",
        "cais_todos_ocupados_pct": "Tempo com todos os cais ocupados (%)",
        "produtividade_h": "Produtividade (viaturas/h)",
    }
    vehicle_column_names = {
        "replicacao": "Replicação",
        "viatura": "ID da viatura",
        "chegada_min": "Chegada (min)",
        "inicio_carga_min": "Início da carga (min)",
        "fim_carga_min": "Fim da carga (min)",
        "espera_min": "Espera (min)",
        "duracao_carga_min": "Duração da carga (min)",
        "concluida_no_turno": "Concluída no turno?",
        "retida_no_turno": "Retida no turno?",
    }
    event_column_names = {
        "replicacao": "Replicação",
        "tempo_min": "Tempo do evento (min)",
        "evento": "Tipo de evento",
        "viatura": "ID da viatura",
        "fila": "Viaturas em fila (viaturas)",
        "cais_ocupados": "Cais ocupados (n.º)",
        "chegada_min": "Chegada da viatura (min)",
        "inicio_min": "Início da carga (min)",
        "fim_min": "Fim da carga (min)",
        "espera_min": "Espera até ao início da carga (min)",
        "duracao_carga_min": "Duração da carga (min)",
    }
    kpi_export = kpi_export.rename(columns=kpi_column_names)
    vehicle_export = vehicle_export.rename(columns=vehicle_column_names)
    event_export = event_export.rename(columns=event_column_names)

    # In individual-data exports, put the replication identifier first for filtering.
    def replication_first(dataframe):
        if "Replicação" in dataframe.columns:
            return dataframe[["Replicação"] + [c for c in dataframe.columns if c != "Replicação"]]
        return dataframe

    kpi_export = replication_first(kpi_export)
    vehicle_export = replication_first(vehicle_export)
    event_export = replication_first(event_export)

    st.caption(
        "Na opção **Média**, os KPIs são resumidos entre replicações. Para viaturas e eventos, "
        "que não têm correspondência directa entre execuções, são exportados resumos estatísticos "
        "por replicação — nunca uma média artificial de linhas sem correspondência. "
        "As unidades encontram-se nos cabeçalhos das colunas; os valores permanecem numéricos."
    )

    # Preview tables before the user decides to download the CSV files.
    st.markdown("**Pré-visualização dos ficheiros** — abre cada painel para consultar a tabela que será descarregada.")
    preview_cols = st.columns(3)
    preview_specs = [
        (preview_cols[0], "KPIs", kpi_export,
         "Indicadores por replicação ou resumo estatístico do grupo seleccionado. As unidades estão no nome de cada indicador/coluna."),
        (preview_cols[1], "Viaturas", vehicle_export,
         "Registos individuais de cada viatura (ou resumo por replicação, no modo Média), incluindo chegadas, início/fim da carga e espera."),
        (preview_cols[2], "Eventos", event_export,
         "Cronologia dos eventos da simulação (ou resumo por tipo de evento e replicação, no modo Média), com fila e cais ocupados."),
    ]
    for col, title, dataframe, description in preview_specs:
        with col:
            with st.expander(f"Pré-visualizar CSV — {title}"):
                st.caption(description)
                st.caption(f"Dimensão: {len(dataframe):,} linhas × {len(dataframe.columns)} colunas.")
                preview_limit = 150
                if len(dataframe) > preview_limit:
                    show_all_rows = st.checkbox(
                        "Mostrar a tabela completa",
                        value=False,
                        key=f"preview_all_{title}_{chart_key_suffix}",
                        help="Mostra todas as linhas que serão incluídas no CSV. Em exportações grandes, a tabela pode demorar mais a apresentar.",
                    )
                    if show_all_rows:
                        st.caption(f"A mostrar todas as {len(dataframe):,} linhas do CSV.")
                        preview_data = dataframe
                    else:
                        st.caption(f"A mostrar as primeiras {preview_limit} linhas. O CSV inclui todas as {len(dataframe):,} linhas.")
                        preview_data = dataframe.head(preview_limit)
                else:
                    preview_data = dataframe
                st.dataframe(preview_data, hide_index=True, use_container_width=True)

    st.markdown("**Descarregar os ficheiros**")
    x1, x2, x3 = st.columns(3)
    x1.download_button(
        "Descarregar KPIs (CSV)", kpi_export.to_csv(index=False).encode("utf-8-sig"),
        f"{filename_prefix}_kpis.csv", "text/csv", use_container_width=True,
        help="KPIs da(s) replicação(ões) seleccionada(s). No modo Média, contém média, desvio-padrão, mínimo e máximo entre replicações. Abre 'Pré-visualizar CSV — KPIs' antes de descarregar. O ficheiro pode ser aberto no Excel ou LibreOffice Calc.",
    )
    x2.download_button(
        "Descarregar viaturas (CSV)", vehicle_export.to_csv(index=False).encode("utf-8-sig"),
        f"{filename_prefix}_viaturas.csv", "text/csv", use_container_width=True,
        help="Registos de viaturas, com o número da replicação e tempos em minutos; no modo Média, apresenta estatísticas agregadas por replicação. Abre 'Pré-visualizar CSV — Viaturas' antes de descarregar. O ficheiro pode ser aberto no Excel ou LibreOffice Calc.",
    )
    x3.download_button(
        "Descarregar eventos (CSV)", event_export.to_csv(index=False).encode("utf-8-sig"),
        f"{filename_prefix}_eventos.csv", "text/csv", use_container_width=True,
        help="Eventos ocorridos na simulação, identificados pela replicação, com tempos em minutos, dimensão da fila em viaturas e cais ocupados; no modo Média, apresenta resumos por tipo de evento. Abre 'Pré-visualizar CSV — Eventos' antes de descarregar. O ficheiro pode ser aberto no Excel ou LibreOffice Calc.",
    )

with st.expander("Notas metodológicas e definições"):
    st.markdown("""
    **Modelos de chegadas e serviço**
    - **D/D/c:** chegadas regulares e tempos de operação fixos.
    - **M/D/c:** intervalos entre chegadas exponenciais e tempos de operação fixos.
    - **M/M/c:** intervalos entre chegadas e tempos de operação exponenciais.

    **Contagens de viaturas — unidade: viaturas**
    - **Chegadas:** número de viaturas que entram no sistema durante o turno, independentemente de terem ou não iniciado a carga.
    - **Expedidos:** número de viaturas que concluíram a carga e libertaram o cais até ao final do turno.
    - **Retidos:** viaturas que chegaram durante o turno mas não concluíram a carga até ao final. Incluem viaturas ainda em fila e viaturas cuja carga já começou mas permanece por concluir no instante final. Assim, **chegadas = expedidos + retidos**.
    - **Fila máxima:** maior número de viaturas em espera observado num dado instante.

    **Tempos — unidade: minutos (min)**
    - **Espera:** tempo entre a chegada da viatura e o início da carga. A média considera as viaturas que iniciaram a carga durante o turno, mesmo que a operação ainda não tenha terminado no instante final.
    - **Duração da carga:** tempo entre o início e o fim da operação de carga.
    - **Tempo do evento:** instante, contado desde o início do turno, em que o evento foi registado.

    **Indicadores de fila, capacidade e produtividade**
    - **Fila média temporal (viaturas):** integral do número de viaturas em fila ao longo do turno, dividida pela duração do turno.
    - **Ocupação dos cais (%):** percentagem da capacidade total dos cais utilizada durante o turno. Inclui operações ainda em curso no instante final.
    - **Tempo com todos os cais ocupados (%):** percentagem do turno durante a qual todos os cais estiveram simultaneamente ocupados.
    - **Produtividade (viaturas/h):** número de viaturas expedidas por hora de turno.
    - **Intensidade de tráfego (ρ, %):** procura média teórica dividida pela capacidade média teórica dos cais; é um indicador adimensional apresentado em percentagem.

    **Replicações e interpretação dos resultados**
    - As replicações usam sementes distintas e reprodutíveis (semente base + número da replicação).
    - O estado inicial é vazio; não existe período de aquecimento. Os resultados representam um turno iniciado sem fila.
    - Os intervalos de confiança de 95% da tabela estatística são calculados entre replicações, usando a distribuição t de Student e n−1 graus de liberdade.
    - Nos CSV, as unidades aparecem nos cabeçalhos das colunas, não são acrescentadas aos valores numéricos. Os ficheiros usam codificação UTF-8 com BOM para facilitar a abertura no Excel.
    """)

