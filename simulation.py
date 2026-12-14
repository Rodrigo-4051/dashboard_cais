"""Discrete-event simulation for a warehouse dispatch area."""
from __future__ import annotations
import simpy
import numpy as np
import pandas as pd


def simulate_once(n_cais: int, intervalo: float, carga: float, duracao: float,
                  modelo: str, seed: int):
    if n_cais < 1 or min(intervalo, carga, duracao) <= 0:
        raise ValueError("Os parâmetros têm de ser positivos e existir pelo menos um cais.")
    rng = np.random.default_rng(seed)
    env = simpy.Environment()
    cais = simpy.Resource(env, capacity=n_cais)
    vehicles = []
    events = []
    state = {"queue": 0, "busy": 0}
    timeline = [(0.0, 0, 0)]
    next_id = 0

    def snapshot(kind, vehicle_id, **kwargs):
        events.append({"tempo_min": float(env.now), "evento": kind,
                       "viatura": vehicle_id, "fila": len(cais.queue),
                       "cais_ocupados": cais.count, **kwargs})
        timeline.append((float(env.now), len(cais.queue), cais.count))

    def vehicle(vehicle_id, arrival):
        with cais.request() as request:
            # A criação do pedido atualiza imediatamente a fila/recurso em SimPy.
            snapshot("Pedido de cais", vehicle_id, chegada_min=arrival)
            yield request
            start = float(env.now)
            wait = start - arrival
            snapshot("Início de carga", vehicle_id, chegada_min=arrival,
                     inicio_min=start, espera_min=wait)
            service = carga if modelo in ("D/D/c", "M/D/c") else float(rng.exponential(carga))
            yield env.timeout(service)
            end = float(env.now)
            vehicles.append({"viatura": vehicle_id, "chegada_min": arrival,
                             "inicio_carga_min": start, "fim_carga_min": end,
                             "espera_min": wait, "duracao_carga_min": service,
                             "concluida_no_turno": end <= duracao})
        snapshot("Fim de carga / cais libertado", vehicle_id, chegada_min=arrival,
                 inicio_min=start, fim_min=end, espera_min=wait,
                 duracao_carga_min=service)

    def arrivals():
        nonlocal next_id
        t = 0.0
        while True:
            gap = intervalo if modelo == "D/D/c" else float(rng.exponential(intervalo))
            t += gap
            if t > duracao:
                break
            yield env.timeout(gap)
            next_id += 1
            snapshot("Chegada", next_id, chegada_min=float(env.now))
            env.process(vehicle(next_id, float(env.now)))

    env.process(arrivals())
    env.run(until=duracao)

    # Build time-weighted queue and busy-server measures from state changes.
    timeline = sorted(timeline, key=lambda x: x[0])
    # Collapse simultaneous updates, retaining the final state at each timestamp.
    collapsed = {}
    for t, q, b in timeline:
        if 0 <= t <= duracao:
            collapsed[t] = (q, b)
    points = [(0.0, 0, 0)] + [(t, *collapsed[t]) for t in sorted(collapsed) if t > 0]
    q_area = busy_area = 0.0
    for i, (t, q, b) in enumerate(points):
        end = points[i + 1][0] if i + 1 < len(points) else duracao
        dt = max(0.0, end - t)
        q_area += q * dt
        busy_area += b * dt
    queue_avg_time = q_area / duracao
    utilization = 100.0 * busy_area / (n_cais * duracao)

    arrivals_count = next_id
    completed = [v for v in vehicles if v["fim_carga_min"] <= duracao]
    # Waiting-time population follows the stated definition: every vehicle that
    # started service during the shift, including jobs still running at cutoff.
    waits = [e["espera_min"] for e in events if e["evento"] == "Início de carga"]
    max_queue = max((q for _, q, _ in points), default=0)
    metrics = {
        "chegadas": arrivals_count,
        "expedidos": len(completed),
        "retidos": arrivals_count - len(completed),
        "espera_media_min": float(np.mean(waits)) if waits else 0.0,
        "espera_max_min": float(np.max(waits)) if waits else 0.0,
        "espera_p90_min": float(np.percentile(waits, 90)) if waits else 0.0,
        "espera_p95_min": float(np.percentile(waits, 95)) if waits else 0.0,
        "fila_media_temporal": queue_avg_time,
        "fila_maxima": int(max_queue),
        "ocupacao_pct": utilization,
        "cais_todos_ocupados_pct": 100.0 * sum((points[i+1][0]-t) for i,(t,q,b) in enumerate(points[:-1])
                                                if b == n_cais) / duracao,
        "produtividade_h": len(completed) / (duracao / 60.0),
    }
    # Include vehicles still waiting/in service at the end of the shift in the detail export.
    known = {v["viatura"] for v in vehicles}
    for e in events:
        if e["evento"] == "Chegada" and e["viatura"] not in known:
            vehicles.append({"viatura": e["viatura"], "chegada_min": e["tempo_min"],
                             "inicio_carga_min": np.nan, "fim_carga_min": np.nan,
                             "espera_min": np.nan, "duracao_carga_min": np.nan,
                             "concluida_no_turno": False})
    # Enrich the row created above for started-but-unfinished vehicles instead of
    # appending a duplicate record for the same vehicle.
    started_ids = {e["viatura"] for e in events if e["evento"] == "Início de carga"}
    vehicle_by_id = {v["viatura"]: v for v in vehicles}
    for vid in started_ids - known:
        start_event = next(e for e in events if e["evento"] == "Início de carga" and e["viatura"] == vid)
        row = vehicle_by_id.get(vid)
        if row is None:
            row = {"viatura": vid, "chegada_min": start_event["chegada_min"],
                   "inicio_carga_min": np.nan, "fim_carga_min": np.nan,
                   "espera_min": np.nan, "duracao_carga_min": np.nan,
                   "concluida_no_turno": False}
            vehicles.append(row)
            vehicle_by_id[vid] = row
        row.update({"inicio_carga_min": start_event["inicio_min"],
                    "espera_min": start_event["espera_min"]})
    # Time-series points are right-continuous state changes.
    series = pd.DataFrame(points, columns=["tempo_min", "fila", "cais_ocupados"]).drop_duplicates("tempo_min", keep="last")
    return metrics, pd.DataFrame(vehicles).sort_values("viatura"), pd.DataFrame(events), series


def run_experiment(params: dict, modelo: str, n_rep: int = 20, seed: int = 42):
    """Run independent replications and retain row-level data for every run.

    The detail, event and time-series tables include a ``replicacao`` column,
    allowing the dashboard to export one run, any subset, or all runs.
    """
    metric_rows, detail_frames, event_frames, series_frames = [], [], [], []
    for rep in range(n_rep):
        replication = rep + 1
        m, d, e, s = simulate_once(**params, modelo=modelo, seed=seed + rep)
        m.update({"replicacao": replication, "modelo": modelo})
        metric_rows.append(m)

        d = d.copy()
        e = e.copy()
        s = s.copy()
        d["replicacao"] = replication
        e["replicacao"] = replication
        s["replicacao"] = replication
        detail_frames.append(d)
        event_frames.append(e)
        series_frames.append(s)

    metrics = pd.DataFrame(metric_rows)
    details = pd.concat(detail_frames, ignore_index=True) if detail_frames else pd.DataFrame()
    events = pd.concat(event_frames, ignore_index=True) if event_frames else pd.DataFrame()
    series = pd.concat(series_frames, ignore_index=True) if series_frames else pd.DataFrame()
    return metrics, details, events, series
