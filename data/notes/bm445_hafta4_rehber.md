**BM 445 – Üretken Yapay Zekâ ve Büyük Dil Modelleri**

*LLM Uygulamaları için Referans Mimari ve Proje Rehberi*

Ders projesinde yol göstermek üzere hazırlanmış referans dokümandır.

# 1. Dokümanın amacı ve kapsamı

Bu rehber, BM 445 kapsamında büyük dil modeli (LLM) veya üretken yapay zekâ kullanan uygulamalar için proje mimarisini tanımlar. Hedef, yalnızca bir modele istem göndermek değil; görev, bağlam, model erişimi, çıktı doğrulama, güvenlik ve değerlendirme adımlarını açık bileşenlerle tasarlamaktır.

Referans mimari, belirli bir model sağlayıcısına veya teknolojiye bağımlı değildir. Öğrenci ekibi seçimlerini gereksinimler, maliyet, gecikme, veri gizliliği ve ölçülen kalite üzerinden gerekçelendirmelidir.

# 2. Temel tasarım ilkeleri

* Model çıktısı her zaman doğru kabul edilmemeli; uygulama bağlamında kontrol edilmelidir.
* İstem, bağlam toplama, model çağrısı ve çıktı işleme sorumlulukları ayrıştırılmalıdır.
* Kullanıcı girdileri ve hassas veriler için gizlilik ve güvenlik sınırları tanımlanmalıdır.
* Model seçimi yalnızca parametre sayısına göre değil; görev başarımı, gecikme ve maliyete göre yapılmalıdır.
* Sistem kalitesi örnek veri kümesi, ölçütler ve tekrarlanabilir testlerle değerlendirilmelidir.

# 3. Problem ve model görevi

Önce uygulamanın hangi kullanıcı problemini çözdüğü ve LLM'nin hangi alt görevi üstlendiği belirlenir. Örnek görevler: metin özetleme, sınıflandırma, soru-cevap, metin taslağı üretme, yapılandırılmış veri çıkarma veya kurum içi dokümanlar üzerinde yanıt üretme.

* Hedef kullanıcı ve kullanım senaryosu
* Girdi türleri, uzunluk sınırları ve beklenen çıktı biçimi
* Başarı ölçütleri ve kabul koşulları
* Yanlış veya zararlı çıktının etkisi
* Model kullanmanın gerekçesi ve model kullanılmadan çözülebilecek kısımlar

# 4. Gereksinimler ve kabul ölçütleri

Gereksinimler kimliklendirilmiş, ölçülebilir ve test edilebilir olmalıdır. Model davranışına ilişkin gereksinimler mutlak doğruluk iddiası yerine tanımlı değerlendirme kümesi ve kabul eşiği üzerinden yazılabilir.

Örnek: LLM-REQ-01 – Sistem, kullanıcının sorusuna yalnızca sağlanan dokümanlarda bulunan kanıtlara dayanarak yanıt üretmeye çalışacaktır. Kabul ölçütü: Değerlendirme kümesindeki sorular için yanıtın ilgili kaynakları göstermesi; yeterli kanıt yoksa belirsizliği belirtmesi beklenir.

## 4.1 Gereksinim kategorileri

* İşlevsel gereksinimler ve çıktı şeması
* Yanıt kalitesi ve kaynak dayanağı
* Gecikme, kapasite ve maliyet
* Güvenlik, gizlilik ve erişim kontrolü
* İzlenebilirlik, hata yönetimi ve işletilebilirlik

# 5. LLM referans mimarisi

Önerilen akış: Kullanıcı Arayüzü → API/İstek Katmanı → Prompt Orchestrator → Context Manager (gerekiyorsa) → Model Gateway → LLM Servisi → Çıktı Doğrulama/Politika Kontrolü → Sonuç ve Kaynaklar → Kullanıcı Arayüzü.

## 5.1 Kullanıcı arayüzü

Soruyu veya görevi alır; yüklenme, hata, kaynak ve sonuç durumlarını gösterir. Kullanıcıya modelin sınırlamaları uygun biçimde açıklanır.

## 5.2 API/istek katmanı

Kimlik doğrulama, istek boyutu kontrolü, hız sınırlama ve istek doğrulamasını yönetir.

## 5.3 Prompt Orchestrator

Sistem talimatlarını, görev şablonunu, kullanıcı girdisini ve çıktı biçimi kurallarını birleştirir. İstem sürümleri izlenebilir olmalıdır.

## 5.4 Context Manager

Gerektiğinde konuşma geçmişini, kullanıcı tarafından sağlanan dosyaları veya kurumsal kaynakları seçer ve model bağlamına uygun biçimde hazırlar.

## 5.5 Model Gateway

Model sağlayıcısına erişimi tek bir arayüzde toplar; model seçimi, zaman aşımı, yeniden deneme, kota, maliyet ve telemetri politikalarını uygular.

## 5.6 LLM servisi

İstem ve bağlamdan çıktı üretir. Dış servis veya yerel model olabilir; seçim mimari ve işletim kararlarına bağlıdır.

## 5.7 Çıktı doğrulama ve politika kontrolü

Çıktının şemaya uygunluğunu, gerekli alanları, uzunluk sınırlarını ve uygulamanın güvenlik kurallarını denetler. Gerekirse çıktıyı reddeder veya yeniden üretim ister.

## 5.8 Sonuç sunumu

Yanıtı, mevcutsa kaynakları ve sınırlılık uyarılarını kullanıcıya sunar.

# 6. Prompt engineering ve orkestrasyon

Prompt engineering, modelden beklenen görevi, bağlamı, sınırları ve çıktı biçimini açık şekilde tanımlama işidir. Tek bir uzun metin yerine, görev ve bağlamın mantıksal bölümlere ayrılması istemlerin test edilmesini ve sürümlenmesini kolaylaştırır.

* Rol/görev talimatını açık yazın.
* Gerekli bağlamı ve kaynakları ayırın.
* Çıktı biçimini örnek veya şema ile tanımlayın.
* Belirsiz durumda ne yapılacağını belirtin; uydurma bilgi üretmemesini isteyin.
* Temsilî test sorularıyla istem sürümlerini karşılaştırın.
* Kullanıcı girdisini güvenilir talimatlardan ayrı değerlendirin; prompt injection riskini hesaba katın.

# 7. Context Manager, retrieval ve RAG

Context Manager, modele hangi bilginin sunulacağını belirler. Basit uygulamalarda kullanıcı tarafından sağlanan kısa metin yeterli olabilir. Büyük bir doküman koleksiyonundan ilgili parçalar bulunup modele veriliyorsa retrieval tabanlı bir akış kullanılabilir.

RAG (Retrieval-Augmented Generation), ilgili dış kaynakların geri getirilmesi ve üretim sırasında modele bağlam olarak sunulması yaklaşımıdır. Vektör veritabanı ve embedding sık kullanılan yöntemlerdir; ancak her arama veya bağlam ekleme işlemi otomatik olarak klasik vektör tabanlı RAG anlamına gelmez.

1. Kaynakları belirle ve erişim izinlerini tanımla.
2. Dokümanları çıkar, temizle ve uygun parçalara ayır.
3. Uygun retrieval/index yöntemiyle aranabilir hale getir.
4. Soruya göre ilgili parçaları getir ve gerekirse sıralamalarını iyileştir.
5. Kaynak parçalarını ve talimatları istem bağlamına ekle.
6. Yanıtın kaynaklarla tutarlılığını ve atıflarını değerlendir.

# 8. Model Gateway ve model seçimi

Model Gateway, uygulama kodunun doğrudan tek bir sağlayıcıya bağlanmasını önleyebilir. Sağlayıcı/model değişikliği, kota yönetimi, hata ele alma ve maliyet izlemesi bu katmanda merkezileştirilebilir.

* Görev kalitesi ve değerlendirme sonuçları
* Gecikme ve eşzamanlı istek kapasitesi
* Girdi/çıktı token maliyeti ve toplam kullanım
* Veri saklama ve gizlilik koşulları
* Dil desteği, bağlam penceresi ve yapılandırılmış çıktı yeteneği
* Sağlayıcı kesintisi ve yedek model stratejisi

# 9. Çıktı doğrulama, güvenlik ve hata yönetimi

* Yapılandırılmış çıktı bekleniyorsa JSON/şema doğrulaması yapın.
* Yanıt uzunluğu, boş yanıt ve beklenmeyen biçimler için kontroller koyun.
* Modelin ürettiği metni güvenilir sistem talimatı veya çalıştırılabilir kod olarak otomatik kabul etmeyin.
* Kullanıcı yetkilerini retrieval aşamasında da uygulayın; yetkisiz dokümanları bağlama eklemeyin.
* API anahtarlarını istemciye veya kaynak kod deposuna koymayın.
* Zaman aşımı, kota aşımı, sağlayıcı hatası ve yetersiz bağlam için açık davranış tanımlayın.
* Hassas verileri gereksiz yere loglamayın; log erişimini sınırlandırın.

# 10. Değerlendirme ve test

LLM uygulamalarında tek bir başarılı örnek yeterli değildir. Temsilî bir test kümesi, ölçütler ve hata sınıfları tanımlanmalıdır. Değerlendirme hem model çıktısını hem de uçtan uca uygulama davranışını kapsamalıdır.

* Görev başarımı: doğruluk, kapsama, ilgili olma veya göreve uygun özel ölçüt
* Kaynak temelli yanıt: kaynakla tutarlılık ve desteklenmeyen iddialar
* Güvenlik: zararlı istekler, prompt injection ve veri sızıntısı senaryoları
* Dayanıklılık: boş, uzun, bozuk veya belirsiz girdiler
* İşletim: gecikme, hata oranı, token kullanımı ve yaklaşık maliyet
* Regresyon: prompt, model veya retrieval değişikliğinden sonra yeniden test

# 11. Teknoloji ve prototip seçimi

Önce en küçük uçtan uca prototip kurulmalıdır: kullanıcı girdisi alınır, istem hazırlanır, model çağrılır, çıktı kontrol edilir ve sonuç gösterilir. Retrieval veya ek ajan bileşenleri ancak gereksinim ve testlerle gerekçelendirildiğinde eklenmelidir.

Teknoloji raporunda model/sağlayıcı, istem yönetimi, backend, veri saklama, retrieval yöntemi, değerlendirme aracı ve dağıtım biçimi belirtilmelidir. Anahtarlar ve gizli yapılandırmalar güvenli biçimde yönetilmelidir.

# 12. Öğrenci teslimatları

* Problem tanımı, kullanıcı senaryoları ve model görevi
* Gereksinimler ve kabul ölçütleri
* Referans mimari diyagramı ve bileşen sorumlulukları
* Prompt şablonları ve sürüm/değişiklik açıklamaları
* Context Manager/RAG varsa veri akışı ve retrieval tasarımı
* Model/sağlayıcı seçimi ve maliyet-gecikme gerekçesi
* Test kümesi, değerlendirme ölçütleri ve sonuçlar
* Güvenlik, gizlilik, hata senaryoları ve sınırlılıklar
* Çalışan prototip, kurulum ve kullanım yönergesi

# 13. Proje kontrol listesi

* LLM kullanımının gerekçesi açık mı?
* İstem oluşturma ile model erişimi ayrılmış mı?
* Bağlamın kaynağı ve erişim izinleri belli mi?
* Çıktı doğrulaması ve hata davranışları tanımlı mı?
* Maliyet, gecikme ve kota izleniyor mu?
* Temsilî test kümesi ve ölçülebilir başarı ölçütleri var mı?
* Güvenlik ve gizlilik riskleri ele alınmış mı?
* Modelin sınırları ve desteklenmeyen iddialar raporlanmış mı?

# 14. Önerilen proje yürütme sırası

1. Problemi ve model görevini tanımla.
2. Gereksinimleri, kabul ölçütlerini ve test kümesini oluştur.
3. Basit uçtan uca prototipi kur.
4. Prompt Orchestrator ve Model Gateway sorumluluklarını belirle.
5. Gerekiyorsa Context Manager ve retrieval/RAG akışını ekle.
6. Çıktı doğrulama, hata yönetimi ve güvenlik kontrollerini uygula.
7. Kalite, gecikme ve maliyeti ölç; iyileştir ve sonuçları belgele.

Not: Bu mimari bir başlangıç noktasıdır. Her projede tüm bileşenlerin bulunması gerekmez. Kullanılmayan bileşenler ve mimari sadeleştirmeler proje raporunda gerekçelendirilmelidir.
