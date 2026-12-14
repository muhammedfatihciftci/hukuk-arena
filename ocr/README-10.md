# BelgeX tabanlı kitap okuma ve çevrimdışı kontrol

Hukuk Arena için ayrı deneysel araçlar. BelgeX kaynakları değişmez. Girdi ve çıktı klasörlerini Git dışında tutun. Python 3.11+, NumPy, Pillow, tesserocr, pypdfium2 gerekir. Testler reportlab da kullanır. Yerel model dizinlerinin her birinde tur.traineddata bulunmalıdır.

```sh
python ocr/bookscan.py original.pdf fast cache
python ocr/regions10.py cache/HASH original.pdf best reread
python ocr/bundle10.py cache/HASH searchable.pdf original.pdf previews reread anayasa private-output
python -m unittest discover -s ocr -p "test_reconcile10.py"
```

HASH, cache içinde oluşan klasör adıdır. Her kitap için yeni, özel bir çalışma dizini kullanın. İlk PDF özeti books.json ile eşleşmelidir. İkinci PDF aynı baskı, sayfa ve sıraya sahip aranabilir BelgeX çıktısı olmalıdır. Karşılaştırmadan önce bunları kontrol edin. previews için boş klasör adı verirseniz görseller orijinalden oluşturulur.

bookscan dört süreçle soru bölümlerini tarar. Alternatif kenar boşlukları bu baskıya özeldir. regions10 yalnız seçilen satırlarda tekrar okuma yapar. İsteğe bağlı easy ve paddle argümanları, önceden kurulu ve modelleri hazırlanmış EasyOCR ve PaddleOCR 3 gerektirir. Bu iki ek arka uç pilotta test edilmemiştir. Çıktıları tanı amaçlıdır, otomatik cevap kaynağı değildir.

index.html tarayıcıda çevrimdışı çalışır. Kayıtları kaynak görüntüleriyle kontrol edin. Seçimleri yerel olarak kaydedip denetlenen satırları JSON olarak indirin. Otomatik banka yazımı yapılmaz. Çözümler kendiliğinden yayımlanmaz. Skorlar tam olarak hizalanabilen alanlardaki kelime puanlarının karakter ağırlıklı ortalamasıdır. Bulunamayan skorlar boştur. Hem taslaklarda hem eksiklerde hatalar olabilir. Sıra numaralarını ve ortak olay metinlerini kaynak görüntülerinde ayrıca kontrol edin. Anayasa için yapılan kaynak görüntüsü düzeltmeleri yalnız özel teslim paketindedir.
