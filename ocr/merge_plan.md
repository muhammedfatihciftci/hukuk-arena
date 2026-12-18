# Hukuk Arena Faz 0

Ana dalın bdbd0bf3307a58e35900d75999357abd3aafa353 sürümünden başlayan entegrasyona d2e4cf862183d06cb3c863c30b4d9cacaedcecc4 sürümündeki 84 OCR dosyası tek commit ile alındı. Kaynak geçmişi geliştirme dalında kalır. public/admin.js ve worker.js ana daldaki halleriyle korunur. PR taslaktır. Ana dala birleştirme, dağıtım ve yayın bu fazın kapsamı dışındadır.

## Yerel kullanım

Python 3.10 veya üzeriyle çalıştırın. Özel çalışma dizininde audit141/snapshot.json, Hukuk-Arena-14.7-Onarim.zip ve Hukuk-Arena-14.8-Denetim.zip gerekir. Kaynakları, özel input_lock.json dosyasını ve çıktıları Git dışında tutun. Çıktı için her denetimde yeni bir özel dizin kullanın.

```sh
python -B ocr/build_manifest.py ROOT LOCK OUT
python -B ocr/test_manifest.py ROOT LOCK
```

ROOT özel çalışma dizinidir. LOCK incelemede sabitlenen JSON dosyasının yoludur. OUT özel sonuç klasörüdür. Parametresiz test komutu yalnızca bağımsız birim testlerini çalıştırır. Bağlantı, ücretli servis veya canlı veri yazımı gerekmez. Denetim aracı kilit dosyasındaki geçmiş canlı özeti kullanır. Güncel durum yeniden doğrulanacaksa salt okunur sorgu ayrı çalıştırılmalıdır.

## Yorumlama

Manifest kayıtları soru kimliğiyle sıralanır. Kaynak metin, taslaklar ve alan incelemeleri evidence içinde ayrı tutulur. previous_ready yalnız geçmiş durumdur. publish_ready şemada false değerine sabitlenmiştir. Uyarlanmış kayıtlar çıkmış soru kuyruğuna girmez. NONE kesin hata kaynağı bulunmadığında da kullanılır. origin_status belirsizliği veya eski işareti gösterir. Metin ve cevap uyarıları tek başına hukuki onay sağlamaz.

## Birleştirme kontrolü

1. Ana dal ilerlediyse karşılaştırmayı yenileyin. Worker, yönetim paneli, iş akışları ve uygulama dosyalarında değişiklik olmamasını kontrol edin.
2. Kaynak dosyaların özetlerini, özel testleri ve iki üretimin tüm JSON çıktılarının eşitliğini doğrulayın.
3. PR içindeki önceki OCR araçlarını ayrıca inceleyin. Bu entegrasyon, eski aktarım araçlarına çalıştırma yetkisi vermez.
4. İşlem iptal edilirse taslak PR kapatılabilir. Canlı şemaya veya verilere geri alma işlemi gerekmez.
