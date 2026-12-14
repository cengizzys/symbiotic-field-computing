"""2D bitki dokusu ızgarası, plazmodezmata difüzyonu, hasar ve mutasyon motoru.

Tüm uzamsal güncellemeler scipy.signal.convolve2d ve NumPy ile tamamen vektörize edilir.
"""

from __future__ import annotations

import numpy as np
from scipy.signal import convolve2d

from cell_logic import compute_gate_targets, hill_function, update_protein
from config import BioConfig, GateType


def _build_neighbor_kernel(neighbor_mode: int) -> np.ndarray:
    """4 veya 8 komşuluk için normalize difüzyon çekirdeği döndürür (ağırlık toplamı = 4)."""
    if neighbor_mode == 8:
        return np.array(
            [
                [0.5, 0.5, 0.5],
                [0.5, 0.0, 0.5],
                [0.5, 0.5, 0.5],
            ],
            dtype=np.float64,
        )
    return np.array(
        [
            [0.0, 1.0, 0.0],
            [1.0, 0.0, 1.0],
            [0.0, 1.0, 0.0],
        ],
        dtype=np.float64,
    )


class TissueEngine:
    """2 boyutlu bitki hücresi tabanlı genetik mantık ve sinyal yayılımı motoru."""

    def __init__(self, config: BioConfig | None = None) -> None:
        self.config = config if config is not None else BioConfig()
        self.rng = np.random.default_rng(self.config.seed)
        self._kernel = _build_neighbor_kernel(self.config.neighbor_mode)

        n = self.config.grid_size
        self.gate_type = np.full((n, n), GateType.RELAY, dtype=np.int32)
        self.initial_gate_type = self.gate_type.copy()
        self.signal_a = np.zeros((n, n), dtype=np.float64)
        self.signal_b = np.zeros((n, n), dtype=np.float64)
        self.signal_out = np.zeros((n, n), dtype=np.float64)
        self.protein_out = np.zeros((n, n), dtype=np.float64)
        self.health = np.ones((n, n), dtype=np.float64)

        # İsteğe bağlı yönlü vasküler/plazmodezmata akışı (Senaryo 1 dalga iletimi için)
        self.drift_x: float = 0.0
        self.step_count: int = 0
        self.mutated_mask = np.zeros((n, n), dtype=bool)

    def reset_signals(self) -> None:
        """Sinyal ve protein konsantrasyonlarını sıfırlar, doku düzenini korur."""
        self.signal_a.fill(0.0)
        self.signal_b.fill(0.0)
        self.signal_out.fill(0.0)
        self.protein_out.fill(0.0)
        self.step_count = 0

    def set_layout(self, gate_type: np.ndarray, drift_x: float = 0.0) -> None:
        """Doku ızgarasının kapı haritasını ayarlar ve durumu sıfırlar."""
        if gate_type.shape != (self.config.grid_size, self.config.grid_size):
            raise ValueError(
                f"Beklenen ızgara boyutu {(self.config.grid_size, self.config.grid_size)}, "
                f"gelen {gate_type.shape}"
            )
        self.gate_type = gate_type.astype(np.int32, copy=True)
        self.initial_gate_type = self.gate_type.copy()
        self.health = np.where(self.gate_type == GateType.DEAD, 0.0, 1.0)
        self.mutated_mask = np.zeros_like(self.gate_type, dtype=bool)
        self.drift_x = float(drift_x)
        self.reset_signals()

    def _masked_laplacian(self, field: np.ndarray, alive: np.ndarray) -> np.ndarray:
        """DEAD hücreleri fiziksel engel (sıfır-akı / Neumann) kabul eden 2D Laplasyen."""
        nb_sum = convolve2d(
            field * alive, self._kernel, mode="same", boundary="fill", fillvalue=0.0
        )
        nb_weight = convolve2d(
            alive, self._kernel, mode="same", boundary="fill", fillvalue=0.0
        )
        return (nb_sum - nb_weight * field) * alive

    def _upwind_drift_x(self, field: np.ndarray, alive: np.ndarray) -> np.ndarray:
        """Soldan sağa yönlü vasküler/plazmodezmata taşınımı (vektörize upwind farkı)."""
        if self.drift_x <= 0.0:
            return np.zeros_like(field)
        left_field = np.zeros_like(field)
        left_alive = np.zeros_like(alive)
        left_field[:, 1:] = field[:, :-1]
        left_alive[:, 1:] = alive[:, :-1]
        return self.drift_x * (left_field - field) * left_alive * alive

    def step(self, input_a: float = 0.0, input_b: float = 0.0) -> None:
        """Simülasyonu bir zaman adımı (dt) ilerletir."""
        cfg = self.config
        alive = ((self.health > 0.0) & (self.gate_type != GateType.DEAD)).astype(
            np.float64
        )
        alive_bool = alive > 0.0

        # 1. Kapı hedef üretimini (Hill fonksiyonu) hesapla
        p_target = compute_gate_targets(
            gate_type=self.gate_type,
            signal_a=self.signal_a,
            signal_b=self.signal_b,
            health=self.health,
            K=cfg.K,
            n=cfg.n,
            input_a_val=input_a,
            input_b_val=input_b,
            signal_out=self.signal_out,
        )

        # 2. Biyolojik gecikme, yıkım ve gürültü ile protein konsantrasyonunu güncelle
        self.protein_out = update_protein(
            protein_out=self.protein_out,
            p_target=p_target,
            health=self.health,
            dt=cfg.dt,
            alpha=cfg.alpha,
            gamma=cfg.gamma,
            sigma=cfg.sigma,
            rng=self.rng,
            gate_type=self.gate_type,
        )

        # 3. 2D Difüzyon (Plazmodezmata) + Bozunma + Salınım:
        #    S_{t+1} = S_t + D * Lap(S_t) - delta * S_t + beta * P_t
        # CFL kararlılık güvencesi: 4 * D_eff + drift_x + delta <= 0.95
        max_stable_d = max(0.0, (0.95 - self.drift_x - cfg.delta) / 4.0)
        d_eff = min(float(cfg.D), max_stable_d)

        is_in_a = (self.gate_type == GateType.INPUT_A) & alive_bool
        is_in_b = (self.gate_type == GateType.INPUT_B) & alive_bool
        is_logic_or_relay = (
            (self.gate_type == GateType.AND)
            | (self.gate_type == GateType.OR)
            | (self.gate_type == GateType.NOT)
            | (self.gate_type == GateType.RELAY)
        ) & alive_bool

        # Kanal A kaynağı: INPUT_A protein salar; aktif rölede canlı doku dalgayı güçlendirir
        src_a = np.where(is_in_a, self.protein_out, 0.0)
        if cfg.active_relay:
            relay_a_mask = is_logic_or_relay & (~is_in_a)
            src_a = src_a + np.where(
                relay_a_mask, hill_function(self.signal_a, K=cfg.K, n=cfg.n), 0.0
            )

        # Kanal B kaynağı: INPUT_B protein salar; aktif rölede canlı doku dalgayı güçlendirir
        src_b = np.where(is_in_b, self.protein_out, 0.0)
        if cfg.active_relay:
            relay_b_mask = is_logic_or_relay & (~is_in_b)
            src_b = src_b + np.where(
                relay_b_mask, hill_function(self.signal_b, K=cfg.K, n=cfg.n), 0.0
            )

        # Çıkış kanalı: Mantık/röle hücrelerinin ürettiği protein_out komşu OUTPUT'a yayılır
        is_output = (self.gate_type == GateType.OUTPUT) & alive_bool
        src_out = np.where(is_logic_or_relay, self.protein_out, 0.0)
        if cfg.active_relay:
            src_out = src_out + np.where(
                is_output, hill_function(self.signal_out, K=cfg.K, n=cfg.n), 0.0
            )

        lap_a = self._masked_laplacian(self.signal_a, alive)
        lap_b = self._masked_laplacian(self.signal_b, alive)
        lap_out = self._masked_laplacian(self.signal_out, alive)

        drift_a = self._upwind_drift_x(self.signal_a, alive)
        drift_b = self._upwind_drift_x(self.signal_b, alive)
        drift_out = self._upwind_drift_x(self.signal_out, alive)

        self.signal_a = np.clip(
            (self.signal_a + d_eff * lap_a + drift_a - cfg.delta * self.signal_a + cfg.beta * src_a)
            * alive,
            0.0,
            1.0,
        )
        self.signal_b = np.clip(
            (self.signal_b + d_eff * lap_b + drift_b - cfg.delta * self.signal_b + cfg.beta * src_b)
            * alive,
            0.0,
            1.0,
        )
        self.signal_out = np.clip(
            (self.signal_out + d_eff * lap_out + drift_out - cfg.delta * self.signal_out + cfg.beta * src_out)
            * alive,
            0.0,
            1.0,
        )

        # INPUT hücrelerinin kendi sinyal kanallarını dış girdiyle senkron tut
        self.signal_a = np.where(is_in_a, self.protein_out, self.signal_a)
        self.signal_b = np.where(is_in_b, self.protein_out, self.signal_b)

        self.step_count += 1

    def apply_damage(
        self,
        damage_ratio: float,
        region: tuple[slice, slice] | None = None,
        protect_io: bool = True,
    ) -> int:
        """Belirtilen bölgede rastgele hücreleri DEAD durumuna çeker.

        Returns:
            Yeni öldürülen hücre sayısı.
        """
        ratio = float(np.clip(damage_ratio, 0.0, 1.0))
        if ratio <= 0.0:
            return 0

        mask = (self.health > 0.0) & (self.gate_type != GateType.DEAD)
        if protect_io:
            mask = mask & (
                (self.gate_type != GateType.INPUT_A)
                & (self.gate_type != GateType.INPUT_B)
                & (self.gate_type != GateType.OUTPUT)
            )

        if region is not None:
            region_mask = np.zeros_like(mask, dtype=bool)
            region_mask[region] = True
            mask = mask & region_mask

        candidate_indices = np.flatnonzero(mask)
        if candidate_indices.size == 0:
            return 0

        n_kill = int(round(candidate_indices.size * ratio))
        if n_kill <= 0:
            return 0

        chosen = self.rng.choice(candidate_indices, size=n_kill, replace=False)
        flat_gate = self.gate_type.ravel()
        flat_health = self.health.ravel()
        flat_sa = self.signal_a.ravel()
        flat_sb = self.signal_b.ravel()
        flat_sout = self.signal_out.ravel()
        flat_p = self.protein_out.ravel()

        flat_gate[chosen] = GateType.DEAD
        flat_health[chosen] = 0.0
        flat_sa[chosen] = 0.0
        flat_sb[chosen] = 0.0
        flat_sout[chosen] = 0.0
        flat_p[chosen] = 0.0

        return n_kill

    def apply_mutation(
        self,
        mutation_fraction: float,
        protect_io: bool = True,
        max_cumulative_ratio: float | None = None,
    ) -> int:
        """Rastgele sağlıklı mantık hücrelerinin kapı tipini bozar (NOT veya DEAD yapar).

        Args:
            mutation_fraction: Toplam mutasyona açık hücre sayısının kaçta kaçının
                bu çağrıda mutasyona uğratılacağı (0.0 - 1.0).
            protect_io: True ise INPUT_A, INPUT_B ve OUTPUT hücreleri korunur.
            max_cumulative_ratio: Verilirse kümülatif mutasyon oranının bu tavanı
                aşması engellenir.

        Returns:
            Bu çağrıda yeni mutasyona uğrayan hücre sayısı.
        """
        frac = float(np.clip(mutation_fraction, 0.0, 1.0))
        if frac <= 0.0:
            return 0

        mutable_base = self.initial_gate_type != GateType.DEAD
        if protect_io:
            mutable_base = (
                mutable_base
                & (self.initial_gate_type != GateType.INPUT_A)
                & (self.initial_gate_type != GateType.INPUT_B)
                & (self.initial_gate_type != GateType.OUTPUT)
            )
        total_mutable = int(np.sum(mutable_base))
        if total_mutable == 0:
            return 0

        already_mutated = int(np.sum(self.mutated_mask & mutable_base))

        mask = (self.health > 0.0) & (~self.mutated_mask) & mutable_base
        candidates = np.flatnonzero(mask)
        if candidates.size == 0:
            return 0

        n_mut = int(round(total_mutable * frac))
        if n_mut <= 0:
            return 0

        if max_cumulative_ratio is not None:
            cap_ratio = float(np.clip(max_cumulative_ratio, 0.0, 1.0))
            max_total = int(np.floor(total_mutable * cap_ratio + 1e-9))
            remaining_budget = max(0, max_total - already_mutated)
            n_mut = min(n_mut, remaining_budget)

        n_mut = min(n_mut, candidates.size)
        if n_mut <= 0:
            return 0

        chosen = self.rng.choice(candidates, size=n_mut, replace=False)

        flat_gate = self.gate_type.ravel()
        flat_health = self.health.ravel()
        flat_mut = self.mutated_mask.ravel()
        flat_p = self.protein_out.ravel()
        flat_sa = self.signal_a.ravel()
        flat_sb = self.signal_b.ravel()
        flat_sout = self.signal_out.ravel()

        # Yarısı ters kapıya (NOT / OR bozulması), yarısı DEAD durumuna geçer
        roll = self.rng.random(size=n_mut)
        to_dead = chosen[roll < 0.5]
        to_flip = chosen[roll >= 0.5]

        if to_dead.size > 0:
            flat_gate[to_dead] = GateType.DEAD
            flat_health[to_dead] = 0.0
            flat_p[to_dead] = 0.0
            flat_sa[to_dead] = 0.0
            flat_sb[to_dead] = 0.0
            flat_sout[to_dead] = 0.0

        if to_flip.size > 0:
            # AND/OR/RELAY -> NOT, NOT -> AND şeklinde kapı fonksiyonu bozulur
            cur = flat_gate[to_flip]
            flat_gate[to_flip] = np.where(cur == GateType.NOT, GateType.AND, GateType.NOT)

        flat_mut[chosen] = True
        return int(n_mut)

    @property
    def dead_ratio(self) -> float:
        """Izgaradaki ölü hücre oranı (0.0 - 1.0)."""
        return float(np.mean(self.gate_type == GateType.DEAD))

    @property
    def mutation_ratio(self) -> float:
        """Başlangıçtaki değiştirilebilir hücreler içinde mutasyona uğrayan oran (0.0 - 1.0)."""
        mutable = (
            (self.initial_gate_type != GateType.DEAD)
            & (self.initial_gate_type != GateType.INPUT_A)
            & (self.initial_gate_type != GateType.INPUT_B)
            & (self.initial_gate_type != GateType.OUTPUT)
        )
        total = int(np.sum(mutable))
        if total == 0:
            return 0.0
        return float(np.sum(self.mutated_mask & mutable) / total)
