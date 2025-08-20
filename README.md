# 📘 Time Series Forecasting App

Bu proje, **satış verilerinden** günlük ve aylık tahminler üretmek için geliştirilmiş bir zaman serisi analiz uygulamasıdır.  
Uygulama **istatistiksel yöntemler (ETS, ARIMA)** ve **makine öğrenmesi (Gradient Boosting Quantile Regression)** tekniklerini karşılaştırmalı olarak kullanır.  

---

## 🚀 Kullanıcı Perspektifi (👤)

Bu uygulama size şunları sağlar:  

- **Günlük satış kazançlarını** (gerçek veriler) **mavi çizgi** ile görebilirsiniz.  
- Geleceğe yönelik tahminler **aylık** yapılır (her ayın 1. günü için).  
- Tahminlerin belirsizliği **box-plot tarzı siyah kutular** ile gösterilir (alt-üst tahmin aralığı).  
- Açılan pencerede sizden:  
  - **Başlangıç tarihi**,  
  - **Bitiş tarihi**,  
  - **Tahmin son tarihi**,  
  - **Hata oranı (alpha)** istenir.  
- Çıktılar tek sayfada **3 ayrı tablo** halinde gelir:  
  1. ETS (Exponential Smoothing)  
  2. ARIMA  
  3. Makine Öğrenmesi (Gradient Boosting)  

Her tablonun altında, **istatistikçi yorumları** sade bir dille yer alır.  

---

## 📊 İstatistikçi Perspektifi (📈)

Bu uygulama üç metodolojik yaklaşımı kıyaslar:  

1. **ETS (Exponential Smoothing – Holt-Winters Additive)**  
   - Trend + sezonsallık + seviye parametreleri optimize edilir.  
   - Güven aralıkları bootstrap residual simülasyonlarıyla hesaplanır.  
   - Avantaj: Basit, yorumlanabilir, kısa vadede iyi performans.  

2. **ARIMA (AutoRegressive Integrated Moving Average)**  
   - Otokorelasyon yapısını modelleyerek geleceği tahmin eder.  
   - Parametre seçimi otomatik yapılır (`p,d,q`).  
   - Avantaj: İstatistiksel olarak güçlü, uzun geçmiş veride sağlam.  

3. **Makine Öğrenmesi (Gradient Boosting Quantile Regression)**  
   - Özellik mühendisliği (lag, rolling mean, ay, gün vb.) ile öğrenir.  
   - Tahmin dağılımları için kuantil regresyon (%5–%95 aralığı).  
   - Avantaj: Doğrusal olmayan ilişkileri yakalar, esnek.  

### 📌 Tahmin Aralıkları (Prediction Intervals)
- **Mavi çizgi** → gerçek satış kazançları  
- **Siyah kutular (boxplot)** → tahmin aralığı (%5 – %95)  
- **Orta çizgi** → medyan tahmin  

---

## 👨‍💻 Yazılımcı Perspektifi (⚙️)

### 📂 Proje Yapısı
```plaintext
time_series_analysis/
│── data/
│   └── sales_data.csv
│── app.py
│── README.md



### 🔧 Kurulum
# Gerekli paketler
pip install pandas matplotlib statsmodels scikit-learn pmdarima



▶️ Çalıştırma
python app.py


📊 Çalışma Mantığı
Veri Yükleme: sales_data.csv içinden günlük satış kazancı hesaplanır.
Kullanıcı Girdileri: Başlangıç tarihi, bitiş tarihi, tahmin son tarihi ve alpha (güven aralığı) popup ile alınır.

Modeller:
ETS (statsmodels.tsa.holtwinters.ExponentialSmoothing)
ARIMA (pmdarima.auto_arima)
ML (sklearn.ensemble.GradientBoostingRegressor)
Tahmin: Her ayın 1. günü için tahmin yapılır.

Çizim:
Gerçek veriler (mavi çizgi)
Tahmin medyanı (siyah çizgi)
Tahmin aralıkları (siyah box-plot kutuları)
Yorum: Her tablonun altında otomatik istatistiksel yorumlar oluşturulur.

📷 Örnek Çıktı

Üstte: Günlük gerçek satışlar (mavi çizgi)
Ortada: ETS, ARIMA ve ML tahminleri (siyah kutular + çizgi)
Altta: İstatistiksel yorumlar (okuması kolaylaştırılmıştır)

🎯 Kullanım Senaryosu

Satış planlama → gelecek aylardaki olası satış aralığını görmek.
Risk analizi → belirsizlikleri dikkate alarak stok yönetimi.
Performans takibi → farklı yöntemlerin tahmin başarısını kıyaslama.
