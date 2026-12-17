# PDF Engine 14.2 | Yerel kaynak kontrolü

Bu dal yalnız yerel inceleme yapar. Üretim tablosuna yazmaz, doğrulama yapıldı işareti koymaz, çözüm veya soru aktarmayıp tüm çıktıların publish alanını false tutar. Kamuya açık depoda kitap, soru, sözlük, örnek görüntü veya özel doğrulama verileri bulunmamalıdır.

## Tekrar çalıştırma

README141.md içindeki özel çalışma dizini ve aynı 14.1 görüntüsü gerekir. 14.1 bir kez çalışmış ve joined.json, extended_gold.json ile oncelik93.csv hazır olmalıdır. joined.json, audit141.prepare() dönüşündeki ilk dizidir. Öncelik dosyası noktalı virgüllü CSV olup ilk sütun kimliktir. Baseline dosyalarını değiştirmeyin. Önceki sürümün özel etiketlerini, 14.2 kör grup dosyalarını ve sayfa görüntülerini birlikte saklayın.

- OCR için Python, Pillow, NumPy, pypdfium2, tesserocr ve yerel fast/tur.traineddata kullanılır. Bölgesel okuma engines12.BelgeX üzerinden yapılır.
- Özel bir Türkçe Hunspell sözlüğü TR_DIC ortam değişkeniyle belirtilebilir. UTF-8 .dic sözcükleri okunur. Ek kuralları ve morfolojik çözümleme uygulanmaz. Aksi halde mevcut yerel Türkçe sözlük veya kısıtlı terim listesi kullanılır. Sözlük özeti stats.json içinde saklanır.
- OpenCV kuruluysa CLAHE yolu kullanılabilir. Bu sürümün ölçümü Pillow yolunda yapıldı. İki yolu aynı koşu olarak karşılaştırmayın.
- PowerShell örneğinde kaynak ağacı arena altında, komutların çalışma dizini özel PDF dizinidir. Çıktılar audit142 altında kalır.

```powershell
python arena/ocr/region142.py
python arena/ocr/engine142.py
python arena/ocr/score142.py
python arena/ocr/test_engine142.py -v
```

Bölgesel adım PDF, model, kod ve ham sayfa girdilerini kontrol ederek aynı özetle tamamlanan alanları yeniden kullanır. Girdiler değiştiğinde adımları baştan sırayla yürütün. Harici kitap veya model indirme kodu yoktur. Metin katmanı bulunan sayfalarda OCR atlanır ve katman ayrı kaydedilir. Katmanın uygunluğu otomatik onaylanmaz.

## Sonuçları yorumlama

Her kayıt için audit.json alan okumalarını, şüphe nedenlerini, cevap harflerini ve kaynak ilişkisinin durumunu tutar. Bölgesel confidence satır güveninin en düşük değeridir. Aynı kitabın kırpmaları bağımsız delil sayılmaz. region_equal yalnız bölgesel okuma ve kayıt karşılaştırmasıdır. priority.csv içindeki eşleşme sayısı görsel veya hukuki imza anlamına gelmez. PDF koordinatları regions altındaki satırlarda, dönüştürme bilgisi önceki sayfa önbelleğindedir.

Tüm seçenekler ve doğru cevabın içeriği karşılaştırılır. Aynı kök ve farklı seçenekler ayrı incelemeye alınır. Öneri üretimi yalnız okumada gerçekten görülmüş boşluk değişiklikleriyle sınırlıdır. Kaynağın kendisi bozuk olabilir. Bu öneriler otomatik uygulanmaz.

score142.py eski ve yeni yazım uyarılarını aynı etiketlerle karşılaştırır. Oranlar pay, payda ve yüzde sırasındadır. Matris sırası doğru alarm, yanlış alarm, kaçan hata ve doğru temiz alandır. Sıfır payda null üretir. Kısmi referanslar yalnız etiketli alanlarda kullanılır. baseline ile extended örtüşür. Grupları toplamayın. İlk denemelerden sonra incelenen alanlar regresyon örnekleridir. Ayrı final_gold grubu son değerlendirmeyi temsil eder. Bu grupta soru kökü ve anahtar doğruluğu ölçülmez. Özel girdiler olmadan atlanan testler tam doğrulama sayılmaz.

## Sınırlar

Önceki tam doğrulanmamış referansların görüntü ve cevap denetimi devam ediyor. Bağımsız örneklemde kaçan hatalar yüzünden otomatik yayın uygunluğu gösterilemedi. Güncel mevzuat doğrulaması için ayrı, tarihli kanıt gereklidir. Bu sürüm canlıya kurulmamıştır.
