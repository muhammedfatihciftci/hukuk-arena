# BelgeX ile çevrimdışı soru çıkarma

Python 3.11+ ve Türkçe Tesseract 5 modeli (tur.traineddata) gerekir. Özel BelgeX deposuna çalışma sırasında erişilmez. BelgeX ocr_tools.py (006db3d) PDFium ve Tesseract kullanır. Bu bağımsız uyarlama aynı görüntü sınırını uygular ve güven puanları için Tesseract'ı tesserocr üzerinden çağırır. BelgeX masaüstü arayüzü ve PDF yazıcısı gerekmez.

```bash
python -m pip install numpy Pillow pypdfium2 tesserocr reportlab
python ocr/test_belgex9.py
python ocr/belgex9.py /private/book.pdf anayasa /private/pilot --model /private/tessdata --same-edition --span 23 26 --audit 25
```

Kitap kodu ve konu başlangıçları books.json dosyasından gelir. Yeniden OCR yapılmış aynı baskıda bölüm sayfalarını kontrol ettikten sonra --same-edition kullanın. Farklı sayfa sayısı kabul edilmez. Tam okuma için --span ve --audit seçeneklerini kaldırın. --audit seçilen sayfalarda ayrıca görüntü okuması yapar. Birincil metni değiştirmez. Her çalışma için ayrı ve özel bir çıktı klasörü seçin. Kitabı ve JSON çıktılarını Git'e koymayın.

- questions.json yalnız pasif taslaklar içerir. correct 0 ile 4 arasındadır. Kimlik veritabanında üretilir. Çözümler görsel onaya kadar boştur.
- drafts.json her taslak için sayfa, numara ve inceleme gerekçesi içerir. Tablo ya da sütun şüphesi varsa çözüm tutulmaz. Diğer çözüm adayları da kaynak görüntüyle kontrol edilmelidir. Çizgisiz tablolar, karışık sayfa düzeni ve OCR yazım hataları kaçabilir.
- review.json eksik veya çelişkili alanların inceleme kayıtlarıdır. İşaret sayısı benzersiz soru sayısı değildir. Kaynakla sayfa sayfa karşılaştırmadan eksiksizlik varsaymayın.
- pages.json kaynak özeti, sayfa yöntemi ve kalite bilgilerini taşır. Metin katmanı için güven null kalır. OCR sayfasında ortalama 85'in altındaysa veya kelimelerin %10'undan fazlası 70'in altındaysa inceleme gerekir. Bu eşikler doğruluk yüzdesi değildir.
- audit.json yalnızca istenen ikinci okumaları taşır. Otomatik yayımlama, hukuki güncellik kararı veya eksik cevap tahmini yapılmaz.
