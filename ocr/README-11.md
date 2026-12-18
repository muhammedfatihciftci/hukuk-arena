# Hukuk Arena PDF Engine 11.0

BelgeX deposunu değiştirmeyen, yerel çalışan denetim modülü. Kaynak PDF, ara okumalar ve soru içerikleri özel tutulur. Canlı veritabanına bağlanmaz. Bütün dışa aktarımlarda active=false kullanılır.

## Hazırlık

Python 3.12, pypdfium2, tesserocr, Pillow, numpy ve fast/tur.traineddata kullanılır. Önceki BelgeX modülünün bağımlılıkları da bulunmalıdır. Bu sürüm dört bilinen baskı ve 10.0 çıktı dizilimi için hazırlanmıştır. Kök dizinde kitap koduyla adlandırılan PDF'ler ve aşağıdaki girdiler bulunur.

- anayasa.pdf için out10/review.json, out10/sayfalar/N.jpg, scan9 altında tek okuma dizini ve aynı baskının sayfa sıralı ikinci okuması texts.json
- is.pdf, ticaret.pdf, milletlerarasi.pdf için OcrGrup2/KOD/review.json, OcrGrup2/KOD/sayfalar/N.png, batch2/KOD altında tek okuma dizini ve sayfa numarası anahtarlı ikinci metin batch2/KOD.json
- Sayfa önbellekleri, eski kayıtlar ve ikinci metin aynı kaynak baskıya ait olmalı. PDF özeti books.json ile kontrol edilir. Farklı dosya veya sürüm için yeni çalışma dizini kullanın.

## Çalıştırma

Proje kökünden, ocr klasörü PYTHONPATH üzerinde olacak şekilde çalıştırın.

```sh
python -m unittest test_belgex9 test_reconcile10 test_verify11
python ocr/read11.py pilot
python ocr/read11.py
python ocr/headers11.py
python ocr/verify11.py
python ocr/bundle11.py
```

Kesilen okumalar sayfa önbelleğinden devam eder. --partial yalnız geliştirme içindir. Sonuçlar result11 altında ders bazında oluşur. ZIP dosyasını açıp index.html ile inceleyin.

## Karar kuralları

- Alanlar aynı soru numarası ve sayfa aralığından alınır. OCR metinlerindeki bağlantı işaretleri standartlaştırılır. Harf, sayı, tarih ve olumsuzluklar tahmin edilmez.
- Soru kökü, her seçenek ve cevap için en az iki okuma eşleşmelidir. Şık dizisi ve sınav bilgileri de kaynakta bulunmalıdır. Sınav bilgisi eksikse eşleşen iki başlıktan alınabilir.
- Puan, dokuz kontrolün yeterli kanıta sahip olanlarının yüzdesidir. Örneğin çelişen üçüncü cevap varsa puan 100 olsa bile adaylık engellenir. Bu değer doğruluk olasılığı değildir.
- Önceki işlem etiketleri geçmişte saklanır. Kararı yeni kanıtlar ve kalan riskler belirler. Kritik sayı, ifade, öncül ve tarih farkları, aynı kök ve seçenek kümesi, iptal veya birden fazla cevap incelemeye yönlendirilir. Aynı hatayı tekrarlayan okumalar mümkündür. Türkçe sözcük denetimi örüntü ve küçük hukuk terimleri listesine dayanır.
- Önceki ayrıştırmada soru kaydı eksik olanlar ayrıca korunur. Bu sürüm boş soruları tahminle doldurmaz. Tablo şüpheli çözüm dışarıda kalır. Hukuki güncellik, sınavın resmî doğruluğu ve yayın kararı ayrı kontroldür.
- review.json tüm kayıtlar, kanıtlar ve inceleme nedenlerini kapsar. candidates.json yalnız OCR eşiğini geçen pasif satırlardır. summary.json geçiş tablosunu içerir. Tarayıcıdaki değişiklikler ayrıca indirilmelidir.
