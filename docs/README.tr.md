# WhatsApp Access

WhatsApp Access, WhatsApp sohbetlerini, sesli mesajları, durumları ve aramaları NVDA ile kullanılabilen
bir pencerede sunar. WhatsApp Web arka planda çalışır. Penceredeki listeleri ok tuşlarıyla, denetimleri
Tab ve Shift+Tab ile gezebilirsiniz.

## Kurulum ve dil

1. `.nvda-addon` dosyasını açın. NVDA yüklemeyi onaylamanızı ve ardından yeniden başlatmanızı ister.
2. **NVDA menüsü → Tercihler → Ayarlar → WhatsApp Access** yolunu izleyin.
3. Panelin başındaki **Dil** veya **Language / Dil** listesinden **Türkçe** seçeneğini seçin.
4. Ayarları kaydedip NVDA'yı yeniden başlatın. Bu seçim eklentinin arayüzü ve bildirimleri için geçerlidir.

Windows 10 veya 11, NVDA 2025.1 ya da sonrası ve Chromium tabanlı bir tarayıcının en az 120. sürümü
gerekir. Örneğin Chrome, Brave veya Microsoft Edge kullanabilirsiniz.

## İlk bağlantı

1. **NVDA+Shift+W** tuşlarına basın. Kurulumda eklentiye ait gizli tarayıcıyı seçebilirsiniz.
2. Telefon numaranızı ülke koduyla birlikte girin. Örneğin `+90 532 123 45 67`.
3. Eklenti sekiz karakterli bağlantı kodunu okur. Telefonunuzdaki WhatsApp'ta **Ayarlar → Bağlı cihazlar
   → Cihaz bağla → Telefon numarasıyla bağla** yolunu izleyip kodu girin.
4. Telefonunuz onayladığında sohbetler açılır. Bağlantı sonraki açılışlarda korunur.

## Sık kullanılan kısayollar

| Tuş | İşlev |
| --- | --- |
| NVDA+Shift+W | WhatsApp penceresini açar. |
| Ctrl+1 ile Ctrl+8 arası | Sırayla sohbetler, durum, aramalar, arşivlenenler, yıldızlılar, kanallar, topluluklar ve ayarları açar. |
| Alt+S | Sohbet arama kutusuna gider. |
| Alt+E | Mesaj yazma kutusuna gider. Enter gönderir, Shift+Enter yeni satır açar. |
| Ctrl+N | Yeni sohbet: bir kişinin adını veya ülke koduyla herhangi bir numarayı yazın. Kişilerinizde olmayan numara "kişilerinizde değil" olarak ilk sırada çıkar. Aynı pencerede ve **Yeni** düğmesinin menüsünde **Yeni kişi** de vardır. |
| Ctrl+F | Açık sohbette arama: yazdıkça mesajları bulur. Yanındaki **Göster** seçimi yalnızca fotoğrafları, videoları, sesli mesajları, belgeleri, bağlantıları veya anketleri gösterir. Escape aramayı kapatır. |
| Enter (bağlantıda) | YouTube veya TikTok gibi bir video bağlantısının sesini burada oynatır: Birden çok video bağlantısında Enter hangisinin oynatılacağını sorar. Enter duraklatır, sol ve sağ ok 5 saniye geri ve ileri alır, Escape durdurur. Tab ile her bağlantıyı tarayıcıda açan düğmelere ulaşılır (Alt+L). Bir şey çalarken mesaj kutusunun düğmelerinden sonra oynatıcı düğmeleri çıkar: duraklat veya oynat, 10 saniye geri, 10 saniye ileri, durdur ve ses düzeyi. |
| Enter (metin mesajında) | Mesajın tamamını salt okunur bir kutuda gösterir; harf harf, kelime kelime veya satır satır okuyabilirsiniz. Alt+C bunu metni olan her mesajda yapar. |
| Ctrl+V (mesaj kutusunda) | Kopyalanan dosyaları veya resmi ekler. Eklenen dosyalar gönderilmeden önce ayrıntılarıyla gösterilir: her birine açıklama yazabilir, Enter ile gönderebilir, Escape ile vazgeçebilirsiniz. |
| Alt+A, **Mesaj zamanla** | Yazdığınız mesajı veya açıklamasıyla bir fotoğrafı ya da videoyu 10 dakika ile 14 gün sonrası arasında seçtiğiniz zamanda gönderir; bilgisayar kapalı olabilir. Sohbetin diğer seçeneklerindeki **Zamanlanmış mesajlar** bekleyenleri gösterir, Delete iptal eder. WhatsApp bunu hesaplara sırayla açar. |
| Alt+F | Mesajı bir veya daha fazla sohbete iletir; mesajın menüsündeki **İlet** de aynısını yapar (Uygulama tuşu). WhatsApp'ın izin verdiği her mesaj, sizinki de başkasınınki de: aramalar, bildirimler ve silinen mesajlar iletilmez. |
| Alt+1, Alt+2, Alt+3, Alt+4 | Sırayla mesajlara, ilk okunmamış mesaja, sohbet listesine ve sabitlenmiş mesaja gider. |
| Uygulama tuşu | Seçili sohbetin veya mesajın menüsünü açar. |
| Ctrl+R, Ctrl+Shift+R, Ctrl+D | Sesli mesaj kaydını başlatır veya durdurur, kaydı gönderir ya da siler. |
| NVDA+Alt+A, NVDA+Alt+H | Aramayı yanıtlar, reddeder veya bitirir. |
| NVDA+Alt+M | Arama sırasında mikrofonu açar veya kapatır. |
| NVDA+Ctrl+Tab | Telegram Access penceresine geçer ve geri döner (yalnızca bu iki pencerede). Telegram Access de kuruluysa arama tuşları hangisinde arama varsa onda çalışır. |
| Escape | Açık sohbeti veya pencereyi kapatır. WhatsApp arka planda çalışmayı sürdürür. |
| Ctrl+J | İndirme ve göndermelerin ne kadar ilerlediğini söyler. Uzun sürenler yüzde 25, 50 ve 75'te kendiliğinden de söylenir. |
| Ctrl+/ | Kısayolların tamamını gösterir. |

## Telegram Access ile birlikte

[Telegram Access](https://github.com/InfiArtt/telegram-access) de kuruluysa iki eklenti tek eklenti gibi çalışır: NVDA+Alt+A, H ve M, arama hangisindeyse onda çalışır. NVDA+Ctrl+Tab iki pencere arasında geçiş yapar ve bıraktığınız pencere gizlenir; böylece Escape yalnızca öndeki pencereyi kapatır. Gizlenen pencere kapanmaz, NVDA+Ctrl+Tab onu geri getirir. Bu iki pencerenin dışında NVDA+Ctrl+Tab her zamanki gibi çalışır.

## Ayarlar ve yardım

WhatsApp penceresinde Ctrl+8 ile **Ayarlar** bölümüne geçip **Eklenti ayarları** öğesini açabilirsiniz.
Panelde dil, hangi sohbetlerin yeni mesajlarının seslendirileceği ve güncelleme denetimi bulunur.
Diğer ayarlar düğmelerle açılan kendi iletişim kutularındadır: **Bağlantı ve tarayıcı**, **Seslendirme
ve ipuçları**, **Sesler ve ses düzeyleri** (ses düzeyleri kaydırıcıdır: oklar yüzde 1, Page Up ve Page
Down yüzde 10 değiştirir), **Mikrofon, hoparlör ve sesli mesajlar** ile **Çeviri ve Meta AI**. Bu
kutulardaki **Tamam** değişikliklerinizi tutar, **İptal** geri alır; hepsini NVDA'nın **Tamam** veya
**Uygula** düğmesi kaydeder.

Bir grupta olanlar, örneğin katılan ve ayrılanlar, grubun mesajları arasında yer alır; açık grupta
hemen seslendirilir. **Seslendirme ve ipuçları** altında bunu tüm gruplar için açabilir veya
kapatabilirsiniz. Yöneticiler **Grubu yönet** altındaki **Katılma istekleri** listesinde kişileri
Boşluk ile işaretleyip onaylayabilir veya reddedebilir; sohbetteki istekte Enter da bu listeyi açar.

Aramalar veya başka bir özellik çalışmazsa Ctrl+8 bölümündeki **WhatsApp özelliklerini denetle**
öğesini çalıştırabilirsiniz. Bu araç, eklentinin kullandığı WhatsApp Web özelliklerini kontrol eder.
WhatsApp Web değişiklikleri eklentide güncelleme gerektirebilir.

WhatsApp Access ücretsizdir. Size yardımcı oluyorsa geliştirilmesini
[PayPal](https://paypal.me/rafli23115) üzerinden bağış yaparak destekleyebilirsiniz. NVDA ayarlarındaki
WhatsApp Access bölümünde de bir **bağış** düğmesi vardır.

Ayrıntılar için [İngilizce kullanım kılavuzuna](https://github.com/InfiArtt/whatsapp-access#readme) bakın.
