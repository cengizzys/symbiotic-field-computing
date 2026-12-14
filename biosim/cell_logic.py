"""Vektörize Hill fonksiyonu ve genetik mantık kapısı hesaplamaları.

Tüm hesaplamalar tamamen NumPy matris operasyonlarıyla yapılır; Python for döngüsü yoktur.
"""

from __future__ import annotations

import numpy as np

from config import GateType


def hill_function(x: np.ndarray, K: float = 0.5, n: float = 4.0) -> np.ndarray:
    """Sentetik biyoloji Hill aktivasyon fonksiyonu: f(x) = x^n / (K^n + x^n)."""
    x_clipped = np.clip(np.asarray(x, dtype=np.float64), 0.0, 1.0)
    x_n = np.power(x_clipped, n)
    k_n = float(K) ** float(n)
    return x_n / (k_n + x_n)


def compute_gate_targets(
    gate_type: np.ndarray,
    signal_a: np.ndarray,
    signal_b: np.ndarray,
    health: np.ndarray,
    K: float = 0.5,
    n: float = 4.0,
    input_a_val: float = 0.0,
    input_b_val: float = 0.0,
    signal_out: np.ndarray | None = None,
) -> np.ndarray:
    """Her hücre için kapı tipine göre hedef protein üretim hızını (P_hedef) hesaplar.

    Kapı kuralları:
      - INPUT_A : dışsal A girdisi
      - INPUT_B : dışsal B girdisi
      - AND     : f(signal_A) * f(signal_B)
      - OR      : 1 - (1 - f(signal_A)) * (1 - f(signal_B))
      - NOT     : 1 - f(signal_A)
      - RELAY   : f(signal_A)
      - OUTPUT  : f(signal_out) (verilmezse f(signal_A))
      - DEAD    : 0.0
    """
    fa = hill_function(signal_a, K=K, n=n)
    fb = hill_function(signal_b, K=K, n=n)
    fout = hill_function(signal_out, K=K, n=n) if signal_out is not None else fa

    p_target = np.zeros_like(signal_a, dtype=np.float64)

    p_target = np.where(gate_type == GateType.INPUT_A, float(input_a_val), p_target)
    p_target = np.where(gate_type == GateType.INPUT_B, float(input_b_val), p_target)
    p_target = np.where(gate_type == GateType.AND, fa * fb, p_target)
    p_target = np.where(gate_type == GateType.OR, 1.0 - (1.0 - fa) * (1.0 - fb), p_target)
    p_target = np.where(gate_type == GateType.NOT, 1.0 - fa, p_target)
    p_target = np.where(gate_type == GateType.RELAY, fa, p_target)
    p_target = np.where(gate_type == GateType.OUTPUT, fout, p_target)

    # Ölü hücreler protein üretemez
    alive_mask = (health > 0.0) & (gate_type != GateType.DEAD)
    return np.where(alive_mask, p_target, 0.0)


def update_protein(
    protein_out: np.ndarray,
    p_target: np.ndarray,
    health: np.ndarray,
    dt: float,
    alpha: float,
    gamma: float,
    sigma: float,
    rng: np.random.Generator,
    gate_type: np.ndarray | None = None,
) -> np.ndarray:
    """Biyolojik gecikme, doğal yıkım ve stokastik gürültü ile protein konsantrasyonunu günceller.

    P_{t+1} = clip(P_t + dt * (alpha * P_hedef - gamma * P_t) + eta, 0.0, 1.0)
    """
    alive_mask = health > 0.0
    if gate_type is not None:
        alive_mask = alive_mask & (gate_type != GateType.DEAD)

    if sigma > 0.0:
        noise = rng.normal(loc=0.0, scale=sigma, size=protein_out.shape)
    else:
        noise = 0.0

    updated = protein_out + dt * (alpha * p_target - gamma * protein_out) + noise
    updated = np.clip(updated, 0.0, 1.0)
    return np.where(alive_mask, updated, 0.0)
