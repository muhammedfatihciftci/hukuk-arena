# OCR 5 ön kontrolü

Özel PDF iş akışının sayfa önbellekleri v2, v3 ve v4 olarak kalır. OCR 5 bu okumalar üzerinde çalışan bir ayrıştırma ve karantina katmanıdır. Yerel test komutu `python ocr/import.py --self-test` şeklindedir.

Metin katmanı yeterliyse ilk okuyucu pdftotext çıktısını kullanır. İkinci okuma ve gerektiğinde bölgesel okuma bağımsız karşılaştırma sağlar. Ayrı sınav başlıkları ve soru numaraları bulunan iki sütun, ayraçta metin yoksa soldan sağa sıralanır. Kırık Roma rakamları, eksik öncüller, şüpheli sınav başlıkları ve aynı sayfada yinelenen numaralar incelemeye ayrılır. Şık tahmin edilmez.

Taslak aktarımı için veritabanında kalite geçişinin kurulu olması gerekir. Dosya, sayfa ve cevap anahtarı onaylanmadan, güncel hukuk denetimi yapılmadan yayına geçilmez. Çevrim içi kitap sayfalarını ve aday metinlerini depoya eklemeyin. Önbellekteki eski adaylar için yeniden değerlendirme gerekir.
