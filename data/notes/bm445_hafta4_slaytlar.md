## Slayt 1
BM 445: Büyük Dil Modeli Uygulamaları
Referans mimariyle yapay zekâ uygulaması geliştirme

BM 445
Büyük Dil Modeli Uygulamaları
Referans mimariyle yapay zekâ uygulaması geliştirme
Teknik ders sunumu • 30 slayt


## Slayt 2
Referans mimari nedir?
• Bir uygulama sınıfı için ortak bileşenleri, sorumlulukları ve ilişkileri tanımlayan teknik çerçevedir.
• Tek bir ürünü veya teknoloji markasını zorunlu kılmaz; alternatif uygulamalara izin verir.
• Öğrencilerin farklı projelerini ortak ölçütlerle tasarlamayı ve değerlendirmeyi kolaylaştırır.
• Mimari bir başlangıç noktasıdır; proje gereksinimlerine göre gerekçeli uyarlama yapılır.


## Slayt 3
Neden ortak bir mimari kullanıyoruz?
• Tekrar kullanılabilirlik: benzer işlevler her projede baştan tasarlanmaz.
• Değiştirilebilirlik: model veya arayüz değişikliği diğer bileşenlere daha az yansır.
• Test edilebilirlik: her bileşenin sorumluluğu ve başarı ölçütü belirginleşir.
• İzlenebilirlik: hata, maliyet, gecikme ve kalite sorunları daha kolay analiz edilir.


## Slayt 4
Mimari ilkeler
• Tek sorumluluk: her bileşen açık bir görev üstlenir.
• Arayüz üzerinden iletişim: bileşenler tanımlı API ve veri sözleşmeleriyle konuşur.
• Güvenli varsayılanlar: kimlik bilgileri, kullanıcı verileri ve model çıktıları korunur.
• Basit başla: ders projelerinde gereksiz mikroservisler ve altyapı karmaşıklığı eklenmez.
• Ölç ve geliştir: tasarım kararları test sonuçları ve gözlemlenebilir verilerle değerlendirilir.


## Slayt 5
Üst düzey referans mimari
Ana akış bileşenleri ve çapraz platform hizmetleri
KullanıcıArayüzü
API Gateway
BackendServisleri
Model Gateway
LLM / RAG
Prompt ve Bağlam Yönetimi
Çıktı Kontrolü ve Biçimlendirme
ORTAK PLATFORM HİZMETLERİ  |  Güvenlik ve erişim  •  İzleme  •  Yapay zekâ değerlendirme  •  Yaşam döngüsü
• Çapraz hizmetler bütün bileşenleri destekler; ayrı sunucular olmak zorunda değildir.


## Slayt 6
Bileşen 1 — Kullanıcı arayüzü
• Kullanıcı girdisini alır; sonuçları, hata mesajlarını ve işlem durumunu gösterir.
• Dosya yükleme, sohbet, arama veya sonuç görüntüleme gibi etkileşimleri sunar.
• Anlaşılır geri bildirim, erişilebilirlik ve kullanılabilirlik gözetilir.
• Model API anahtarı gibi gizli bilgiler istemci tarafına yerleştirilmez.


## Slayt 7
Bileşen 2 — API Gateway
• İstemci isteklerini uygulama servislerine yönlendiren kontrollü giriş noktasıdır.
• Kimlik doğrulama, istek sınırlandırma, temel doğrulama ve yönlendirme uygulayabilir.
• İstek boyutu, zaman aşımı ve hata yanıtları için kurallar tanımlar.
• Küçük bir prototipte bu işlevler backend içinde olabilir; ayrıştırma gereksinime bağlıdır.


## Slayt 8
Bileşen 3 — Backend servisleri
• Uygulamanın iş kurallarını ve süreç akışını yürütür.
• Kullanıcı girdisini doğrular; dosya, oturum ve iş durumu yönetimini yapar.
• Prompt ve model çağrısı için gerekli veriyi hazırlar; çıktıyı uygulama biçimine dönüştürür.
• Model sağlayıcısına ait ayrıntılar iş mantığının her yerine dağılmamalıdır.


## Slayt 9
Bileşen 4 — Model Gateway
• Uygulama ile bir veya daha fazla model/sağlayıcı arasındaki erişim katmanıdır.
• Model seçimi, sağlayıcı adaptörleri, zaman aşımı, yeniden deneme ve hata yönetimini düzenleyebilir.
• Model adı, parametreler ve sağlayıcı yanıtları ortak bir uygulama arayüzüyle soyutlanabilir.
• Her projede ayrı servis olmak zorunda değildir; bir modül veya adaptör de yeterli olabilir.


## Slayt 10
Bileşen 5 — Prompt ve bağlam yönetimi
• Sistem talimatlarını, görev promptlarını ve kullanıcı girdilerini birleştirir.
• Prompt şablonlarını sürümler; değişkenleri doğrular ve beklenen çıktı biçimini belirtir.
• Gerekirse konuşma geçmişi, uygulama bağlamı ve RAG ile bulunan belgeleri ekler.
• Prompt injection ve güvenilmeyen içerik riskleri tasarım ve testlerde ele alınır.


## Slayt 11
Bileşen 6 — LLM ve bilgi erişimi
• LLM metin üretimi, sınıflandırma, özetleme veya soru-cevap gibi görevleri yerine getirir.
• Model API ile çağrılabilir veya uygun altyapıda yerel olarak sunulabilir.
• RAG gerekiyorsa belge alma, parçalama, embedding, indeksleme ve ilgili parçaları getirme akışı eklenir.
• Fine-tuning varsayılan seçenek değildir; ihtiyaç, veri ve değerlendirme gerekçesi varsa düşünülür.


## Slayt 12
Çapraz paket 1 — Güvenlik ve erişim
• Kimlik doğrulama ve rol/izin kontrolleri.
• API anahtarları ve diğer sırların güvenli saklanması.
• İletim ve depolamada uygun şifreleme; gerekli olduğunda kişisel verilerin maskelenmesi.
• Dosya türü/boyutu kontrolleri, kötüye kullanım önlemleri ve veri saklama kuralları.
• Güvenlik sorumluluğu tek bir kutuya değil, bütün bileşenlere yayılır.


## Slayt 13
Çapraz paket 2 — İzleme ve gözlemlenebilirlik
• Loglar: hata ve işlem olaylarının kaydı; hassas veriler loglara gereksiz yere yazılmaz.
• Metrikler: gecikme, hata oranı, token kullanımı, maliyet ve istek hacmi.
• İstek takibi: bir kullanıcı isteğinin API'den model yanıtına kadar izlenebilmesi.
• Alarmlar ve panolar: olağandışı hata, gecikme veya maliyet artışlarını fark etmek.


## Slayt 14
Çapraz paket 3 — Yapay zekâ kalite değerlendirmesi
• Önceden hazırlanmış örneklerle sistematik test seti oluşturulur.
• Doğruluk, ilgililik, tutarlılık, kaynaklara dayanma ve biçim uygunluğu ölçülür.
• Halüsinasyon, zararlı çıktı, önyargı ve prompt injection senaryoları test edilir.
• İnsan değerlendirmesi gerektiğinde açık ölçütlerle ve kayıtlı sonuçlarla yürütülür.


## Slayt 15
Çapraz paket 4 — Yaşam döngüsü ve yapılandırma
• Model, prompt, uygulama ve veri/indeks sürümleri kaydedilir.
• Yapılandırmalar koddan ayrılır; ortam değişkenleri ve sırlar güvenli yönetilir.
• Değişiklikler test edilir; sürüm geri alma ve dağıtım adımları tanımlanır.
• Model sağlayıcısı, fiyatlandırma veya davranış değişikliği uygulamayı etkileyebileceği için izlenir.


## Slayt 16
İstek akışı: baştan sona
Kullanıcı isteğinden doğrulanmış yanıta


## Slayt 17
Prompt tasarımını mühendislik sürecine dönüştürmek
Kullanıcı
Arayüz
API +Backend
Prompt +Bağlam
ModelGateway
LLM / RAG
Çıktı kontrolü
Yanıt biçimlendirme
• İş akışında doğrulama, hata yönetimi ve güvenlik kontrolleri uygun noktalarda uygulanır.


## Slayt 18
RAG ne zaman gerekir?
• Yanıtın güncel, kuruma özel veya kullanıcı belgelerine dayalı olması gerekiyorsa RAG değerlendirilebilir.
• Temel akış: belge alma → metin çıkarma → parçalama → embedding/indeks → ilgili parçaları getirme → prompt'a ekleme.
• Getirilen kaynakların izlenebilir olması ve yanıtın kaynaklarla tutarlılığı test edilmelidir.
• Az miktarda metin ve basit görevlerde RAG gereksiz karmaşıklık yaratabilir.


## Slayt 19
Model seçimi ve maliyet
• Görev karmaşıklığı, yanıt kalitesi, gecikme ve bağlam uzunluğu birlikte değerlendirilir.
• Token tüketimi ve çağrı sayısı maliyeti belirleyen temel etkenlerdendir.
• Daha küçük/ucuz model yeterliyse daha büyük model otomatik olarak seçilmemelidir.
• Ölçüm yap: örnek görevlerde kalite, hız ve maliyet karşılaştırması kaydet.
• Veri gizliliği, sağlayıcı koşulları ve kullanım sınırları seçim kararına dahildir.


## Slayt 20
Hata yönetimi ve dayanıklılık
• Ağ hataları, hız sınırı, zaman aşımı ve sağlayıcı kesintileri beklenen durumlardır.
• Sınırlı yeniden deneme ve artan bekleme aralıkları uygulanabilir.
• Kullanıcıya anlaşılır hata mesajı ve gerektiğinde tekrar deneme seçeneği sunulur.
• Başarısızlıkta güvenli davran: boş veya doğrulanmamış çıktıyı kesin bilgi gibi gösterme.
• Yeniden deneme döngüleri maliyeti artırabileceği için sınırlandırılmalıdır.


## Slayt 21
Çıktı kontrolü ve doğrulama
• Model çıktısının biçimi ve zorunlu alanları kontrol edilir.
• Uygulama kuralları ve veri sınırları backend tarafından doğrulanır.
• Kaynak gerektiren yanıtlar için kaynak varlığı ve içerikle uyum kontrol edilebilir.
• Yüksek riskli kararlar yalnızca model çıktısına bırakılmaz; insan incelemesi gerekebilir.
• Kontrol başarısızsa düzeltme, yeniden üretim veya kullanıcıya hata bildirme yolu belirlenir.


## Slayt 22
Örnek senaryo — Akademik makale analizi
• Kullanıcı PDF yükler ve özet, yöntem, temel katkılar ve sınırlılıklar ister.
• Backend dosya türünü ve boyutunu kontrol eder; metni çıkarır ve gerekli bölümleri hazırlar.
• Prompt katmanı görevi ve çıktı şemasını tanımlar; model yanıt üretir.
• Çıktı şema ve içerik kontrollerinden geçer; sonuç kullanıcıya sunulur.
• Belge uzunluğu veya çoklu belge araması gerektiriyorsa RAG ya da parçalı işleme eklenebilir.


## Slayt 23
Örnek senaryonun mimariye eşlenmesi
• Kullanıcı arayüzü: PDF yükleme, görev seçimi ve sonuç ekranı.
• API Gateway: istek sınırı, erişim kontrolü ve yönlendirme.
• Backend: dosya işleme, metin çıkarma, iş akışı ve çıktı doğrulama.
• Model Gateway: model çağrısı, zaman aşımı ve hata yönetimi.
• Prompt/bağlam: özetleme talimatı ve yapılandırılmış çıktı tanımı.
• Çapraz hizmetler: log, kalite testleri, veri koruma ve sürüm takibi.


## Slayt 24
Test stratejisi
• Birim testleri: dosya doğrulama, prompt oluşturma, çıktı ayrıştırma gibi küçük işlevler.
• Entegrasyon testleri: backend–model gateway–sağlayıcı akışı.
• Uçtan uca testler: kullanıcı girdisinden sonuç ekranına kadar tam senaryo.
• Kalite testleri: sabit örnek veri setiyle yanıt kalitesi ve regresyon karşılaştırması.
• Negatif testler: boş girdi, bozuk dosya, uzun içerik, kötü niyetli prompt ve sağlayıcı hatası.


## Slayt 25
Kabul kriterleri nasıl yazılır?
• Ölçülebilir ve doğrulanabilir olmalıdır; “iyi çalışır” tek başına yeterli değildir.
• Örnek: desteklenen PDF yüklendiğinde sistem özet alanını üretir veya anlaşılır hata verir.
• Örnek: geçersiz dosya kabul edilmez ve kullanıcıya hata mesajı gösterilir.
• Örnek: test kümesindeki yanıtların belirlenen biçim koşullarını karşılama oranı raporlanır.
• Örnek: model çağrısında hata oluştuğunda sırlar açığa çıkmaz ve işlem kaydı tutulur.


## Slayt 26
Performans ve kullanılabilirlik
• Yanıt süresi, eşzamanlı kullanıcı sayısı ve istek hacmi hedefleri belirlenir.
• Uzun süren işlemlerde yükleniyor durumu ve işlem tamamlanma bilgisi gösterilir.
• Kullanıcı arayüzü hataları anlaşılır biçimde sunar; yeniden deneme yolu sağlar.
• Token/çıktı uzunluğu sınırları ve dosya boyutu kısıtları açıkça tanımlanır.
• Performans iddiaları ölçüm sonuçlarıyla desteklenir.


## Slayt 27
Etik, mahremiyet ve sorumlu kullanım
• Kullanıcıya yapay zekâ kullanıldığı ve sonuçların sınırları gerektiğinde açıklanır.
• Kişisel veya hassas veriler yalnızca gerekli olduğu ölçüde işlenir.
• Önyargı, zararlı içerik ve ayrımcı sonuçlar test edilir.
• Kaynak, atıf ve telif koşulları kullanım senaryosuna göre ele alınır.
• Yapay zekâ çıktısı kesin gerçek olarak sunulmaz; uygun belirsizlik ve doğrulama mekanizmaları eklenir.


## Slayt 28
Öğrenci proje iş akışı
• 1. Problem ve hedef kullanıcıyı tanımla.
• 2. Kullanıcı ihtiyaçlarını ve işlevsel/teknik gereksinimleri yaz.
• 3. Referans mimariye göre bileşenleri ve veri akışını çiz.
• 4. Arayüz ve backend prototipini kur; model erişimini entegre et.
• 5. Prompt/bağlam yönetimini uygula; gerekliyse RAG ekle.
• 6. Test, güvenlik, kalite, performans ve maliyet değerlendirmesi yap.


## Slayt 29
Teslimatlar ve değerlendirme ölçütleri
• Çalışan prototip ve çalıştırma yönergesi.
• Referans mimari diyagramı ve uçtan uca veri akışı.
• Arayüz taslağı/ekran görüntüleri ve backend bileşen açıklaması.
• Prompt örnekleri, model seçimi gerekçesi ve varsa RAG kaynak yaklaşımı.
• Test planı, test sonuçları, kabul kriterleri ve bilinen sınırlılıklar.
• Değerlendirme: işlevsellik, mimari uyum, çıktı kalitesi, güvenlik, test kanıtı ve teknik açıklama.


## Slayt 30
Sonuç: model çağrısından mühendislik ürünü uygulamaya
• Referans mimari, uygulamanın parçalarını ve sorumluluklarını görünür kılar.
• Model, prompt, bağlam, backend ve kullanıcı deneyimi birlikte tasarlanmalıdır.
• Kalite, güvenlik, izleme ve yaşam döngüsü ilk günden düşünülmelidir.
• Başarı ölçütü yalnızca modelin yanıt üretmesi değil; uygulamanın güvenilir ve test edilebilir olmasıdır.
• Her öğrenci kendi problemini seçer; mimariyi gerekçeli biçimde uygular ve sonuçlarını kanıtlarla sunar.

