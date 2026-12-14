"""SFC-BioSim varsayılan biyolojik sabitleri ve hücre kapı tanımları."""

from dataclasses import dataclass
from enum import IntEnum


class GateType(IntEnum):
    """Doku ızgarasındaki genetik mantık kapısı ve hücre tipleri."""

    DEAD = 0
    INPUT_A = 1
    INPUT_B = 2
    AND = 3
    OR = 4
    NOT = 5
    RELAY = 6
    OUTPUT = 7


GATE_LABELS: dict[int, str] = {
    GateType.DEAD: "DEAD",
    GateType.INPUT_A: "INPUT_A",
    GateType.INPUT_B: "INPUT_B",
    GateType.AND: "AND",
    GateType.OR: "OR",
    GateType.NOT: "NOT",
    GateType.RELAY: "RELAY",
    GateType.OUTPUT: "OUTPUT",
}


@dataclass
class BioConfig:
    """Biyolojik simülasyon ve difüzyon parametreleri."""

    # Izgara boyutu (grid_size x grid_size)
    grid_size: int = 50

    # Zaman adımı
    dt: float = 0.5

    # Hill fonksiyonu parametreleri: f(x) = x^n / (K^n + x^n)
    K: float = 0.5
    n: float = 4.0

    # Protein üretim (alpha) ve doğal yıkım (gamma) hızları
    alpha: float = 0.8
    gamma: float = 0.8

    # 2D Difüzyon (Plazmodezmata) parametreleri
    D: float = 0.18       # Difüzyon katsayısı (4 komşu kararlılık sınırı <= 0.25)
    delta: float = 0.05   # Sinyalin ortamda bozunma oranı
    beta: float = 0.18    # Hücrenin ürettiği sinyali komşulara salma oranı
    neighbor_mode: int = 4  # 4 veya 8 komşu difüzyon çekirdeği

    # Biyolojik gürültü standart sapması (eta ~ N(0, sigma^2))
    sigma: float = 0.02

    # Mantıksal 1/0 eşiği
    activation_threshold: float = 0.5

    # Aktif rejeneratif yayılım (uzun mesafe dalga iletimi)
    active_relay: bool = True

    # Tekrarlanabilirlik için rastgele tohum
    seed: int = 42
