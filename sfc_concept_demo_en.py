"""
Symbiotic Field Computing (SFC) — Visual Concept Demo
Author: Cengiz Yurdunuseven
License: CC BY 4.0

IMPORTANT: This file is not a proof. It is a simple model running on an
ordinary computer, written to illustrate the ideas in the manifesto. All
values are in arbitrary units (a.u.) and do not represent real physical
measurements.

Ideas visualized:
1. Random ambient collisions (broadband noise vs. target resonance band)
2. Resonance filter (non-matching collisions are discarded)
3. Fractal time integration (fast events accumulating in slow memory)
4. Human + AI partnership reading patterns and updating constraints
5. Ecological finitude (reset to natural ground state when TTL expires)
"""

import random
import time


class SymbioticFieldDemo:
    def __init__(
        self,
        target_freq: float = 1.42,          # a.u. — target resonance frequency
        resonance_tolerance: float = 0.03,  # a.u. — width of the resonance band
        min_energy: float = 0.018,          # a.u. — minimum energy required to lock
        maturation_threshold: float = 0.72, # a.u. — pattern maturation threshold in slow memory
        ttl_cycles: int = 12,
    ):
        # Layers I & II: Resonance and equilibrium constraints
        self.target_freq = target_freq
        self.resonance_tolerance = resonance_tolerance
        self.min_energy = min_energy

        # Layer III: Slow integrator memory (crystal / biological matrix model)
        self.slow_memory = 0.0
        self.maturation_threshold = maturation_threshold
        self.natural_relaxation_rate = 0.04  # Natural relaxation (decay per cycle)

        # Principle 6: Ecological finitude (TTL)
        self.ttl_cycles = ttl_cycles
        self.elapsed_cycles = 0
        self.active = True

        # Statistics
        self.total_ambient_hits = 0
        self.resonant_locks = 0
        self.matured_patterns = 0

    def _generate_ambient_flux(self, sample_count: int = 5000):
        """
        Layer IV (Photonic & Atomic Field) model:
        Generates random frequency/energy collisions.
        Most are background noise; a small portion lies near the resonance band.
        """
        events = []
        for _ in range(sample_count):
            # 88% broadband noise, 12% fluctuations near the target band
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

        # 1. TTL check (Principle 6: Self-reset)
        if self.elapsed_cycles > self.ttl_cycles:
            self.dissolve_and_reset()
            return

        # 2. Random particle flux from the environment (Layer IV)
        ambient_events = self._generate_ambient_flux(sample_count=5000)
        self.total_ambient_hits += len(ambient_events)

        # 3. Resonance filter (Principle 2: selective state lock, not commands)
        cycle_locks = 0
        accumulated_energy = 0.0

        for freq, energy in ambient_events:
            freq_match = abs(freq - self.target_freq) <= self.resonance_tolerance
            energy_match = energy >= self.min_energy

            if freq_match and energy_match:
                cycle_locks += 1
                accumulated_energy += energy
            # In the vision, this filtering is imagined as a passive physical filter;
            # in this demo it is modeled with a simple condition check.

        self.resonant_locks += cycle_locks

        # 4. Slow memory accumulation (Principle 4: fast events -> slow matter)
        gain = accumulated_energy * 0.085
        self.slow_memory = max(
            0.0, self.slow_memory + gain - self.natural_relaxation_rate
        )

        # 5. Status report
        bar_len = min(25, int((self.slow_memory / self.maturation_threshold) * 25))
        bar = "█" * bar_len + "░" * (25 - bar_len)
        print(
            f"[Cycle {self.elapsed_cycles:02d}/{self.ttl_cycles:02d}] "
            f"Noise: {len(ambient_events) - cycle_locks:4d} | "
            f"Resonant Locks: {cycle_locks:3d} | "
            f"Slow Memory: {self.slow_memory:.3f}/{self.maturation_threshold:.2f} a.u. [{bar}]"
        )

        # 6. Macro pattern maturation & symbiotic bridge (Principle 5: Human + AI)
        if self.slow_memory >= self.maturation_threshold:
            self.matured_patterns += 1
            print(
                f"   >>> [SYMBIO_BRIDGE] Macro pattern matured! (#{self.matured_patterns}) "
                f"Local AI summarized the pattern -> presented to human intuition."
            )
            self.slow_memory *= 0.35

            if self.matured_patterns == 1:
                self.rebind_constraint(new_target_freq=1.45)

    def rebind_constraint(self, new_target_freq: float):
        """Principle 5: Live constraint update through human intuition and AI partnership (TTL kept)."""
        old_freq = self.target_freq
        self.target_freq = new_target_freq
        print(
            f"   >>> [HUMAN_INTUITION] Constraint updated: "
            f"{old_freq:.2f} -> {self.target_freq:.2f} a.u. (TTL kept)"
        )

    def dissolve_and_reset(self):
        """Principle 6: Return to natural ground state when the lifetime expires."""
        self.active = False
        self.slow_memory = 0.0
        print("\n" + "=" * 72)
        print("[LIFECYCLE EXPIRED] TTL expired -> DISSOLVE_CONSTRAINTS")
        print("All resonance constraints dissolved; model reset to its natural ground state.")
        print(
            f"Summary: {self.resonant_locks:,} resonant locks filtered from "
            f"{self.total_ambient_hits:,} random collisions | "
            f"{self.matured_patterns} macro patterns formed."
        )
        print("(Note: This is a visual demo, not an experimental result.)")
        print("=" * 72)


if __name__ == "__main__":
    print("=== Symbiotic Field Computing (SFC) — Visual Concept Demo ===\n")
    field = SymbioticFieldDemo()

    while field.active:
        field.step()
        time.sleep(0.25)
