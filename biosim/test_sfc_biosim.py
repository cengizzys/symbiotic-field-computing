"""SFC-BioSim birim testleri ve 4 deney senaryosu doğrulama paketi."""

import numpy as np
import pytest

from cell_logic import compute_gate_targets, hill_function, update_protein
from config import BioConfig, GateType
from scenarios import compute_summary_metrics, run_scenario, setup_scenario
from tissue_engine import TissueEngine


def test_hill_function_bounds_and_midpoint():
    """Hill fonksiyonu 0'da 0, K=0.5'te 0.5 ve 1'de >0.93 olmalıdır."""
    vals = hill_function(np.array([0.0, 0.5, 1.0]), K=0.5, n=4.0)
    assert np.isclose(vals[0], 0.0, atol=1e-9)
    assert np.isclose(vals[1], 0.5, atol=1e-9)
    assert vals[2] > 0.93


@pytest.mark.parametrize(
    "gate,expected_table",
    [
        (GateType.AND, {(0.0, 0.0): 0, (0.0, 1.0): 0, (1.0, 0.0): 0, (1.0, 1.0): 1}),
        (GateType.OR, {(0.0, 0.0): 0, (0.0, 1.0): 1, (1.0, 0.0): 1, (1.0, 1.0): 1}),
        (GateType.NOT, {(0.0, 0.0): 1, (0.0, 1.0): 1, (1.0, 0.0): 0, (1.0, 1.0): 0}),
    ],
)
def test_logic_gates_noise_free_100_percent(gate: GateType, expected_table: dict):
    """Gürültüsüz ortamda AND, OR ve NOT kapıları %100 doğru çalışmalıdır."""
    shape = (10, 10)
    gate_grid = np.full(shape, gate, dtype=np.int32)
    health = np.ones(shape, dtype=np.float64)
    rng = np.random.default_rng(0)

    for (a_val, b_val), expected_bin in expected_table.items():
        sig_a = np.full(shape, a_val, dtype=np.float64)
        sig_b = np.full(shape, b_val, dtype=np.float64)
        protein = np.zeros(shape, dtype=np.float64)

        # Protein konsantrasyonunu kararlı hale getir (20 adım)
        for _ in range(20):
            p_target = compute_gate_targets(gate_grid, sig_a, sig_b, health, K=0.5, n=4.0)
            protein = update_protein(
                protein, p_target, health, dt=0.5, alpha=0.8, gamma=0.8, sigma=0.0, rng=rng
            )

        pred = (protein >= 0.5).astype(int)
        accuracy = float(np.mean(pred == expected_bin)) * 100.0
        assert accuracy == 100.0, f"{gate.name} kapısı ({a_val}, {b_val}) için doğruluk %{accuracy}"


def test_dead_wall_blocks_diffusion():
    """DEAD hücre duvarı sinyalin karşı tarafa geçmesini tamamen engellemelidir."""
    cfg = BioConfig(grid_size=20, sigma=0.0, active_relay=False)
    eng = TissueEngine(cfg)
    layout = np.full((20, 20), GateType.RELAY, dtype=np.int32)
    layout[:, 0] = GateType.INPUT_A
    layout[:, 10] = GateType.DEAD  # Tam boy fiziksel engel
    eng.set_layout(layout)

    for _ in range(60):
        eng.step(input_a=1.0, input_b=0.0)

    # Duvarın solunda sinyal var, sağında kesinlikle 0 olmalı
    assert float(np.mean(eng.signal_a[:, 1:9])) > 0.05
    assert float(np.max(eng.signal_a[:, 11:])) == 0.0
    assert float(np.max(eng.protein_out[:, 10])) == 0.0


@pytest.mark.parametrize("gate", [GateType.AND, GateType.OR, GateType.NOT])
def test_scenario_1_gate_verification_noise_free_and_noisy(gate: GateType):
    """T1: Senaryo 1 gürültüsüz %100, gürültülü ortamda >= %90 okuma penceresi doğruluğu ve %100 kapı tablosu uyumu sağlamalıdır."""
    # Gürültüsüz
    ctx_clean = setup_scenario(
        1, config=BioConfig(grid_size=36, sigma=0.0), total_steps=240, target_gate=gate
    )
    run_scenario(ctx_clean)
    m_clean = compute_summary_metrics(ctx_clean)
    assert m_clean["gate_truth_table_accuracy_pct"] == 100.0, f"{gate.name} tablo: {m_clean}"
    assert m_clean["settled_cell_accuracy_pct"] == 100.0, f"{gate.name} gürültüsüz: {m_clean}"

    # Biyolojik gürültülü
    ctx_noisy = setup_scenario(
        1, config=BioConfig(grid_size=36, sigma=0.02), total_steps=240, target_gate=gate
    )
    run_scenario(ctx_noisy)
    m_noisy = compute_summary_metrics(ctx_noisy)
    assert m_noisy["gate_truth_table_accuracy_pct"] == 100.0, f"{gate.name} gürültülü tablo: {m_noisy}"
    assert m_noisy["settled_cell_accuracy_pct"] >= 90.0, f"{gate.name} gürültülü: {m_noisy}"


def test_scenario_2_two_waves_meeting():
    """T2: Sol üstten A ve sağ alttan B sinyali ortada kesişerek AND kümesini aktifleştirmelidir."""
    ctx = setup_scenario(2, config=BioConfig(grid_size=40, sigma=0.02), total_steps=180)
    df = run_scenario(ctx)
    metrics = compute_summary_metrics(ctx)
    assert float(df["output_mean"].max()) >= 0.7
    assert metrics["delay_steps"] < 180
    assert float(metrics["spatial_homogeneity_pct"]) >= 80.0
    assert float(metrics["temporal_stability_pct"]) >= 90.0
    assert float(metrics["spatial_snr_db"]) > 5.0
    assert float(metrics["temporal_snr_db"]) > 10.0


def test_scenario_3_damage_fault_tolerant_rerouting():
    """T3: %28 orta doku hasarına rağmen sinyal alternatif yollardan (rerouting) çıkışa ulaşmaya devam etmelidir."""
    ctx = setup_scenario(
        3, config=BioConfig(grid_size=40, sigma=0.02), total_steps=200, damage_ratio=0.28
    )
    df = run_scenario(ctx)
    metrics = compute_summary_metrics(ctx)
    assert ctx.damage_applied is True
    assert float(df["output_mean"].tail(15).mean()) >= 0.5
    assert "Rerouting" in str(metrics["status"])


def test_apply_mutation_cumulative_exact_and_no_overshoot():
    """apply_mutation kümülatif olarak monoton artmalı, aynı hücreyi tekrar seçmemeli ve tavanı aşmamalıdır."""
    cfg = BioConfig(grid_size=30, seed=7)
    eng = TissueEngine(cfg)
    layout = np.full((30, 30), GateType.AND, dtype=np.int32)
    layout[:, :2] = GateType.INPUT_A
    layout[:, -2:] = GateType.OUTPUT
    eng.set_layout(layout)

    cap = 0.50
    prev_ratio = 0.0
    total_reported = 0

    # 20 adımda her seferinde %4 isteyerek %50 tavanını zorla
    for _ in range(20):
        added = eng.apply_mutation(0.04, protect_io=True, max_cumulative_ratio=cap)
        total_reported += added
        assert eng.mutation_ratio >= prev_ratio
        assert eng.mutation_ratio <= cap + 1e-9
        prev_ratio = eng.mutation_ratio

    # Bildirilen toplam hücre sayısı gerçek mutasyon maskesiyle birebir eşleşmeli
    assert total_reported == int(np.sum(eng.mutated_mask))
    # Hedef %50 tavanına en fazla 1 hücre yuvarlama farkıyla ulaşmalı
    mutable_count = 30 * 26  # 780 hücre
    assert abs(eng.mutation_ratio - cap) <= (1.0 / mutable_count) + 1e-9
    # Tavan dolduktan sonra yeni çağrı 0 döndürmeli
    assert eng.apply_mutation(0.10, protect_io=True, max_cumulative_ratio=cap) == 0


def test_scenario_4_mutation_stress_test():
    """T4: Mutasyon %0 -> %50 artarken hedefe tavanı aşmadan ulaşmalı ve doğruluk kırılma eşiği tespit edilmelidir."""
    target_cap = 0.50
    ctx = setup_scenario(
        4, config=BioConfig(grid_size=40, sigma=0.02), total_steps=220, max_mutation_rate=target_cap
    )
    df = run_scenario(ctx)
    metrics = compute_summary_metrics(ctx)
    early_acc = float(df.iloc[5:18]["accuracy_pct"].mean())
    late_acc = float(df.tail(15)["accuracy_pct"].mean())
    assert early_acc >= 95.0
    assert early_acc > late_acc + 30.0
    assert 0.0 < float(metrics["critical_mutation_pct"]) <= 50.0
    # Kümülatif mutasyon oranı hedef %50'ye ulaşmalı ve asla aşmamalı
    assert ctx.engine.mutation_ratio <= target_cap + 1e-9
    assert abs(ctx.engine.mutation_ratio - target_cap) <= 0.005
    # Mutasyon serisi zaman içinde monoton artmalı (asla azalmamalı)
    mut_series = df["mutation_pct"].to_numpy()
    assert np.all(np.diff(mut_series) >= -1e-9)
