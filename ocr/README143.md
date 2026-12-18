# PDF Engine 14.2 ve 14.3

Bu modüller 14.2 özel denetiminden sonra yerel olarak çalışır. Canlı veri tabanı bağlantısı ve yayın işlevi yoktur. Kaynak kitaplar, özel test etiketleri ve ekran alıntıları depoya eklenmez.

## Çalıştırma

README142.md önkoşullarını tamamlayın. Python 3.10+, PDFium, NumPy, Pillow, tesserocr, yerel Türkçe model ve karma PDF testi için ReportLab kullanılır. Özgün çalışma dizininde arena/ocr, work ve deps12 Python arama yolunda olmalıdır. audit142b içindeki örneklem kayıtları ve audit143/visual.json özel girdilerdir.

```powershell
python arena/ocr/router142.py
python arena/ocr/conflicts142.py
python arena/ocr/layout143.py
python arena/ocr/report143.py
python arena/ocr/drafts143.py
python -m unittest discover -s arena/ocr -p "test_*14*.py" -v
```

router142 PDF sayfalarını sınıflandırır. Doğrudan metni saklar. Karma ve bozuk katmanlar incelemeye ayrılır. layout143 mevcut tarama koordinatlarını yalnız görüntü rotasında kullanır. Uygun metin katmanından yeni soru üretimi bu taranmış kitaplar üzerinde sınanmadı. Şüpheli hücreler için yerel görüntü ve PDF kırpımı kullanılabilir. Yeniden okunan şıklar inceleme statüsündedir. Kaynaklar değişirse önceki denetimleri yeniden üretin.

comparison.json içindeki current ile wide ayrı inceleme kanallarıdır. Tekrarlı örnekleri toplamayın. hold_gold geliştirme sonrası ayrılan son şık grubudur. Kod özetleri dosya baytlarına bağlıdır. Referanslarla eşleşen drafts.json kayıtları elle değerlendirilecek adaylardır. İmla, hukuki geçerlilik, sınav özgünlüğü ve cevap kontrolü ayrıca gereklidir. Özel veri eksikliğinden atlanan testler başarı sayılmaz.
