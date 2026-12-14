# Hukuk Arena PDF Engine 12.0

## Yerel işlem

Yerel işlemci 127.0.0.1:18742 adresinde çalışır. Dosyaları ücretsiz yerel modellerle okur. Web yönetim panelindeki PDF Engine 12.0 bölümünden açılabilir. Yönetim sayfasının kendisi yerel Python sürecini başlatamaz. Bakım ayarı ve canlı veritabanı bu işlemcinin kapsamı dışındadır.

Test ortamı Windows x64, Python 3.12, Node.js 24 ve CPU. Proje kökünden çalıştırın. Python ortamında numpy, Pillow, pypdfium2 ve Türkçe tesserocr gerekir. Türkçe hızlı Tesseract verisi fast/tur.traineddata yolunda olmalıdır. ONNX Runtime için npm install --prefix deps12 onnxruntime-node@1.21.0 kullanılabilir. RapidAI tarafından dönüştürülen latin_PP-OCRv5_rec_mobile.onnx dosyası deps12/latin.onnx yoluna konur. Model özeti paddle12.cjs içinde sabittir.

- [PaddleOCR Latin modeli](https://www.modelscope.cn/models/RapidAI/RapidOCR/resolve/v3.10.0/onnx/PP-OCRv5/rec/latin_PP-OCRv5_rec_mobile.onnx)
- [Türkçe Tesseract verisi](https://github.com/tesseract-ocr/tessdata_fast/blob/main/tur.traineddata)
- Karşılaştırma için isteğe bağlı Torch 2.8 CPU, [EasyOCR ağırlıkları](https://github.com/JaidedAI/EasyOCR/releases/download/v1.3/latin_g2.zip) ve [karakter sıralaması](https://raw.githubusercontent.com/JaidedAI/EasyOCR/master/easyocr/config.py) kullanılır. Dosya adları deps12/easy.zip ve deps12/easyconfig.txt.

Başlatma komutu `python ocr/local12.py`. Tarayıcıda http://127.0.0.1:18742/ adresini açın. Yönetim panelinde hazır aday JSON dosyaları seçilebilir. Panel, dosyaları en fazla 100 satırlık gruplara ayırır ve seçilen grubu mevcut içe aktarma formuna kopyalar. Hiçbir işlem otomatik şekilde canlı veri yazmaz. Yerel işlemciyi Ctrl+C ile kapatın.

## İşleyiş

- books.json içindeki 13 baskı SHA-256 ile eşleşir. Bilinmeyen baskı, aynı ada sahip farklı dosya veya farklı önbellek kabul edilmez. Milletlerarası Kamu Hukuku kapsam dışında tutulur.
- İlk okumada metin katmanı denetlenir. Görüntü sayfalarında yerel Türkçe OCR, ikinci okuma ve alan kıyaslaması yapılır. Okunabilir metin bulunan sayfa gereksiz yere taranmaz. Tek kanıtın yetersiz olduğu kayıtlar incelemeye gider.
- 11.0 önbellekleri varsa kullanılır. 12.0 geçişi sırasında 198 tek alanlı kayıt ve 183 eksik sınav başlığı için ayrı denetim uygulanır. Önbellekteki PDF, metin ve sonuçlar aynı baskıdan olmalıdır. Klasörleri internete açık dizinlere koymayın.
- BelgeX ve PaddleOCR günlük okuma yolundadır. EasyOCR Latin G2, CPU denemesinde daha yavaş çalıştığı için karşılaştırma aracı olarak bırakıldı. Türkçe denetimi örüntüler ve sınırlı bir hukuk sözlüğü kullanır. Otomatik sözcük icadı yoktur.
- Aynı motorun farklı denemelerine birden fazla ek oy verilmez. Eşleşme puanı dokuz alan kontrolünden gelir. Puan 100 olsa bile kritik farklar otomatik geçişi engeller. Hukuki güncellik ve resmî cevap doğruluğu kullanıcıya aittir.
- Her satır pasiftir. Tablolu ve şüpheli açıklamalar boş bırakılır. Tekrarlar ve benzerler silinmez. Eski kayıtların numara hataları kaynak sayfasıyla saklanır. 12.0 kuyruğu uygun satırlarda alan başına en fazla üç ek deneme yapar. Hiçbir alanı ayrışmamış kayıtlar sınırlı kurtarma işleminden sonra istisna havuzunda kalabilir.
- Görsel inceleme sayfasındaki notlar ve elle kontrol edilen kayıtlar tarayıcıda tutulur. Dışa aktarılan kontrol JSON dosyası da pasiftir.

## Tekrarlanabilir kontroller

Modülleri ocr dizini üzerinden çalıştırın. Ham kitaplar ve yanıtlar sürüm kontrolüne dahil değildir. Özel çalışma dizini hazır olduğunda sırasıyla şu kontroller çalıştırılır.

```
python ocr/bench12.py BelgeX Paddle Easy
python ocr/layout12.py
python ocr/image12.py
python ocr/fields12.py
python ocr/headers12.py
python ocr/test_rules12.py
python ocr/retry12.py pilot
python ocr/queue12.py pilot
python ocr/queue12.py
python ocr/smoke12.py
python ocr/bundle12.py
```

Karşılaştırma için lab12/refs.json, kaynak görüntülerinden kesilmiş satırlar ve önceki dört kitabın yerel çalışma dizini gerekir. Dört geliştirme ve dört kontrol sorusu tüm kitapları temsil etmez. Bir test kümesindeki başarı yeni baskıya genellenemez. Gerçek kullanım için yeni baskılarda kapsamı ve hataları ayrıca ölçün.
