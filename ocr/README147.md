# PDF Engine 14.7

Yerel, görüntü kanıtına bağlı taslak onarımı. Önceki denetimlerde görsel olarak karşılaştırılmış alanlar kullanılır. Çalıştırma sırasında OCR motoru, veritabanı ve ağ bağlantısı kullanılmaz.

Önceki yerel 14.1–14.6 çalışma dizinleri, Pillow, kaynak sayfaları, 14.7 özel görsel etiketleri (audit147/visual.json) gerekir. Özel kitap ve soru verilerini kod deposuna eklemeyin.

```powershell
python arena/ocr/repair147.py
python arena/ocr/test_repair147.py -v
```

drafts.json değişen kayıtların inceleme kopyalarını içerir. patches.json içindeki değişiklikler kaynak metin, yeni metin, sayfa özeti ve dayanak sürümlerini taşır. held.json alan bazında dışlamaları gösterir. Aynı sayfanın farklı okumaları bağımsız oy sayılmaz. Kaynak değiştiğinde önceki kanıtlar yeniden üretilmelidir. Onarım tamamlandığında eski doğrulama, tarih ve puan yeni kayda aktarılmaz. Doğru şık indeksi korunur. Kaynak eşleşmesi cevap veya güncel mevzuat onayı sağlamaz.
