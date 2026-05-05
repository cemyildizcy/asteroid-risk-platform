# ============================================================
# Near-Earth Object Risk Analytics Platform
# NASA API'den asteroid verisi çekip risk analizi yapan proje
# ============================================================

# --- Gerekli kütüphaneleri import ediyoruz ---
import requests          # API'den veri çekmek için
import pandas as pd      # Veriyi tablo halinde işlemek için
import numpy as np       # Matematiksel işlemler için
import matplotlib        # Grafik çizmek için
matplotlib.use("Agg")   # GUI olmadan grafik kaydetmek için
import matplotlib.pyplot as plt
import seaborn as sns    # Daha güzel grafikler için
from datetime import datetime, timedelta  # Tarih işlemleri için
import os                # Dosya/klasör işlemleri için
import time              # Bekleme (API limiti) için

# ============================================================
# SINIF 1: NasaNeoClient - NASA API'den veri çeken sınıf
# ============================================================
class NasaNeoClient:
    """NASA NeoWs API'sine bağlanıp asteroid verilerini çeker."""

    def __init__(self, api_key):
        # API key'imizi ve endpoint URL'imizi saklıyoruz
        self.api_key = api_key
        self.base_url = "https://api.nasa.gov/neo/rest/v1/feed"

    def veri_cek(self, baslangic_tarihi, bitis_tarihi):
        """
        Belirli tarih aralığındaki asteroid verilerini çeker.
        NASA API maksimum 7 günlük aralıklar kabul ediyor,
        bu yüzden tarihleri 7'şer günlük parçalara bölüyoruz.
        """
        # Tarihleri datetime objesine çeviriyoruz
        baslangic = datetime.strptime(baslangic_tarihi, "%Y-%m-%d")
        bitis = datetime.strptime(bitis_tarihi, "%Y-%m-%d")

        # Tüm asteroid verilerini bu listede toplayacağız
        tum_asteroidler = []

        # 7'şer günlük parçalarla API'ye istek atıyoruz
        mevcut_tarih = baslangic
        while mevcut_tarih < bitis:
            # 7 gün sonrasını hesapla (ama bitiş tarihini geçmesin)
            parca_bitis = min(mevcut_tarih + timedelta(days=7), bitis)

            # API'ye gönderilecek parametreler
            parametreler = {
                "start_date": mevcut_tarih.strftime("%Y-%m-%d"),
                "end_date": parca_bitis.strftime("%Y-%m-%d"),
                "api_key": self.api_key
            }

            print(f"  Veri çekiliyor: {parametreler['start_date']} -> {parametreler['end_date']}")

            try:
                # API'ye istek gönder
                cevap = requests.get(self.base_url, params=parametreler, timeout=30)
                cevap.raise_for_status()  # Hata varsa exception fırlat
                veri = cevap.json()

                # Her gün için asteroidleri listeye ekle
                for tarih, asteroidler in veri["near_earth_objects"].items():
                    for asteroid in asteroidler:
                        tum_asteroidler.append(asteroid)

            except requests.exceptions.RequestException as hata:
                print(f"  HATA: {hata}")

            # Bir sonraki 7 günlük parçaya geç
            mevcut_tarih = parca_bitis
            time.sleep(0.5)  # API'yi yormamak için yarım saniye bekle

        print(f"\nToplam {len(tum_asteroidler)} asteroid verisi çekildi!")
        return tum_asteroidler


# ============================================================
# SINIF 2: AsteroidCleaner - Veriyi temizleyen sınıf
# ============================================================
class AsteroidCleaner:
    """Ham JSON verisini temiz bir DataFrame'e çevirir."""

    def temizle(self, ham_veri):
        """
        NASA'dan gelen JSON verisini düzenli bir tabloya çevirir.
        Her asteroid için ihtiyacımız olan bilgileri çıkarır.
        """
        # Temiz veriyi tutacak liste
        temiz_liste = []

        for asteroid in ham_veri:
            # Her asteroidin yakın geçiş bilgilerini al
            # (bir asteroidin birden fazla yakın geçişi olabilir)
            for gecis in asteroid["close_approach_data"]:
                satir = {
                    "name": asteroid["name"],
                    "date": gecis["close_approach_date"],
                    "estimated_diameter_min_km": asteroid["estimated_diameter"]["kilometers"]["estimated_diameter_min"],
                    "estimated_diameter_max_km": asteroid["estimated_diameter"]["kilometers"]["estimated_diameter_max"],
                    "velocity_kmh": float(gecis["relative_velocity"]["kilometers_per_hour"]),
                    "miss_distance_km": float(gecis["miss_distance"]["kilometers"]),
                    "is_hazardous": asteroid["is_potentially_hazardous_asteroid"]
                }
                temiz_liste.append(satir)

        # Listeyi DataFrame'e çevir
        df = pd.DataFrame(temiz_liste)

        # Ortalama çapı hesapla (min + max / 2)
        df["average_diameter_km"] = (
            df["estimated_diameter_min_km"] + df["estimated_diameter_max_km"]
        ) / 2

        # Tarih kolonunu datetime formatına çevir
        df["date"] = pd.to_datetime(df["date"])

        # Veri hakkında bilgi yazdır
        print("\n--- Veri Bilgisi ---")
        print(df.info())
        print("\n--- Eksik Değerler ---")
        print(df.isnull().sum())
        print("\n--- İstatistikler ---")
        print(df.describe())

        return df


# ============================================================
# SINIF 3: RiskEngine - Risk skoru hesaplayan sınıf
# ============================================================
class RiskEngine:
    """Her asteroid için risk skoru hesaplar ve kategori atar."""

    def risk_hesapla(self, df):
        """
        Risk skoru 3 faktöre dayanır:
        - Büyüklük (size_score): Büyükse daha riskli -> %45 ağırlık
        - Hız (speed_score): Hızlıysa daha riskli -> %35 ağırlık
        - Yakınlık (distance_score): Yakınsa daha riskli -> %20 ağırlık
        """
        # Her faktörü 0-1 arasına normalize et (en büyük değere böl)
        df["size_score"] = df["average_diameter_km"] / df["average_diameter_km"].max()
        df["speed_score"] = df["velocity_kmh"] / df["velocity_kmh"].max()
        # Uzaklık için ters mantık: yakın olan = yüksek skor
        df["distance_score"] = 1 - (df["miss_distance_km"] / df["miss_distance_km"].max())

        # Ağırlıklı toplam risk skoru
        df["risk_score"] = (
            0.45 * df["size_score"] +
            0.35 * df["speed_score"] +
            0.20 * df["distance_score"]
        )

        # Risk kategorisi ata
        df["risk_category"] = df["risk_score"].apply(self._kategori_belirle)

        print("\n--- Risk Skorları Hesaplandı ---")
        print(df["risk_category"].value_counts())

        return df

    def _kategori_belirle(self, skor):
        """Skora göre risk kategorisi döndürür."""
        if skor >= 0.70:
            return "High Risk"
        elif skor >= 0.40:
            return "Medium Risk"
        else:
            return "Low Risk"


# ============================================================
# SINIF 4: AsteroidAnalyzer - Analizleri yapan sınıf
# ============================================================
class AsteroidAnalyzer:
    """Asteroid verileri üzerinde çeşitli analizler yapar."""

    def analiz_yap(self, df):
        """Tüm analizleri çalıştırır ve sonuçları yazdırır."""

        # --- Analiz 1: En riskli 10 asteroid ---
        print("\n" + "="*60)
        print("EN RİSKLİ 10 ASTEROİD")
        print("="*60)
        en_riskli = df.sort_values("risk_score", ascending=False).head(10)
        print(en_riskli[["name", "date", "average_diameter_km",
                         "velocity_kmh", "risk_score", "risk_category"]].to_string(index=False))

        # --- Analiz 2: Tehlikeli asteroid oranı ---
        print("\n" + "="*60)
        print("TEHLİKELİ ASTEROİD ORANI")
        print("="*60)
        tehlike_sayisi = df["is_hazardous"].value_counts()
        toplam = len(df)
        tehlikeli = tehlike_sayisi.get(True, 0)
        print(f"Toplam asteroid: {toplam}")
        print(f"Tehlikeli: {tehlikeli} ({tehlikeli/toplam*100:.1f}%)")
        print(f"Güvenli: {toplam - tehlikeli} ({(toplam-tehlikeli)/toplam*100:.1f}%)")

        # --- Analiz 3: Günlük asteroid sayısı ---
        print("\n" + "="*60)
        print("GÜNLÜK ASTEROİD SAYISI (en yoğun 10 gün)")
        print("="*60)
        gunluk = df.groupby("date")["name"].count().sort_values(ascending=False)
        print(gunluk.head(10).to_string())

        # --- Analiz 4: Risk kategorisi dağılımı ---
        print("\n" + "="*60)
        print("RİSK KATEGORİSİ DAĞILIMI")
        print("="*60)
        print(df["risk_category"].value_counts().to_string())

        return en_riskli


# ============================================================
# SINIF 5: Visualizer - Grafik üreten sınıf
# ============================================================
class Visualizer:
    """Asteroid verilerinden grafikler üretir ve kaydeder."""

    def __init__(self, kayit_klasoru="visuals"):
        self.kayit_klasoru = kayit_klasoru
        # Klasör yoksa oluştur
        os.makedirs(self.kayit_klasoru, exist_ok=True)
        # Grafik stilini ayarla
        sns.set_style("darkgrid")
        plt.rcParams["figure.figsize"] = (10, 6)

    def tum_grafikleri_ciz(self, df):
        """Tüm grafikleri oluşturur ve kaydeder."""
        print("\nGrafikler oluşturuluyor...")
        self._risk_dagilimi(df)
        self._hiz_vs_risk(df)
        self._tehlikeli_sayisi(df)
        self._cap_histogram(df)
        self._buyukluk_vs_risk(df)
        self._korelasyon_haritasi(df)
        print("Tüm grafikler 'visuals/' klasörüne kaydedildi!")

    def _risk_dagilimi(self, df):
        """Risk kategorilerinin dağılımını gösteren pasta grafik."""
        plt.figure(figsize=(8, 8))
        renkler = ["#2ecc71", "#f39c12", "#e74c3c"]
        df["risk_category"].value_counts().plot(
            kind="pie", autopct="%1.1f%%", colors=renkler,
            startangle=90, textprops={"fontsize": 12}
        )
        plt.title("Risk Kategorisi Dağılımı", fontsize=16, fontweight="bold")
        plt.ylabel("")
        plt.tight_layout()
        plt.savefig(f"{self.kayit_klasoru}/risk_distribution.png", dpi=150)
        plt.close()
        print("  [OK] risk_distribution.png")

    def _hiz_vs_risk(self, df):
        """Hız ile risk skoru arasındaki ilişkiyi gösteren scatter plot."""
        plt.figure(figsize=(10, 6))
        sns.scatterplot(
            data=df, x="velocity_kmh", y="risk_score",
            hue="risk_category", palette={"Low Risk": "#2ecc71", "Medium Risk": "#f39c12", "High Risk": "#e74c3c"},
            alpha=0.6, s=40
        )
        plt.title("Hız vs Risk Skoru", fontsize=16, fontweight="bold")
        plt.xlabel("Hız (km/saat)", fontsize=12)
        plt.ylabel("Risk Skoru", fontsize=12)
        plt.legend(title="Risk Kategorisi")
        plt.tight_layout()
        plt.savefig(f"{self.kayit_klasoru}/speed_vs_risk.png", dpi=150)
        plt.close()
        print("  [OK] speed_vs_risk.png")

    def _tehlikeli_sayisi(self, df):
        """Tehlikeli ve güvenli asteroid sayısını gösteren bar chart."""
        plt.figure(figsize=(8, 6))
        sayilar = df["is_hazardous"].value_counts()
        etiketler = ["Güvenli", "Tehlikeli"]
        renkler = ["#2ecc71", "#e74c3c"]
        plt.bar(etiketler, [sayilar.get(False, 0), sayilar.get(True, 0)], color=renkler, edgecolor="black")
        plt.title("Tehlikeli vs Güvenli Asteroidler", fontsize=16, fontweight="bold")
        plt.ylabel("Asteroid Sayısı", fontsize=12)
        # Barların üstüne sayıları yaz
        for i, v in enumerate([sayilar.get(False, 0), sayilar.get(True, 0)]):
            plt.text(i, v + 5, str(v), ha="center", fontsize=14, fontweight="bold")
        plt.tight_layout()
        plt.savefig(f"{self.kayit_klasoru}/hazardous_count.png", dpi=150)
        plt.close()
        print("  [OK] hazardous_count.png")

    def _cap_histogram(self, df):
        """Asteroid çaplarının dağılımını gösteren histogram."""
        plt.figure(figsize=(10, 6))
        sns.histplot(df["average_diameter_km"], bins=50, kde=True, color="#3498db")
        plt.title("Asteroid Ortalama Çap Dağılımı", fontsize=16, fontweight="bold")
        plt.xlabel("Ortalama Çap (km)", fontsize=12)
        plt.ylabel("Asteroid Sayısı", fontsize=12)
        plt.tight_layout()
        plt.savefig(f"{self.kayit_klasoru}/diameter_histogram.png", dpi=150)
        plt.close()
        print("  [OK] diameter_histogram.png")

    def _buyukluk_vs_risk(self, df):
        """Risk kategorisine göre asteroid büyüklüklerini gösteren boxplot."""
        plt.figure(figsize=(10, 6))
        sira = ["Low Risk", "Medium Risk", "High Risk"]
        renkler = {"Low Risk": "#2ecc71", "Medium Risk": "#f39c12", "High Risk": "#e74c3c"}
        sns.boxplot(data=df, x="risk_category", y="average_diameter_km", order=sira, palette=renkler)
        plt.title("Risk Kategorisine Göre Asteroid Büyüklüğü", fontsize=16, fontweight="bold")
        plt.xlabel("Risk Kategorisi", fontsize=12)
        plt.ylabel("Ortalama Çap (km)", fontsize=12)
        plt.tight_layout()
        plt.savefig(f"{self.kayit_klasoru}/size_vs_risk.png", dpi=150)
        plt.close()
        print("  [OK] size_vs_risk.png")

    def _korelasyon_haritasi(self, df):
        """Sayısal değişkenler arası korelasyonu gösteren ısı haritası."""
        plt.figure(figsize=(10, 8))
        # Sadece sayısal kolonları seç
        sayisal_kolonlar = ["average_diameter_km", "velocity_kmh",
                            "miss_distance_km", "risk_score",
                            "size_score", "speed_score", "distance_score"]
        korelasyon = df[sayisal_kolonlar].corr()
        sns.heatmap(korelasyon, annot=True, fmt=".2f", cmap="RdYlBu_r",
                    center=0, square=True, linewidths=0.5)
        plt.title("Değişkenler Arası Korelasyon", fontsize=16, fontweight="bold")
        plt.tight_layout()
        plt.savefig(f"{self.kayit_klasoru}/correlation_heatmap.png", dpi=150)
        plt.close()
        print("  [OK] correlation_heatmap.png")


# ============================================================
# ANA PROGRAM - Her şeyi burada çalıştırıyoruz
# ============================================================
if __name__ == "__main__":

    print("="*60)
    print("  NEAR-EARTH OBJECT RISK ANALYTICS PLATFORM")
    print("  NASA Asteroid Risk Analiz Platformu")
    print("="*60)

    # --- Ayarlar ---
    # API key'ini buraya yaz veya ortam değişkeni olarak ayarla
    # Ortam değişkeni kullanmak için: set NASA_API_KEY=senin_keyin (cmd'de)
    API_KEY = os.environ.get("NASA_API_KEY", "HZtXk3YTm2etDKMjOLPnYdrepepq0XwM0wyEtCfO")
    BASLANGIC = "2024-11-05"  # 6 ay öncesi
    BITIS = "2025-05-05"      # bugün

    # Proje klasörünü ayarla (main.py neredeyse orada çalış)
    proje_dizini = os.path.dirname(os.path.abspath(__file__))
    os.chdir(proje_dizini)
    os.makedirs("data", exist_ok=True)
    os.makedirs("visuals", exist_ok=True)

    # --- ADIM 1: Veriyi API'den çek ---
    print("\n[ADIM 1] NASA API'den asteroid verileri çekiliyor...")
    istemci = NasaNeoClient(api_key=API_KEY)
    ham_veri = istemci.veri_cek(BASLANGIC, BITIS)

    # Veri geldiyse devam et
    if not ham_veri:
        print("HATA: Veri çekilemedi! API key'i ve internet bağlantısını kontrol edin.")
        exit(1)

    # --- ADIM 2: Veriyi temizle ---
    print("\n[ADIM 2] Veriler temizleniyor ve tabloya çevriliyor...")
    temizleyici = AsteroidCleaner()
    df = temizleyici.temizle(ham_veri)

    # --- ADIM 3: Risk skorunu hesapla ---
    print("\n[ADIM 3] Risk skorları hesaplanıyor...")
    risk_motoru = RiskEngine()
    df = risk_motoru.risk_hesapla(df)

    # --- ADIM 4: Veriyi CSV'ye kaydet ---
    print("\n[ADIM 4] Veriler CSV dosyasına kaydediliyor...")
    df.to_csv("data/asteroids.csv", index=False)
    print(f"  [OK] data/asteroids.csv ({len(df)} satır)")

    # --- ADIM 5: Analizleri yap ---
    print("\n[ADIM 5] Analizler yapılıyor...")
    analizci = AsteroidAnalyzer()
    analizci.analiz_yap(df)

    # --- ADIM 6: Grafikleri oluştur ---
    print("\n[ADIM 6] Grafikler oluşturuluyor...")
    gorselci = Visualizer(kayit_klasoru="visuals")
    gorselci.tum_grafikleri_ciz(df)

    # --- BİTTİ ---
    print("\n" + "="*60)
    print("  PROJE TAMAMLANDI!")
    print(f"  Toplam {len(df)} asteroid analiz edildi.")
    print(f"  CSV: data/asteroids.csv")
    print(f"  Grafikler: visuals/ klasöründe")
    print("="*60)
