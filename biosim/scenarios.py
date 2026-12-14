"""SFC-BioSim 4 hazır deney senaryosu, kurulum ve akademik metrik hesaplamaları."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from config import BioConfig, GateType
from tissue_engine import TissueEngine

SCENARIO_NAMES: dict[int, str] = {
    1: "Senaryo 1 — Tekil Kapı Doğrulama (T1)",
    2: "Senaryo 2 — İki Otun Buluşması (T2)",
    3: "Senaryo 3 — Hasar ve Yeniden Yönlendirme / Rerouting (T3)",
    4: "Senaryo 4 — Mutasyon Stres Testi (T4)",
}


@dataclass
class ScenarioContext:
    """Bir deney senaryosunun çalışma bağlamı ve durum takibi."""

    scenario_id: int
    engine: TissueEngine
    total_steps: int
    target_gate: GateType = GateType.AND
    damage_ratio: float = 0.28
    damage_step: int = 100
    damage_applied: bool = False
    max_mutation_rate: float = 0.50
    mutation_interval: int = 10
    mutation_start_step: int = 40
    readout_mask: np.ndarray = field(default_factory=lambda: np.zeros((1, 1), dtype=bool))
    history: list[dict[str, float]] = field(default_factory=list)


def _expected_gate_output(gate: GateType, a: float, b: float) -> float:
    """İdeal dijital mantık kapısı çıktısı."""
    a_bin = 1.0 if a >= 0.5 else 0.0
    b_bin = 1.0 if b >= 0.5 else 0.0
    if gate == GateType.AND:
        return 1.0 if (a_bin > 0.5 and b_bin > 0.5) else 0.0
    if gate == GateType.OR:
        return 1.0 if (a_bin > 0.5 or b_bin > 0.5) else 0.0
    if gate == GateType.NOT:
        return 1.0 - a_bin
    return a_bin


def setup_scenario(
    scenario_id: int,
    config: BioConfig | None = None,
    total_steps: int = 240,
    target_gate: GateType = GateType.AND,
    damage_ratio: float = 0.28,
    max_mutation_rate: float = 0.50,
) -> ScenarioContext:
    """Seçilen senaryo için 2D doku düzenini ve fiziksel parametreleri hazırlar."""
    cfg = BioConfig(**vars(config)) if config is not None else BioConfig()
    n = cfg.grid_size
    layout = np.full((n, n), GateType.RELAY, dtype=np.int32)
    readout_mask = np.zeros((n, n), dtype=bool)
    drift_x = 0.0
    damage_step = min(100, max(30, int(total_steps * 0.45)))

    if scenario_id == 1:
        # Senaryo 1: Tekil Kapı Doğrulama
        # Sol kenarda tam boy INPUT_A ve INPUT_B şeritleri, ortada test kapı bloğu, sağda OUTPUT
        cfg.active_relay = False
        cfg.delta = 0.002
        cfg.beta = 0.12
        drift_x = 0.55

        band = max(2, n // 16)
        c_in_a_end = band
        c_in_b_end = band * 2
        c_gate_start = c_in_b_end + max(2, n // 16)
        c_gate_end = max(c_gate_start + 6, int(n * 0.62))
        c_out_end = min(n, c_gate_end + max(3, n // 10))
        r_pad = max(2, n // 10)

        layout[:, :c_in_a_end] = GateType.INPUT_A
        layout[:, c_in_a_end:c_in_b_end] = GateType.INPUT_B

        layout[r_pad : n - r_pad, c_gate_start:c_gate_end] = target_gate
        layout[r_pad : n - r_pad, c_gate_end:c_out_end] = GateType.OUTPUT

        # Doğrulama ölçümü doğrudan mantık bloğu üzerinden yapılır
        readout_mask[r_pad : n - r_pad, c_gate_start:c_gate_end] = True

    elif scenario_id == 2:
        # Senaryo 2: İki Otun Buluşması (SFC Çekirdek Deneyi)
        # Sol üstten A, sağ alttan B yayılır; orta kesişimdeki AND hücreleri parlar
        cfg.active_relay = True
        cfg.delta = 0.03
        cfg.beta = 0.42
        drift_x = 0.0

        layout[:, :] = GateType.AND
        src_sz = max(5, n // 7)
        layout[:src_sz, :src_sz] = GateType.INPUT_A
        layout[n - src_sz :, n - src_sz :] = GateType.INPUT_B

        c0, c1 = int(n * 0.38), int(n * 0.62)
        readout_mask[c0:c1, c0:c1] = True

    elif scenario_id == 3:
        # Senaryo 3: Hasar ve Yeniden Yönlendirme
        # Soldan sağa RELAY dokusu, 100. adımda ortada %25-30 DEAD hasarı
        cfg.active_relay = True
        cfg.delta = 0.03
        cfg.beta = 0.45
        drift_x = 0.0

        c_in = max(3, n // 10)
        c_out = max(3, n // 12)
        layout[:, :] = GateType.RELAY
        layout[:, :c_in] = GateType.INPUT_A
        layout[:, n - c_out :] = GateType.OUTPUT

        readout_mask[:, n - c_out :] = True

    elif scenario_id == 4:
        # Senaryo 4: Mutasyon Stres Testi
        # Kararlı çalışan aktif AND dokusu; her 10 adımda rastgele hücreler mutasyona uğrar
        cfg.active_relay = True
        cfg.delta = 0.03
        cfg.beta = 0.45
        drift_x = 0.0

        band = max(2, n // 14)
        c_in = band * 2
        c_out = max(3, n // 12)
        layout[:, :] = GateType.AND
        layout[:, :band] = GateType.INPUT_A
        layout[:, band:c_in] = GateType.INPUT_B
        layout[:, n - c_out :] = GateType.OUTPUT

        readout_mask[:, c_in : n - c_out] = True

    else:
        raise ValueError(f"Geçersiz senaryo kimliği: {scenario_id}")

    engine = TissueEngine(cfg)
    engine.set_layout(layout, drift_x=drift_x)

    # Senaryo 4: Mutasyon öncesi sistemin kararlı (sağlıklı) çalışma başlangıcı
    mutation_start = 20 if scenario_id == 4 else 40
    if scenario_id == 4:
        engine.signal_a[:, :] = 0.95
        engine.signal_b[:, :] = 0.95
        engine.signal_out[:, :] = 0.95
        engine.protein_out[:, :] = 0.95

    return ScenarioContext(
        scenario_id=scenario_id,
        engine=engine,
        total_steps=total_steps,
        target_gate=target_gate,
        damage_ratio=damage_ratio,
        damage_step=damage_step,
        max_mutation_rate=max_mutation_rate,
        mutation_start_step=mutation_start,
        readout_mask=readout_mask,
    )


def _get_step_inputs(ctx: ScenarioContext, step_idx: int) -> tuple[float, float, float]:
    """Verilen adımda (input_a, input_b, expected_output) üçlüsünü döndürür."""
    if ctx.scenario_id == 1:
        phases = [(0.0, 0.0), (0.0, 1.0), (1.0, 0.0), (1.0, 1.0)]
        phase_len = max(1, ctx.total_steps // 4)
        phase_idx = min(3, step_idx // phase_len)
        in_a, in_b = phases[phase_idx]
        expected = _expected_gate_output(ctx.target_gate, in_a, in_b)
        return in_a, in_b, expected

    if ctx.scenario_id == 2:
        return 1.0, 1.0, 1.0

    if ctx.scenario_id == 3:
        return 1.0, 0.0, 1.0

    # Senaryo 4
    return 1.0, 1.0, 1.0


def apply_manual_damage(ctx: ScenarioContext, damage_ratio: float | None = None) -> int:
    """Dokunun merkez bölgesine anlık hasar (DEAD hücreler) uygular."""
    n = ctx.engine.config.grid_size
    ratio = ctx.damage_ratio if damage_ratio is None else damage_ratio
    r0, r1 = int(n * 0.15), int(n * 0.85)
    c0, c1 = int(n * 0.32), int(n * 0.68)
    killed = ctx.engine.apply_damage(
        damage_ratio=ratio,
        region=(slice(r0, r1), slice(c0, c1)),
        protect_io=True,
    )
    ctx.damage_applied = True
    return killed


def step_scenario(ctx: ScenarioContext) -> dict[str, float]:
    """Senaryoyu bir adım ilerletir ve o adıma ait metrik kaydını döndürür."""
    step_idx = ctx.engine.step_count
    in_a, in_b, expected = _get_step_inputs(ctx, step_idx)

    # Senaryo 3: Belirlenen adımda otomatik doku hasarı uygula
    if ctx.scenario_id == 3 and (not ctx.damage_applied) and step_idx == ctx.damage_step:
        apply_manual_damage(ctx, ctx.damage_ratio)

    # Senaryo 4: Her 10 adımda bir kademeli mutasyon uygula (%0 -> max_mutation_rate, tavanı aşmadan)
    if (
        ctx.scenario_id == 4
        and step_idx >= ctx.mutation_start_step
        and (step_idx - ctx.mutation_start_step) % ctx.mutation_interval == 0
        and ctx.engine.mutation_ratio < ctx.max_mutation_rate
    ):
        last_mut_step = ctx.total_steps - 1
        num_events = max(
            1, ((last_mut_step - ctx.mutation_start_step) // ctx.mutation_interval) + 1
        )
        event_idx = ((step_idx - ctx.mutation_start_step) // ctx.mutation_interval) + 1
        target_cum = min(ctx.max_mutation_rate, ctx.max_mutation_rate * (event_idx / num_events))
        delta_frac = max(0.0, target_cum - ctx.engine.mutation_ratio)
        if delta_frac > 0.0:
            ctx.engine.apply_mutation(
                delta_frac,
                protect_io=True,
                max_cumulative_ratio=ctx.max_mutation_rate,
            )

    ctx.engine.step(input_a=in_a, input_b=in_b)

    # Çıkış ve doğruluk metriklerini hesapla
    thresh = ctx.engine.config.activation_threshold
    p_readout = ctx.engine.protein_out[ctx.readout_mask]
    output_mean = float(np.mean(p_readout)) if p_readout.size > 0 else 0.0
    output_std = float(np.std(p_readout)) if p_readout.size > 0 else 0.0

    if expected >= 0.5:
        cell_accuracy = float(np.mean(p_readout >= thresh) * 100.0) if p_readout.size > 0 else 0.0
    else:
        cell_accuracy = float(np.mean(p_readout < thresh) * 100.0) if p_readout.size > 0 else 0.0

    # Senaryo 1'de aktif okuma penceresi (faz geçiş gecikmesi sonrası son %25)
    in_eval_window = 1.0
    phase_idx = 0
    if ctx.scenario_id == 1:
        phase_len = max(1, ctx.total_steps // 4)
        phase_idx = min(3, step_idx // phase_len)
        pos_in_phase = step_idx % phase_len
        if pos_in_phase < int(phase_len * 0.75):
            in_eval_window = 0.0

    # Çıkış bölgesi (OUTPUT hücreleri varsa) ortalama aktivasyonu
    out_cells = ctx.engine.gate_type == GateType.OUTPUT
    out_region_mean = (
        float(np.mean(ctx.engine.protein_out[out_cells]))
        if np.any(out_cells)
        else output_mean
    )

    record = {
        "step": float(ctx.engine.step_count),
        "phase_idx": float(phase_idx),
        "input_a": float(in_a),
        "input_b": float(in_b),
        "expected": float(expected),
        "output_mean": output_mean,
        "output_std": output_std,
        "out_region_mean": out_region_mean,
        "accuracy_pct": cell_accuracy,
        "dead_pct": ctx.engine.dead_ratio * 100.0,
        "mutation_pct": ctx.engine.mutation_ratio * 100.0,
        "in_eval_window": in_eval_window,
    }
    ctx.history.append(record)
    return record


def run_scenario(ctx: ScenarioContext) -> pd.DataFrame:
    """Senaryoyu baştan sona çalıştırır ve zaman serisi DataFrame'i döndürür."""
    while ctx.engine.step_count < ctx.total_steps:
        step_scenario(ctx)
    return pd.DataFrame(ctx.history)


def compute_summary_metrics(ctx: ScenarioContext) -> dict[str, float | str]:
    """Akademik özet metrik kartları.

    - T1 Doğruluk ayrımı:
        * `gate_truth_table_accuracy_pct`: 4 fazlı (00, 01, 10, 11) kapı doğruluk tablosu uyumu.
        * `settled_cell_accuracy_pct` (`mean_accuracy_pct`): Okuma penceresi hücre bazlı eşik doğruluğu.
    - Ayrıştırılmış Sinyal Kalitesi:
        * `spatial_homogeneity_pct` & `spatial_snr_db`: Bölge içi uzamsal homojenlik.
        * `temporal_stability_pct` & `temporal_snr_db`: Zaman içi kararlılık.
    """
    if not ctx.history:
        return {
            "mean_accuracy_pct": 0.0,
            "settled_cell_accuracy_pct": 0.0,
            "gate_truth_table_accuracy_pct": 0.0,
            "delay_steps": 0.0,
            "spatial_homogeneity_pct": 0.0,
            "spatial_snr_db": 0.0,
            "temporal_stability_pct": 0.0,
            "temporal_snr_db": 0.0,
            "output_loss_pct": 0.0,
            "critical_mutation_pct": 0.0,
            "final_mutation_pct": 0.0,
            "status": "Henüz çalıştırılmadı",
        }

    df = pd.DataFrame(ctx.history)
    thresh = ctx.engine.config.activation_threshold

    # 1. Okuma penceresi hücre bazlı eşik doğruluğu & 4-fazlı kapı doğruluk tablosu uyumu
    gate_tt_acc = 0.0
    if ctx.scenario_id == 1:
        eval_df = df[df["in_eval_window"] > 0.5]
        settled_cell_acc = (
            float(eval_df["accuracy_pct"].mean())
            if not eval_df.empty
            else float(df["accuracy_pct"].mean())
        )
        # 4 fazın her birinde okuma penceresi ortalaması ideal dijital çıktıyla uyuşuyor mu?
        phase_matches: list[float] = []
        if not eval_df.empty and "phase_idx" in eval_df.columns:
            for _, grp in eval_df.groupby("phase_idx"):
                exp_val = float(grp["expected"].iloc[-1])
                mean_out = float(grp["output_mean"].mean())
                pred_bin = 1.0 if mean_out >= thresh else 0.0
                phase_matches.append(100.0 if pred_bin == exp_val else 0.0)
        gate_tt_acc = float(np.mean(phase_matches)) if phase_matches else 0.0
    elif ctx.scenario_id in (2, 3):
        active_df = df[df["output_mean"] >= thresh]
        settled_cell_acc = (
            float(active_df["accuracy_pct"].mean())
            if not active_df.empty
            else float(df["accuracy_pct"].mean())
        )
        gate_tt_acc = 100.0 if float(df["output_mean"].tail(15).mean()) >= thresh else 0.0
    else:
        settled_cell_acc = float(df["accuracy_pct"].mean())
        gate_tt_acc = 100.0 if float(df["output_mean"].tail(15).mean()) >= thresh else 0.0

    # 2. Yayılım Gecikmesi (Adım): Çıkışın ilk kez eşiği aştığı adım
    above = df[df["output_mean"] >= thresh]
    if ctx.scenario_id == 1:
        high_df = df[df["expected"] >= 0.5]
        if not high_df.empty:
            start_step = float(high_df["step"].iloc[0])
            reached = high_df[high_df["output_mean"] >= thresh]
            delay_steps = (
                float(reached["step"].iloc[0] - start_step)
                if not reached.empty
                else float(len(high_df))
            )
        else:
            delay_steps = 0.0
    else:
        delay_steps = float(above["step"].iloc[0]) if not above.empty else float(ctx.total_steps)

    # 3. Ayrıştırılmış Sinyal Kalitesi:
    #    (a) Bölge içi uzamsal homojenlik (spatial)
    #    (b) Zaman içi kararlılık (temporal)
    if ctx.scenario_id == 1:
        eval_df = df[df["in_eval_window"] > 0.5]
        ref_df = eval_df if not eval_df.empty else df.tail(30)
        # Uzamsal: okuma penceresi içi hücre standart sapması
        spatial_std = float(ref_df["output_std"].mean())
        spatial_sig_power = float(ref_df["output_mean"].mean()) ** 2
        spatial_noise_power = max(float(np.mean(np.square(ref_df["output_std"].to_numpy()))), 1e-6)

        # Zamansal: her fazın kendi okuma penceresindeki zaman içi dalgalanması
        # (Faz geçişleri gürültü sayılmaz)
        phase_vars: list[float] = []
        phase_stds: list[float] = []
        if "phase_idx" in ref_df.columns:
            for _, grp in ref_df.groupby("phase_idx"):
                vals = grp["output_mean"].to_numpy()
                phase_vars.append(float(np.var(vals)))
                phase_stds.append(float(np.std(vals)))
        temporal_var = float(np.mean(phase_vars)) if phase_vars else float(np.var(ref_df["output_mean"].to_numpy()))
        temporal_std = float(np.mean(phase_stds)) if phase_stds else float(np.std(ref_df["output_mean"].to_numpy()))
        temporal_sig_power = spatial_sig_power
        mean_ref_amp = max(float(ref_df["output_mean"].mean()), 0.5)
    else:
        tail = df.iloc[max(0, len(df) - 30) :]
        spatial_std = float(tail["output_std"].mean())
        spatial_sig_power = float(tail["output_mean"].mean()) ** 2
        spatial_noise_power = max(float(np.mean(np.square(tail["output_std"].to_numpy()))), 1e-6)

        temporal_vals = tail["output_mean"].to_numpy()
        temporal_var = float(np.var(temporal_vals))
        temporal_std = float(np.std(temporal_vals))
        temporal_sig_power = spatial_sig_power
        mean_ref_amp = max(float(tail["output_mean"].mean()), 0.5)

    spatial_homogeneity_pct = float(np.clip((1.0 - spatial_std / mean_ref_amp) * 100.0, 0.0, 100.0))
    spatial_snr_db = float(10.0 * np.log10(max(spatial_sig_power, 1e-6) / spatial_noise_power))

    temporal_stability_pct = float(np.clip((1.0 - temporal_std / mean_ref_amp) * 100.0, 0.0, 100.0))
    temporal_snr_db = float(10.0 * np.log10(max(temporal_sig_power, 1e-6) / max(temporal_var, 1e-6)))

    # 4. Senaryo 3: Hasar sonrası çıkış kaybı (Fault-Tolerant Rerouting)
    output_loss_pct = 0.0
    if ctx.scenario_id == 3 and ctx.damage_applied:
        pre = df[df["step"] < ctx.damage_step]
        post = df[df["step"] >= ctx.damage_step]
        if not pre.empty and not post.empty:
            pre_val = float(pre["output_mean"].tail(10).mean())
            post_final = float(post["output_mean"].tail(15).mean())
            if pre_val > 1e-6:
                output_loss_pct = max(0.0, (pre_val - post_final) / pre_val * 100.0)

    # 5. Senaryo 4: Kritik mutasyon eşiği (doğruluğun %75'in altına düştüğü ilk mutasyon %)
    final_mutation_pct = float(df["mutation_pct"].iloc[-1])
    critical_mutation_pct = float(df["mutation_pct"].max())
    if ctx.scenario_id == 4:
        post_init = df[df["step"] >= ctx.mutation_start_step]
        dropped = post_init[post_init["accuracy_pct"] < 75.0]
        if not dropped.empty:
            critical_mutation_pct = float(dropped["mutation_pct"].iloc[0])

    # Durum özeti
    if ctx.scenario_id == 1:
        status = (
            "BAŞARILI (T1 >= %90)"
            if (settled_cell_acc >= 90.0 and gate_tt_acc == 100.0)
            else "GÜRÜLTÜ ETKİSİ (< %90)"
        )
    elif ctx.scenario_id == 2:
        status = (
            "BAŞARILI (Kesişim Aktif)"
            if float(df["output_mean"].max()) >= thresh
            else "SİNYAL ULAŞMADI"
        )
    elif ctx.scenario_id == 3:
        final_out = float(df["output_mean"].tail(10).mean())
        status = (
            "BAŞARILI (Fault-Tolerant Rerouting)"
            if final_out >= thresh
            else "SİSTEM ÇÖKTÜ"
        )
    else:
        status = f"Kırılma Eşiği: %{critical_mutation_pct:.1f}"

    return {
        "mean_accuracy_pct": round(settled_cell_acc, 2),
        "settled_cell_accuracy_pct": round(settled_cell_acc, 2),
        "gate_truth_table_accuracy_pct": round(gate_tt_acc, 2),
        "delay_steps": round(delay_steps, 1),
        "spatial_homogeneity_pct": round(spatial_homogeneity_pct, 2),
        "spatial_snr_db": round(spatial_snr_db, 2),
        "temporal_stability_pct": round(temporal_stability_pct, 2),
        "temporal_snr_db": round(temporal_snr_db, 2),
        "output_loss_pct": round(output_loss_pct, 2),
        "critical_mutation_pct": round(critical_mutation_pct, 2),
        "final_mutation_pct": round(final_mutation_pct, 2),
        "status": status,
    }
