# SFC-BioSim: Bitki Hücresi Tabanlı Genetik Mantık ve Sinyal Yayılımı Simülatörü

**SFC-BioSim**, Simbiyotik Alan Bilişimi (SFC) mimarisinin biyolojik hesaplama katmanını dijital ortamda test eden, tamamen vektörize (NumPy + SciPy `convolve2d`) 2 boyutlu bir hücresel simülasyon düzeneğidir.

> **Kapsam ve Dürüstlük Notu:** Bu yazılım, gerçek biyolojik dokular üzerinde yapılmış ıslak laboratuvar (wet-lab) deneylerinin kanıtı değil; Hill fonksiyonu tabanlı genetik mantık, 2D plazmodezmata difüzyonu, doku hasarı altında **hata toleranslı yeniden yönlendirme (fault-tolerant rerouting)** ve kümülatif mutasyon stresini test eden bir sayısal modeldir.

---

## Metrik Tanımları ve Metodoloji

### 1. T1 — Doğruluk Metrikleri Ayrımı
Senaryo 1'de (`00`, `01`, `10`, `11` fazları) iki farklı doğruluk metriği ayrı ayrı hesaplanır ve raporlanır:

1. **Kapı Doğruluk Tablosu Uyumu (`gate_truth_table_accuracy_pct`):**
   - Her fazın kararlı okuma penceresindeki (fazın son %25'i) mantık bloğu ortalama protein çıktısının (`output_mean >= 0.5`), o fazın ideal dijital çıktısıyla uyuşup uyuşmadığını ölçer.
   - 4 faz üzerinden `%0`, `%25`, `%50`, `%75` veya `%100` değerini alır.
2. **Okuma Penceresi Hücre Doğruluğu (`settled_cell_accuracy_pct`):**
   - Her fazın kararlı okuma penceresinde (son %25) okuma bölgesindeki **bireysel hücrelerin** yüzde kaçının eşik değerinin doğru tarafında (`>= 0.5` veya `< 0.5`) kaldığını ölçer.
   - Bu metrik, biyolojik gürültünün ($\sigma$) hücre popülasyonu üzerindeki anlık etkisini gösterir; faz geçişlerindeki fiziksel yayılım gecikmesini hata olarak saymamak için yalnızca kararlı pencere üzerinden alınır.

### 2. Ayrıştırılmış Sinyal Kalitesi (Uzamsal vs. Zamansal)
Tek bir bulanık "SNR" metriği yerine, sinyal kalitesi fiziksel olarak anlamlı iki ayrı ölçüte ayrılmıştır:

1. **Bölge İçi Homojenlik (`spatial_homogeneity_pct` ve `spatial_snr_db`):**
   - Okuma bölgesindeki hücrelerin kendi aralarındaki uzamsal tutarlılığını ölçer:
     $$\text{Homojenlik (\%)} = \text{clip}\!\left(\left(1 - \frac{\overline{\sigma_{\text{uzamsal}}}}{\max(\overline{\mu}, 0.5)}\right) \times 100,\; 0,\; 100\right)$$
     $$\text{SNR}_{\text{uzamsal}} = 10 \log_{10}\!\left(\frac{\overline{\mu}^2}{\max(\overline{\sigma_{\text{uzamsal}}^2}, 10^{-6})}\right)$$
2. **Zaman İçi Kararlılık (`temporal_stability_pct` ve `temporal_snr_db`):**
   - Kararlı pencerede bölge ortalamasının zaman adımları boyunca ne kadar sabit kaldığını ölçer (Senaryo 1'de faz içi pencerelerde ayrı ayrı ölçülerek kasıtlı `0 ↔ 1` geçişlerinin gürültü sayılması engellenir):
     $$\text{Kararlılık (\%)} = \text{clip}\!\left(\left(1 - \frac{\sigma_{\text{zamansal}}}{\max(\overline{\mu}, 0.5)}\right) \times 100,\; 0,\; 100\right)$$
     $$\text{SNR}_{\text{zamansal}} = 10 \log_{10}\!\left(\frac{\overline{\mu}^2}{\max(\text{Var}_{\text{zamansal}}, 10^{-6})}\right)$$

### 3. T3 — Hasar Dayanıklılığı: Fault-Tolerant Rerouting (Yeniden Yönlendirme)
Senaryo 3'te merkez dokudaki hücrelerin %25–30'u `DEAD` durumuna çekildiğinde ölü hücreler biyolojik olarak yenilenmez (**self-healing değil**); `DEAD` hücreler sıfır-akı (Neumann) fiziksel engeli olarak kalır ve sinyal akışı sağlam kalan komşu dokular üzerinden dolaşarak (**fault-tolerant propagation / rerouting**) çıkışa ulaşmaya devam eder.

### 4. T4 — Kümülatif Mutasyon Davranışı
`TissueEngine.apply_mutation(...)` daha önce mutasyona uğramamış (`~mutated_mask`) ve I/O dışı sağlıklı hücreler arasından tekrar seçmeden örnekleme yapar. `max_cumulative_ratio` parametresi sayesinde kümülatif mutasyon oranı (`engine.mutation_ratio`) hedef tavanı asla aşmaz ve Senaryo 4'ün planlanan adımları boyunca hedef orana monoton biçimde ulaşır.

---

## Kurulum ve Çalıştırma

```powershell
pip install -r requirements.txt
streamlit run app.py
```

### Birim Testleri
```powershell
pytest -v test_sfc_biosim.py
```
