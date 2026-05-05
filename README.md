# Near-Earth Object Risk Analytics Platform 🚀

NASA NeoWs (Near Earth Object Web Service) API'sini kullanarak, Dünya'ya yakın geçen asteroidleri analiz eden ve risk değerlendirmesi yapan Python projesi.

## 📋 Proje Hakkında

Bu proje:
- NASA API'sinden **6 aylık** asteroid verisi çeker
- Verileri temizler ve düzenler
- Her asteroid için **risk skoru** hesaplar
- **6 farklı grafik** oluşturur
- Sonuçları CSV ve PNG olarak kaydeder

## 🛠️ Kurulum

### Gerekli Kütüphaneler

```bash
pip install requests pandas numpy matplotlib seaborn
```

### Çalıştırma

```bash
python main.py
```

## 📊 Risk Skoru Nasıl Hesaplanıyor?

Risk skoru 3 faktöre dayanır:

| Faktör | Ağırlık | Mantık |
|--------|---------|--------|
| Büyüklük | %45 | Büyük asteroid = yüksek risk |
| Hız | %35 | Hızlı asteroid = yüksek risk |
| Yakınlık | %20 | Dünya'ya yakın = yüksek risk |

### Risk Kategorileri
- 🔴 **High Risk**: Skor ≥ 0.70
- 🟡 **Medium Risk**: Skor ≥ 0.40
- 🟢 **Low Risk**: Skor < 0.40

## 📁 Proje Yapısı

```
asteroid-risk-platform/
├── data/
│   └── asteroids.csv        # İşlenmiş asteroid verileri
├── visuals/
│   ├── risk_distribution.png    # Risk dağılımı pasta grafiği
│   ├── speed_vs_risk.png        # Hız vs Risk scatter plot
│   ├── hazardous_count.png      # Tehlikeli/güvenli bar chart
│   ├── diameter_histogram.png   # Çap dağılımı histogramı
│   ├── size_vs_risk.png         # Büyüklük vs Risk boxplot
│   └── correlation_heatmap.png  # Korelasyon ısı haritası
├── main.py                  # Ana program dosyası
└── README.md                # Bu dosya
```

## 🔧 OOP Sınıf Yapısı

| Sınıf | Görevi |
|-------|--------|
| `NasaNeoClient` | NASA API'den veri çeker |
| `AsteroidCleaner` | Ham veriyi temizler |
| `RiskEngine` | Risk skoru hesaplar |
| `AsteroidAnalyzer` | Analizleri yapar |
| `Visualizer` | Grafikleri üretir |

## 🔑 API Key

Proje NASA API key kullanır. Ücretsiz key almak için: [NASA API Portal](https://api.nasa.gov/)
