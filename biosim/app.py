"""SFC-BioSim Streamlit İnteraktif Kontrol Paneli ve Canlı Simülasyon Arayüzü."""

from __future__ import annotations

import io
import time

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st
from matplotlib.colors import LinearSegmentedColormap

from config import BioConfig, GateType
from scenarios import (
    SCENARIO_NAMES,
    ScenarioContext,
    apply_manual_damage,
    compute_summary_metrics,
    setup_scenario,
    step_scenario,
)

# Özel bitki biyolojisi renk haritası: koyu yeşil -> canlı yeşil -> parlak sarı
PLANT_CMAP = LinearSegmentedColormap.from_list(
    "sfc_plant",
    ["#09260c", "#14521c", "#2d8a34", "#8fd129", "#ffee32"],
)


def _render_heatmap_figure(ctx: ScenarioContext, view_mode: str = "Protein Çıktısı") -> plt.Figure:
    """Dokunun 2D canlı ısı haritasını oluşturur (ölü hücreler koyu gri/siyah)."""
    eng = ctx.engine
    if view_mode == "Sinyal A":
        field = eng.signal_a
        title = f"2D Doku — Sinyal A (Adım {eng.step_count}/{ctx.total_steps})"
    elif view_mode == "Sinyal B":
        field = eng.signal_b
        title = f"2D Doku — Sinyal B (Adım {eng.step_count}/{ctx.total_steps})"
    else:
        field = eng.protein_out
        title = f"2D Doku Aktivasyonu — Protein Çıktısı (Adım {eng.step_count}/{ctx.total_steps})"

    # Ölü hücreleri maskeleyerek koyu gri/siyah renkte göster
    dead_mask = (eng.gate_type == GateType.DEAD) | (eng.health <= 0.0)
    masked_field = np.ma.masked_where(dead_mask, field)

    cmap = PLANT_CMAP.copy()
    cmap.set_bad(color="#22252a")

    fig, ax = plt.subplots(figsize=(5.6, 5.0), dpi=130)
    im = ax.imshow(masked_field, cmap=cmap, vmin=0.0, vmax=1.0, origin="upper")
    ax.set_title(title, fontsize=11, fontweight="bold", pad=8)
    ax.set_xlabel("X Hücre Koordinatı")
    ax.set_ylabel("Y Hücre Koordinatı")
    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("Konsantrasyon [0.0 – 1.0]")

    # Ölü hücre oranını köşeye bilgi notu olarak yaz
    ax.text(
        0.02,
        0.98,
        f"Ölü Hücre: %{eng.dead_ratio * 100:.1f} | Mutasyon: %{eng.mutation_ratio * 100:.1f}",
        transform=ax.transAxes,
        va="top",
        ha="left",
        fontsize=8.5,
        color="white",
        bbox={"facecolor": "#111418", "alpha": 0.72, "edgecolor": "none", "pad": 3},
    )
    fig.tight_layout()
    return fig


def _render_timeseries_figure(ctx: ScenarioContext) -> plt.Figure:
    """Zaman serisi ve doğruluk/mutasyon grafiğini oluşturur."""
    fig, ax1 = plt.subplots(figsize=(6.2, 5.0), dpi=130)

    if not ctx.history:
        ax1.set_title("Zaman Serisi (Simülasyonu Başlatın)", fontsize=11, fontweight="bold")
        ax1.set_xlabel("Zaman Adımı")
        ax1.set_ylabel("Sinyal / Aktivasyon [0 – 1]")
        ax1.set_ylim(-0.05, 1.05)
        ax1.grid(True, alpha=0.3)
        fig.tight_layout()
        return fig

    df = pd.DataFrame(ctx.history)

    if ctx.scenario_id == 4:
        # Senaryo 4: Mutasyon oranı arttıkça doğruluk düşüş eğrisi
        ax1.plot(df["step"], df["output_mean"], color="#2d8a34", lw=2.2, label="Doku Ort. Aktivasyon")
        ax1.plot(df["step"], df["mutation_pct"] / 100.0, color="#d9534f", ls="--", lw=1.8, label="Mutasyon Oranı (0-1)")
        ax1.axhline(ctx.engine.config.activation_threshold, color="#888888", ls=":", lw=1.2, label="Aktivasyon Eşiği")
        ax1.set_ylim(-0.05, 1.05)
        ax1.set_xlabel("Zaman Adımı")
        ax1.set_ylabel("Aktivasyon / Mutasyon Oranı")

        ax2 = ax1.twinx()
        ax2.plot(df["step"], df["accuracy_pct"], color="#f0ad4e", lw=2.0, label="Doğruluk (%)")
        ax2.set_ylabel("Doğruluk (%)", color="#b37400")
        ax2.set_ylim(-5, 105)

        lines1, labels1 = ax1.get_legend_handles_labels()
        lines2, labels2 = ax2.get_legend_handles_labels()
        ax1.legend(lines1 + lines2, labels1 + labels2, loc="lower left", fontsize=8)
        ax1.set_title("Mutasyon Stres Testi — Aktivasyon & Doğruluk Eğrisi", fontsize=11, fontweight="bold")
    else:
        ax1.plot(df["step"], df["input_a"], color="#1f77b4", ls="--", lw=1.5, alpha=0.85, label="Giriş A")
        ax1.plot(df["step"], df["input_b"], color="#9467bd", ls=":", lw=1.6, alpha=0.85, label="Giriş B")
        ax1.plot(df["step"], df["output_mean"], color="#2d8a34", lw=2.3, label="Çıkış Bölgesi Ort.")
        if ctx.scenario_id == 1:
            ax1.plot(df["step"], df["expected"], color="#e67e22", ls="-.", lw=1.6, label="İdeal Dijital Çıktı")
        if ctx.scenario_id == 3 and ctx.damage_applied:
            ax1.axvline(ctx.damage_step, color="#d9534f", ls="--", lw=1.5, label="Hasar Anı")

        ax1.set_ylim(-0.05, 1.08)
        ax1.set_xlabel("Zaman Adımı")
        ax1.set_ylabel("Sinyal / Protein [0 – 1]")

        ax2 = ax1.twinx()
        ax2.plot(df["step"], df["accuracy_pct"], color="#d4ac0d", lw=1.6, alpha=0.75, label="Doğruluk (%)")
        ax2.set_ylabel("Doğruluk (%)", color="#9a7d0a")
        ax2.set_ylim(-5, 105)

        lines1, labels1 = ax1.get_legend_handles_labels()
        lines2, labels2 = ax2.get_legend_handles_labels()
        ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", fontsize=8)
        ax1.set_title("Giriş / Çıkış Sinyalleri ve Doğruluk Oranı", fontsize=11, fontweight="bold")

    ax1.grid(True, alpha=0.28)
    fig.tight_layout()
    return fig


def _export_combined_png(ctx: ScenarioContext, view_mode: str) -> bytes:
    """Isı haritası ve zaman serisini tek yüksek çözünürlüklü PNG olarak dışa aktarır."""
    eng = ctx.engine
    field = eng.signal_a if view_mode == "Sinyal A" else (eng.signal_b if view_mode == "Sinyal B" else eng.protein_out)
    dead_mask = (eng.gate_type == GateType.DEAD) | (eng.health <= 0.0)
    masked_field = np.ma.masked_where(dead_mask, field)
    cmap = PLANT_CMAP.copy()
    cmap.set_bad(color="#22252a")

    fig, (ax_map, ax_ts) = plt.subplots(1, 2, figsize=(12.5, 5.2), dpi=180)
    im = ax_map.imshow(masked_field, cmap=cmap, vmin=0.0, vmax=1.0, origin="upper")
    ax_map.set_title(f"{SCENARIO_NAMES[ctx.scenario_id]}\n2D Doku (Adım {eng.step_count})", fontsize=10, fontweight="bold")
    ax_map.set_xlabel("X")
    ax_map.set_ylabel("Y")
    fig.colorbar(im, ax=ax_map, fraction=0.046, pad=0.04)

    if ctx.history:
        df = pd.DataFrame(ctx.history)
        ax_ts.plot(df["step"], df["input_a"], ls="--", label="Giriş A", color="#1f77b4")
        ax_ts.plot(df["step"], df["input_b"], ls=":", label="Giriş B", color="#9467bd")
        ax_ts.plot(df["step"], df["output_mean"], lw=2.2, label="Çıkış Ort.", color="#2d8a34")
        ax_ts.plot(df["step"], df["accuracy_pct"] / 100.0, lw=1.6, label="Doğruluk (0-1)", color="#d4ac0d")
        ax_ts.legend(loc="best", fontsize=8)
    ax_ts.set_title("Zaman Serisi ve Doğruluk", fontsize=10, fontweight="bold")
    ax_ts.set_xlabel("Adım")
    ax_ts.set_ylabel("Normalize Değer [0 – 1]")
    ax_ts.set_ylim(-0.05, 1.08)
    ax_ts.grid(True, alpha=0.3)

    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=180)
    plt.close(fig)
    buf.seek(0)
    return buf.getvalue()


def _create_context_from_ui(
    scenario_id: int,
    grid_size: int,
    sigma: float,
    diffusion_d: float,
    damage_pct: int,
    mutation_pct: int,
    total_steps: int,
    gate_choice: str,
) -> ScenarioContext:
    gate_map = {"AND": GateType.AND, "OR": GateType.OR, "NOT": GateType.NOT}
    cfg = BioConfig(
        grid_size=grid_size,
        sigma=sigma,
        D=diffusion_d,
    )
    return setup_scenario(
        scenario_id=scenario_id,
        config=cfg,
        total_steps=total_steps,
        target_gate=gate_map[gate_choice],
        damage_ratio=damage_pct / 100.0,
        max_mutation_rate=mutation_pct / 100.0,
    )


def main() -> None:
    st.set_page_config(
        page_title="SFC-BioSim | Simbiyotik Alan Bilişimi",
        page_icon="🌿",
        layout="wide",
    )

    st.title("🌿 SFC-BioSim: Bitki Hücresi Tabanlı Genetik Mantık ve Sinyal Yayılımı")
    st.caption(
        "Simbiyotik Alan Bilişimi (SFC) biyolojik hesaplama katmanı — 2D vektörize Hill fonksiyonu ve plazmodezmata difüzyon simülatörü."
    )

    # --- SOL PANEL: KONTROLLER ---
    with st.sidebar:
        st.header("Deney Kontrolleri")

        scenario_id = st.selectbox(
            "Deney Senaryosu",
            options=[1, 2, 3, 4],
            format_func=lambda sid: SCENARIO_NAMES[sid],
        )

        gate_choice = "AND"
        if scenario_id == 1:
            gate_choice = st.selectbox("Test Edilecek Kapı Tipi", options=["AND", "OR", "NOT"])

        st.divider()
        st.subheader("Biyolojik Parametreler")

        grid_size = st.slider("Izgara Boyutu (N × N)", min_value=24, max_value=80, value=50, step=2)
        sigma = st.slider("Biyolojik Gürültü (σ)", min_value=0.0, max_value=0.15, value=0.02, step=0.005, format="%.3f")
        diffusion_d = st.slider("Difüzyon Hızı (D)", min_value=0.04, max_value=0.24, value=0.18, step=0.01, format="%.2f")
        damage_pct = st.slider("Hasar Oranı (%)", min_value=5, max_value=60, value=28, step=1)
        mutation_pct = st.slider("Hedef Mutasyon Oranı (%)", min_value=10, max_value=80, value=50, step=5)
        total_steps = st.slider("Toplam Adım Sayısı", min_value=80, max_value=400, value=240, step=20)
        steps_per_frame = st.slider("Kare Başına Adım (Hız)", min_value=1, max_value=10, value=4, step=1)

        view_mode = st.radio(
            "Isı Haritası Katmanı",
            options=["Protein Çıktısı", "Sinyal A", "Sinyal B"],
            horizontal=True,
        )

        st.divider()
        col_b1, col_b2, col_b3 = st.columns(3)
        start_clicked = col_b1.button("▶ Başlat", use_container_width=True, type="primary")
        stop_clicked = col_b2.button("⏸ Durdur", use_container_width=True)
        reset_clicked = col_b3.button("↺ Sıfırla", use_container_width=True)

        damage_now_clicked = st.button("⚡ Anlık Hasar Uygula", use_container_width=True)

    # Parametre imzası değiştiğinde senaryoyu yeniden kur
    params_sig = (scenario_id, grid_size, sigma, diffusion_d, damage_pct, mutation_pct, total_steps, gate_choice)
    if "params_sig" not in st.session_state or st.session_state.params_sig != params_sig or reset_clicked:
        st.session_state.params_sig = params_sig
        st.session_state.ctx = _create_context_from_ui(*params_sig)
        st.session_state.running = False

    ctx: ScenarioContext = st.session_state.ctx

    if start_clicked:
        if ctx.engine.step_count >= ctx.total_steps:
            st.session_state.ctx = _create_context_from_ui(*params_sig)
            ctx = st.session_state.ctx
        st.session_state.running = True

    if stop_clicked:
        st.session_state.running = False

    if damage_now_clicked:
        killed = apply_manual_damage(ctx, damage_pct / 100.0)
        st.toast(f"Merkez dokuda {killed} hücre DEAD durumuna çekildi.", icon="⚡")

    # Simülasyon çalışıyorsa bir kare kadar adım ilerlet
    if st.session_state.running and ctx.engine.step_count < ctx.total_steps:
        for _ in range(steps_per_frame):
            if ctx.engine.step_count >= ctx.total_steps:
                st.session_state.running = False
                break
            step_scenario(ctx)

    # --- ANA EKRAN: GÖRSELLEŞTİRME ---
    col_left, col_right = st.columns([1.0, 1.1])

    with col_left:
        fig_map = _render_heatmap_figure(ctx, view_mode=view_mode)
        st.pyplot(fig_map, use_container_width=True)
        plt.close(fig_map)

    with col_right:
        fig_ts = _render_timeseries_figure(ctx)
        st.pyplot(fig_ts, use_container_width=True)
        plt.close(fig_ts)

    # --- ALT PANEL: AKADEMİK ÇIKTI VE DIŞA AKTARIM ---
    st.divider()
    metrics = compute_summary_metrics(ctx)

    m1, m2, m3, m4, m5 = st.columns(5)
    if scenario_id == 1:
        m1.metric(
            "Kapı Doğruluk Tablosu",
            f"%{metrics['gate_truth_table_accuracy_pct']:.0f}",
            help="4 fazın (00, 01, 10, 11) okuma penceresi blok ortalamasının ideal dijital çıktıyla uyumu.",
        )
        m2.metric(
            "Okuma Penceresi Hücre Doğruluğu",
            f"%{metrics['settled_cell_accuracy_pct']:.1f}",
            help="Her fazın kararlı son %25'inde eşiği doğru geçen bireysel hücre oranı.",
        )
    else:
        m1.metric(
            "Okuma Bölgesi Hücre Doğruluğu",
            f"%{metrics['settled_cell_accuracy_pct']:.1f}",
            help="Okuma bölgesinde eşiği doğru geçen hücrelerin oranı.",
        )
        m2.metric("Yayılım Gecikmesi", f"{metrics['delay_steps']:.0f} adım")

    m3.metric(
        "Bölge İçi Homojenlik",
        f"%{metrics['spatial_homogeneity_pct']:.1f}",
        delta=f"Uzamsal SNR: {metrics['spatial_snr_db']:.1f} dB",
        delta_color="off",
        help="Okuma bölgesindeki hücrelerin kendi içindeki uzamsal tutarlılığı (1 - uzamsal std / genlik).",
    )
    m4.metric(
        "Zaman İçi Kararlılık",
        f"%{metrics['temporal_stability_pct']:.1f}",
        delta=f"Zamansal SNR: {metrics['temporal_snr_db']:.1f} dB",
        delta_color="off",
        help="Kararlı durum penceresinde bölge ortalamasının zaman eksenindeki dalgalanma kararlılığı.",
    )

    if scenario_id == 3:
        m5.metric("Hasar Sonrası Çıkış Kaybı", f"%{metrics['output_loss_pct']:.1f}")
    elif scenario_id == 4:
        m5.metric(
            "Kritik Mutasyon Eşiği",
            f"%{metrics['critical_mutation_pct']:.1f}",
            delta=f"Ulaşılan: %{metrics['final_mutation_pct']:.1f}",
            delta_color="off",
        )
    elif scenario_id == 1:
        m5.metric("Yayılım Gecikmesi", f"{metrics['delay_steps']:.0f} adım")
    else:
        m5.metric("Deney Durumu", str(metrics["status"]))

    dl_col1, dl_col2, dl_col3 = st.columns([1, 1, 2])
    csv_bytes = (
        pd.DataFrame(ctx.history).to_csv(index=False).encode("utf-8")
        if ctx.history
        else b"step,input_a,input_b,expected,output_mean,accuracy_pct\n"
    )
    dl_col1.download_button(
        label="📥 Deney Verilerini CSV İndir",
        data=csv_bytes,
        file_name=f"sfc_biosim_senaryo_{scenario_id}.csv",
        mime="text/csv",
        use_container_width=True,
    )

    png_bytes = _export_combined_png(ctx, view_mode=view_mode)
    dl_col2.download_button(
        label="🖼️ Grafiği PNG Kaydet",
        data=png_bytes,
        file_name=f"sfc_biosim_senaryo_{scenario_id}.png",
        mime="image/png",
        use_container_width=True,
    )
    dl_col3.info(f"**Özet:** {metrics['status']} — İlerleme: {ctx.engine.step_count}/{ctx.total_steps} adım")

    # Canlı animasyon döngüsü
    if st.session_state.running:
        if ctx.engine.step_count < ctx.total_steps:
            time.sleep(0.03)
            st.rerun()
        else:
            st.session_state.running = False
            st.rerun()


if __name__ == "__main__":
    main()
