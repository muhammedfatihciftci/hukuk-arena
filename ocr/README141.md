# PDF Engine 14.1 | Yerel kalite denetimi

Üretim kodundan ayrı çalışır. Veritabanına bağlanmaz. inventory141.sql salt okunur bir sorgudur. Yetkili ortamda satırları JSON dizisi olarak audit141/snapshot.json konumuna kaydedin. Sorgu tarihine göre durumlar değişebilir. Sabit karşılaştırmalarda aynı anlık görüntüyü kullanın.

Python 3.11+ ile özel çalışma dizininden çalıştırın. Aşağıda dalın arena dizinine indirildiği varsayılır.

```powershell
python arena/ocr/audit141.py
python arena/ocr/test_audit141.py -v
Copy-Item audit141/metrics.json audit141/once.json
# Yeni analiz sürümünü aynı verilerle çalıştırın
python arena/ocr/audit141.py --compare audit141/once.json
```

Özel girdiler

- Dört özgün PDF, books.json anahtarları ile aynı adlarda. result12/<kitap>/review.json ve sayfalar/<sayfa>.png, result13/<kitap>/review.json, check835.json, diff13.json önceki yerel işlemlerden gelir.
- scan9/<hash>/ ve batch2/<kitap>/<hash>/ altında birer önbellek, fast/tur.traineddata. PDF özeti değişirse işlem durur. Model ve işlemci özeti eşleşmeyen önbellekler belirsiz sayılır.
- lab12 altında refs.json, BelgeX.json, Easy.json ve Paddle.json. Bu karşılaştırma saklanmış okumaları yeniden puanlar.
- audit141 altında snapshot.json, links.json, split.json, observations.json ve gold.json bulunmalıdır. Kilitli split dosyasını koruyun. gold içindeki labels alanı yazım değerlendirmesidir. Alan metni basılı biçimi gösterir. Etiketlenmeyen alanlar bilinmiyor kabul edilir. Önceden teyit edilen gözlemler yazım tahminlerine girdi olmaz.
- Bu dosyaları, raporları ve önbelleği Git deposunun dışında saklayın. Özel verisiz koşuda gerçek testler atlanır. Atlanan test başarı sayılmaz.

İsteğe bağlı metin katmanı ölçümü için pypdfium2 ve pdfplumber kurulu ortamda ayrı ayrı python arena/ocr/bench141.py pdfium ve python arena/ocr/bench141.py pdfplumber çalıştırın.

Çıktılar audit141 dizinine yazılır. fields.csv ve audit.json içindeki flags alan bazlı uyarı, variants okumalar arası fark, blocks olası engellerdir. primary ilk öncelikli engeldir. Bir sinyal tek başına hatayı kanıtlamaz. strict_candidate eski sürümde de ek uyarı taşımayan adayları sayar. Kanıt metni taraması hukuki doğruluğu ölçmez. unmatched.json eşleşmeyen blokları gösterir. metrics.json oranları pay, payda ve yüzde sırasındadır. Sıfır paydada yüzde null olur. comparison.json her başlıkta önceki ve yeni değeri içerir. Kaynak ve test grubu sabit tutulmalıdır. Bu araç yayın kararı vermez.
