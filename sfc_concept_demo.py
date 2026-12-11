"""
Symbiotic Field Computing (SFC) — Kavramsal Görsel Demo
Author: Cengiz Yurdunuseven
License: CC BY 4.0

ÖNEMLİ: Bu dosya bir kanıt değildir. Manifestodaki fikirleri anlatmak için
sıradan bir bilgisayarda çalışan basit bir modeldir. Tüm değerler soyut
birimlerdedir (a.u.) ve gerçek fiziksel ölçümleri temsil etmez.

Görselleştirilen fikirler:
1. Ortamdaki rastgele çarpışmalar (geniş bant gürültü vs. hedef rezonans bandı)
2. Rezonans süzgeci (uyumsuz çarpışmaların elenmesi)
3. Fraktal zaman entegrasyonu (hızlı olayların yavaş bellekte birikmesi)
4. İnsan + AI ortaklığıyla desen okuma ve kısıt güncelleme
5. Ekolojik sonluluk (TTL dolunca doğal taban durumuna sıfırlanma)
"""

import random
import time


class SymbioticFieldDemo:
    def __init__(
        self,
        target_freq: float = 1.42,          # a.u. — hedef rezonans frekansı
        resonance_tolerance: float = 0.03,  # a.u. — rezonans bandı genişliği
        min_energy: float = 0.018,          # a.u. — kilitlenme için gereken asgari enerji
        maturation_threshold: float = 0.72, # a.u. — yavaş bellekte desen olgunlaşma eşiği
        ttl_cycles: int = 12,
    ):
        # Katman I & II: Rezonans ve Denge Kısıtları
        self.target_freq = target_freq
        self.resonance_tolerance = resonance_tolerance
        self.min_energy = min_energy

        # Katman III: Yavaş Entegratör Bellek (Kristal / Biyolojik Matris modeli)
        self.slow_memory = 0.0
        self.maturation_threshold = maturation_threshold
        self.natural_relaxation_rate = 0.04  # Doğal gevşeme (her döngüde azalma)

        # İlke 6: Ekolojik Sonluluk (TTL)
        self.ttl_cycles = ttl_cycles
        self.elapsed_cycles = 0
        self.active = True

        # İstatistikler
        self.total_ambient_hits = 0
        self.resonant_locks = 0
        self.matured_patterns = 0

    def _generate_ambient_flux(self, sample_count: int = 5000):
        """
        Katman IV (Fotonik & Atomik Alan) modeli:
        Rastgele frekans/enerji çarpışmaları üretir.
        Çoğu arka plan gürültüsüdür; küçük bir kısmı rezonans bandına yakındır.
        """
        events = []
        for _ in range(sample_count):
            # %88 geniş bant gürültü, %12 hedef banda yakın dalgalanma
            if random.random() < 0.88:
                freq = random.uniform(0.1, 3.0)
            else:
                freq = random.gauss(self.target_freq, 0.05)

            energy = random.uniform(0.001, 0.030)
            events.append((freq, energy))
        return events

    def step(self):
        if not self.active:
            return

        self.elapsed_cycles += 1

        # 1. TTL Kontrolü (İlke 6: Kendi Kendini Sıfırlama)
        if self.elapsed_cycles > self.ttl_cycles:
            self.dissolve_and_reset()
            return

        # 2. Ortamdan Rastgele Parçacık Akışı (Katman IV)
        ambient_events = self._generate_ambient_flux(sample_count=5000)
        self.total_ambient_hits += len(ambient_events)

        # 3. Rezonans Süzgeci (İlke 2: Emir değil, seçici durum kilidi)
        cycle_locks = 0
        accumulated_energy = 0.0

        for freq, energy in ambient_events:
            freq_match = abs(freq - self.target_freq) <= self.resonance_tolerance
            energy_match = energy >= self.min_energy

            if freq_match and energy_match:
                cycle_locks += 1
                accumulated_energy += energy
            # Vizyonda bu süzme pasif bir fiziksel filtre olarak hayal edilir;
            # bu demoda ise basit bir koşul kontrolüyle modellenmiştir.

        self.resonant_locks += cycle_locks

        # 4. Yavaş Bellek Birikimi (İlke 4: Hızlı olaylar -> Yavaş madde)
        gain = accumulated_energy * 0.085
        self.slow_memory = max(
            0.0, self.slow_memory + gain - self.natural_relaxation_rate
        )

        # 5. Durum Raporu
        bar_len = min(25, int((self.slow_memory / self.maturation_threshold) * 25))
        bar = "█" * bar_len + "░" * (25 - bar_len)
        print(
            f"[Döngü {self.elapsed_cycles:02d}/{self.ttl_cycles:02d}] "
            f"Gürültü: {len(ambient_events) - cycle_locks:4d} | "
            f"Rezonans Kilidi: {cycle_locks:3d} | "
            f"Yavaş Bellek: {self.slow_memory:.3f}/{self.maturation_threshold:.2f} a.u. [{bar}]"
        )

        # 6. Makro Desen Olgunlaşması & Simbiyotik Köprü (İlke 5: İnsan + AI)
        if self.slow_memory >= self.maturation_threshold:
            self.matured_patterns += 1
            print(
                f"   >>> [SYMBIO_BRIDGE] Makro desen olgunlaştı! (#{self.matured_patterns}) "
                f"Yerel AI deseni özetledi -> İnsan sezgisine sunuldu."
            )
            self.slow_memory *= 0.35

            if self.matured_patterns == 1:
                self.rebind_constraint(new_target_freq=1.45)

    def rebind_constraint(self, new_target_freq: float):
        """İlke 5: İnsan sezgisi ve AI ortaklığıyla canlı kısıt güncellemesi (TTL korunur)."""
        old_freq = self.target_freq
        self.target_freq = new_target_freq
        print(
            f"   >>> [HUMAN_INTUITION] Kısıt güncellendi: "
            f"{old_freq:.2f} -> {self.target_freq:.2f} a.u. (TTL korundu)"
        )

    def dissolve_and_reset(self):
        """İlke 6: Yaşam süresi dolduğunda doğal taban durumuna dönüş."""
        self.active = False
        self.slow_memory = 0.0
        print("\n" + "=" * 72)
        print("[LIFECYCLE EXPIRED] TTL süresi doldu -> DISSOLVE_CONSTRAINTS")
        print("Tüm rezonans kısıtları çözüldü; model doğal taban durumuna sıfırlandı.")
        print(
            f"Özet: {self.total_ambient_hits:,} rastgele çarpışmadan "
            f"{self.resonant_locks:,} rezonans kilidi süzüldü | "
            f"{self.matured_patterns} makro desen oluştu."
        )
        print("(Not: Bu bir görsel demodur, deneysel bir sonuç değildir.)")
        print("=" * 72)


if __name__ == "__main__":
    print("=== Symbiotic Field Computing (SFC) — Kavramsal Görsel Demo ===\n")
    field = SymbioticFieldDemo()

    while field.active:
        field.step()
        time.sleep(0.25)
