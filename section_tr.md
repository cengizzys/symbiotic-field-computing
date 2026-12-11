## Yazılım Simülasyonu Sonuçları (v1.2)

> ⚠️ Bunlar sıradan bir bilgisayarda çalışan bir **yazılım simülasyonunun** sonuçlarıdır. Fikrin *mantığını* test eder (karmaşık bir ortam cevap verir, basit bir okuyucu bu cevabı yorumlar); gerçek atomların, kristallerin ya da miseliyumun bunu yapıp yapamayacağını göstermez.

SFC'nin temel yapısı (bir girdiye cevap veren bir ortam ve bu cevabı okuyan basit bir "bağlayıcı" katman) **fiziksel reservoir computing** ile örtüşür. İlk zemin adımı olarak `sfc_esn_experiment.py` bir Echo State Network kurar: 300 düğümlü, rastgele ve **eğitilmeyen** bir rezervuar ("ortam" yerine) ve yalnızca eğitilen basit bir doğrusal okuyucu ("bağlayıcı zeka" yerine). Görev, kaotik bir zaman serisinin (Mackey-Glass) 10 adım sonrasını tahmin etmektir. Hatalar NRMSE ile verilmiştir (düşük iyi, 0 mükemmel); her değer 5 rastgele tohumun ortalamasıdır.

| Koşul | NRMSE |
| --- | --- |
| Temiz rezervuar (300 düğüm) | 0.046 |
| Düğümlerin %20'si bozuk | 0.101 |
| Düğümlerin %50'si bozuk | 0.214 |
| Düğümlerin %80'i bozuk | 0.322 |
| Düğümlerin %95'i bozuk | 0.488 |
| 10 düğüm | 0.515 |
| 100 düğüm | 0.164 |
| 600 düğüm | 0.021 |
| Küçük gürültü (0.001) | 0.239 |
| Gürültü (0.01) | 0.393 |
| Güçlü gürültü (0.1) | 0.574 |

**Bunlar neyi düşündürüyor:**

1. **Temel yapı çalışıyor.** Eğitilmemiş rastgele bir sistem ve üstünde basit, eğitilmiş bir okuyucu, kaotik bir seriyi doğru biçimde tahmin edebiliyor.
2. **Kusurlu birimler tolere ediliyor.** Çok sayıda düğüm bozulduğunda performans aniden değil, kademeli olarak düşüyor; daha çok düğüm daha iyi sonuç veriyor. Bu, çok sayıda ucuz ve kusurlu birim kullanma fikrini destekliyor.
3. **Asıl engel gürültü.** Çok küçük bir gürültü bile hatayı birkaç kat artırdı ve okuyucunun regularizasyonunu değiştirmek bu farkı kapatmadı. Gerçek doğal ortamlar muhtemelen bu modelden çok daha gürültülü olduğundan, doğal bir ortamın hesaplama için yeterince temiz olup olmadığı kritik açık sorudur.
4. **Hafıza sınırlı.** 300 düğümlü rezervuar, spektral yarıçapa bağlı olarak geçmiş girdiden yaklaşık 13–22 adım etkin hafıza tuttu (teorik üst sınır 300). Bu, "yavaş hafıza" fikri için gerçekçi bir ölçü sunuyor.

**Sınırlar:** düğümler idealleştirilmiş (`tanh`) birimlerdir, gürültü basit rastgele sayılarla modellenmiştir ve hiçbir şey fiziksel bir malzeme üzerinde denenmemiştir. Çalıştırmak için: `python sfc_esn_experiment.py` (`numpy` gerekir).
