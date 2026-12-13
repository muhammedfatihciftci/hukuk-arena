# OCR 6 — özel PDF toplu okuma pilotu

Python 3.11+ ve Türkçe Tesseract LSTM kullanır. Mevcut içe aktarma görevlerinden bağımsız çalışır. Canlı veritabanına bağlanmaz. PDF, referans, model ve çıktı dizinlerini depo dışında tutun.

Test ortamında tesserocr 2.13.0, pypdfium2 5.13.0, numpy 2.3.5 ve Pillow 13.0.0 kullanıldı. [tur.traineddata](https://github.com/tesseract-ocr/tessdata_best/raw/main/tur.traineddata) dosyasını model dizinine koyun. Sürüm ve kitap özeti denetlenir.

```sh
python -m pip install tesserocr pypdfium2 numpy Pillow
python ocr/test_batch6.py
python ocr/batch6.py --book anayasa --pdf ../private/0.pdf --model-dir ../models --pages 23-25,33,40 --out ../private/result --compare ../private/reference.json
```

--compare isteğe bağlıdır. UTF-8 JSON dizisinde book, source_page, number ile tekil eşleştirme yapılır. stem, choices, correct (A=0), exam_name ve exam_year alanları karşılaştırılır. Çakışma ve eşleşmeyen kayıtlar önce gelir. Aynı sayfa seçimi önceki sonuç dosyasını yeniler. Farklı karşılaştırmaları saklamak için ayrı dizinler kullanın.

--pages verilmezse konu haritasındaki tüm etkin sayfalar işlenir. Sayfalar 1’den başlar. Sayfa aralığının sonunda yarım kalan çözümler için sonraki sayfayı da ekleyin. --force-image yerleşik metni atlar. Önbellek kesilen işlemi sayfa bazında sürdürür.

drafts ve review ayrı tutulur. Sadece basılı cevap verilen sorularda answer_only işaretlenir ve açıklama boş bırakılır. Eksik öncül, ek soru kutusu ve sayfa sınırları kayıplara yol açabilir. Eşleşme hukuk kontrolü veya yayın izni sağlamaz. Tamlık ölçümünde hiçbir kayıt üretilmeyen sorular da paydaya dahil edilmelidir.
