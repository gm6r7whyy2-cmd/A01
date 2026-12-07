# Codify uchun jonli desktop yordamchi

## A01 0.10

Dastur **Agent** sahifasida ochiladi. **Dunyo** sahifasida Toshkent vaqti bo‘yicha bugun e’lon qilingan yangiliklar ko‘rinadi. Mahalliy nashrlar birinchi chiqadi. Kun almashganda kechagi xabarlar chiqariladi.

**Xotira.** Eski manbalar va fayllar mahalliy bilimlar omborida saqlanadi. Birinchi manba saqlanganda, avvalgi bilimlar ombori ochilganda yoki dastlabki sozlash tugaganda dastur Hindsight va ko‘p tilli qidiruv modelini internetdan yuklab, eski bilimlarni indekslaydi. Birinchi yuklash vaqt olishi mumkin. Jarayonni **Sozlamalar → Ulanishlar → Hindsight xotirasi** orqali kuzating. Bir profilga ulangan Telegram, HUD va Android shu manbalardan foydalanadi. Kompyuter va VPS alohida profillardir.

**Xotira grafigi.** Graf fonini surib 3D ko‘rinishni aylantiring. Shift bilan surish grafni siljitadi. **Sig‘dirish** barcha tugunlarni maydonga qaytaradi. Tugunni tanlash uning matni va bog‘lanishlarini ochadi.

**Loyihalar.** Papkani tanlang yoki to‘liq manzilini kiriting, loyiha konteksti va agent amal qiladigan ko‘rsatmalarni yozib saqlang. Keyingi topshiriqni shu loyiha ichidan yuboring. Hermes tanlangan papkada ishlaydi va loyiha suhbatini davom ettiradi. **Xotira** bo‘limida bilim uchun doimiy kuzatiladigan papkalarni ham tanlash mumkin.

**AI hisobi.** **Sozlamalar → Ulanishlar → AI hisobini almashtirish** orqali ChatGPT yoki Claude Max obunasi, Claude API yoki OpenRouter tanlanadi. Ulangan hisob uchun **Standart model** ro‘yxatidan tanlang va **Modelni saqlash** tugmasini bosing. Loyihani rasmiy Claude Code dasturida ochish uchun **Claude Code’da ochish** tugmasidan foydalaning.

**Android va iPhone.** A01 ishlayotgan kompyuterda **Agent → Ulanishlar → Android va iPhone → QR kod yaratish**ni bosing. Telefon kamerasi bilan bir martalik kodni skanerlab, ochilgan HTTPS sahifasida A01, yangiliklar va xotiradan foydalaning. Sertifikat o‘rnatilmaydi. Vaqtincha HTTPS manzil localhost.run orqali ishlaydi. QR kod 5 daqiqa amal qiladi. **Sozlamalar → Ulanishlar → Android va iPhone → Telefonlarni uzish** orqali kirishni bekor qiling.

**Hermes kengaytmalari.** Agent sahifasida **Connectorlar va MCP**, **Skillar** yoki **Pluginlar**ni oching. Katalogdagi skill va pluginlarni qidiring yoki GitHub havolasini kiriting. Higgsfield uchun brauzerda hisobga kiring, GitHub uchun repozitoriyga tegishli ruxsatlar berilgan Personal Access Token kiriting. O‘rnatilgan skill va connectorlar shu kompyuterdagi Hermes profiliga qo‘shiladi.


**Subagentlar.** Agent → Subagentlar orqali nom, rol, ish konteksti va ixtiyoriy papka tanlang. A01 ostidagi kartada navbat va bajarilish holati ko‘rinadi. Kartadan alohida chat ochiladi. Ovozli topshiriqlar uchun mikrofon ruxsati va Gemini API kaliti ishlatiladi.

Subagent profilining **Telegram** bo‘limida alohida akkaunt yoki BotFather botini ulang. Botga shaxsiy chatda yozing. Telegram akkauntiga `/agent topshiriq matni` yozing. Egasi username orqali belgilangan bo‘lsa, egasi subagentning shaxsiy chatiga yozadi. Username berilmasa, akkauntning **Saqlangan xabarlar** bo‘limiga yozing. Desktop ochiq turganida Telegram orqali berilgan vazifa va javoblar ham subagent chatida chiqadi.

**Telegram topshiriqlari.** A01’ga yoki subagentga Telegram chat nomini va vazifani ayting. Masalan, «Xaridlar guruhida yetkazib berish kechikkanini yozganlarni xabar havolalari bilan top» yoki «@username’ga ertaga soat 10 da bog‘lanishimizni akkauntingdan yoz». Agent o‘ziga ulangan hisobdan foydalanadi. Xabar yuborilganini Telegram qaytargan xabar ID si tasdiqlaydi.

Telegram akkaunti ruxsat berilgan chat tarixini o‘qiydi. Bot qidiruvi ilova o‘z botiga Telegram’dan olgan xabarlarni qamrab oladi. Guruhning odatiy xabarlari uchun botning Telegram’dagi Privacy Mode sozlamasi va guruhdagi ruxsatlari qo‘llanadi. Bot shaxsiy foydalanuvchiga yozishi uchun u avval botni ochib Start bosgan bo‘lishi kerak. Subagent botiga guruhda faqat biriktirilgan egasi `/agent@bot_username topshiriq` shaklida buyruq bera oladi.

## Telegram qoidalari, hisobotlar va umumiy xotira

1. **Telegram bot** bosqichida BotFather tokenini kiriting va Start havolasi orqali botni juftlang. Botni kerakli guruhga qo‘shib, asosiy akkauntingizdan guruhda **/guruh@BOT_USERNAME** yuboring. Oddiy guruh xabarlarini qabul qilish uchun BotFather’da Group Privacy sozlamasini moslang yoki botni guruh administratori qiling. [Telegram qo‘llanmasi](https://core.telegram.org/bots/faq#what-messages-will-my-bot-get)
2. **Telegram akkaunt** bosqichida shaxsiy yoki alohida yordamchi akkauntini kod va kerak bo‘lsa 2FA paroli bilan ulang. Bitta akkaunt uchun **Shu akkauntdan foydalanish**ni tanlang. Saqlangan xabarlarda yoki guruhda **/yordamchi savol** va **/bilim yangi fakt** ishlaydi. Xabar va hisobotlar Saqlangan xabarlarga boradi. Ovozli qo‘ng‘iroq uchun boshqa kontaktni tanlang. Alohida yordamchi akkaunt ishlatsangiz, asosiy akkauntingizni egasi sifatida belgilang. Yakunlashda kerakli xizmatlarni ishga tushiring. Bot va user akkaunt alohida ishlay oladi. Qo‘ng‘iroqni paneldan boshlash yoki yordamchi akkauntga Telegram’da telefon qilish mumkin. Native ovoz transporti Windows x64 va Apple Silicon macOS 14+ uchun paketlanadi.
3. HUD’dagi **A01’ga yozish**, jonli ovoz yoki shaxsiy chatda qoida ayting. Masalan, **«Xaridlar guruhida yetkazish kechikishi haqida yozishsa, menga bir jumlada xabar ber»**. Guruhda **/yordamchi@BOT_USERNAME** dan keyin savol yozing. Javob egasining shaxsiy chatiga boradi. **Vazifalar → Telegram guruh qoidalari** orqali natijalarni ko‘ring yoki qoidani to‘xtating.
4. **«Xaridlar guruhidagi chek rasmlaridan xarajatlarni har kuni soat 07:00 va 17:00 da jamlab ber»** deb so‘rang. Rasmlar uchun Gemini kalitini ulang. Har bir hisobot shu kun boshidan belgilangan vaqtgacha, qoida yoqilgandan beri olingan xabarlarni qamrab oladi. 17:00 dagi jami 07:00 dagi xarajatlarni ham o‘z ichiga oladi. Bir xabar IDsi bir marta hisoblanadi. Bir xil rasm fayli qayta jo‘natilsa, kunlik jamiga bir marta kiradi. Chekning boshqa rakursdan olingan suratini alohida tekshiring. Noaniq cheklarni asl xabar raqami bo‘yicha tekshiring.
5. **Google Sheets** uchun Google Cloud loyihasida Sheets API’ni yoqing. Ustada Sheets yozish ruxsatini belgilang. Topshiriqda tahrirlash huquqingiz bor jadval havolasi va varaq nomini ayting. Har bir valyuta uchun qoida IDsi, vaqt, chat IDsi, valyuta, jami va tekshiriladigan xabar raqamlari yoziladi. Boshqa tizim uchun HTTPS webhook manzilini bering. Unga shu ma’lumotlar JSON shaklida boradi. Reja bajarilishi uchun xizmat ishlayotgan kompyuter yoki server yoqilgan bo‘lishi kerak.
6. **Xotira → Papka tanlash** orqali hujjatlar papkalarini qo‘shing. Desktop yoki Telegram xizmati ishlaganda yangi va o‘zgargan fayllar indekslanadi. Matnli PDF, ofis hujjatlari va matnlar mahalliy o‘qiladi. Media tahlili sozlangan Gemini xizmatiga yuboriladi. Bir profildagi Telegram va HUD shu ombordan foydalanadi. Egasi yangi amaldagi qiymatni bildirganda AI tegishli faktni dalilga bog‘laydi va avvalgi qiymatni tarixga o‘tkazadi. Noaniq ziddiyatlar **Xotira → Faktlar**da ko‘rinadi. Alohida VPS va desktop profillarida mustaqil ombor ishlaydi.
7. Ovozda yoki yozma ravishda **«Bugun O‘zbekistondagi muhim xabarlar qaysilar?»** yoki **«Toshkent · Jomiy kamerasida hozir nima ko‘rinyapti?»** deb so‘rang. Yangiliklar uchun nashr vaqti va havolasi, kamera uchun kadr olingan vaqt mavjud. Efir uzilganda tasvirni tahlil qilish uchun yangi kadr talab qilinadi. Shaxsiy kamera uchun **Uy kameralari**da egasi bergan ulanish ma’lumotlarini kiriting.

## A01 HUD

Erkak avatarining lab harakati yordamchining ijro etilayotgan ovoziga moslashadi. Portret to‘liq va suzuvchi oynada ishlaydi.

**Jonli HUD** oynasida kameralar, telekanallar, parvozlar, ob-havo va yangiliklar qatlamlari mavjud. Xarita O‘zbekiston markazida ochiladi. **O‘zbekiston** shu ko‘rinishga qaytaradi, **Dunyo** butun Yerni ko‘rsatadi, **Kengaytirish** xaritaga butun oynani beradi. Kamera va telekanal belgilari monitorni ochadi. Amirsoy tasvirlarida oqimdan olingan kadr va uning vaqti yoki kurort galereyasidan olingan surat belgilanadi. Ayrim kanallar efirni faqat o‘z sahifasida ko‘rsatadi. [Amirsoy kameralari](https://snowbro.uz/#cameras) · [O‘zbekiston 24](https://mtrk.uz/live/ozbekiston-24)

**Global kuzatuv → Trend radar** oynasida O‘zbekiston va dunyo ko‘rinishlarini yonma-yon oching yoki boshqa mamlakatni tanlang. Platforma va matn bo‘yicha saralash, manbani brauzerda ochish hamda yangilash mumkin. **Manbalar** har bir oqimning oxirgi tekshiruvini ko‘rsatadi.

- **Google Trends** mamlakat bo‘yicha qidiruvlarni va manba bergan taxminiy hajmni ko‘rsatadi. Dunyo ko‘rinishi sakkizta mamlakatdan namuna oladi va yozilishi bir xil mavzularni birlashtiradi. [Google Trends](https://support.google.com/trends/answer/3076011)
- **Telegram** o‘zbekcha va inglizcha kataloglarda obunachisi eng tez o‘sgan ochiq kanallarni ko‘rsatadi. O‘zbekiston postlari bo‘yicha TGStat reytingi brauzerda ochiladi. [Search-t.me](https://uz.search-t.me/trending) · [TGStat](https://uz.tgstat.com/ratings/posts)
- **Yangiliklar** Kun.uz, Gazeta.uz, Daryo, Spot, BBC World va Al Jazeera nashrlarining Toshkent vaqti bilan bugun chiqqan sarlavhalarini ko‘rsatadi. Desktop ilova ochiq bo‘lsa, asosiy HUD yangilik manbalarini fonda har 10 daqiqada tekshiradi. Yangi kun boshlanganda kechagi maqolalar HUD, Trend radar va AI yangilik natijalaridan chiqadi. Internet uzilsa, shu kunning avval olingan maqolalari ko‘rinishi mumkin.
- **Platformalardagi reytinglar** TikTok Creative Center, Instagram Reels uchun Spytrend va YouTube hamda X uchun Trends24 sahifalarini brauzerda ochadi. [TikTok Creative Center](https://ads.tiktok.com/creative/creativeCenter/trends?LanguageId=1) · [Spytrend](https://spytrend.com/top-viral-videos) · [YouTube Trends24](https://youtube.trends24.in/) · [X Trends24](https://trends24.in/)

YouTube, X va TikTok API natijalarini panelga qo‘shish uchun desktop profilining `.env` faylida o‘zingiz ishlatadigan provayderni sozlang. YouTube uchun `HPA_TRENDS_YOUTUBE_API_KEY`, X uchun `HPA_TRENDS_X_BEARER_TOKEN`, TikTok Business uchun `HPA_TRENDS_TIKTOK_ACCESS_TOKEN` va `HPA_TRENDS_TIKTOK_ADVERTISER_ID` ishlatiladi. Sozlagach, ilovani qayta oching. X oqimi dunyo ko‘rinishida chiqadi. TikTok ma’lumotlari platforma qo‘llaydigan mamlakatlarda chiqadi. Dunyo ko‘rinishidagi TikTok namunasi AQSHdan olinadi. API so‘rovlari provayder hisobidagi limitlardan foydalanadi. [YouTube Data API](https://developers.google.com/youtube/data/reference/rest/v3/videos/list) · [X Trends API](https://docs.x.com/x-api/trends/get-trends-by-woeid) · [TikTok Business Discovery API](https://business-api.tiktok.com/portal/docs?id=1825119032526849)

**Global kuzatuv → Uy kameralari → Kamera qo‘shish** tugmasidan foydalaning. ONVIF yoqilgan kameraga IP manzil va kamera login-parolini kiriting. ONVIF porti alohida bo‘lsa, uni IP manzilga qo‘shing. Kamera yoki videoregistratorda RTSP, HTTP MJPEG, HLS oqimi yoki HTTP(S) kadr manzili bo‘lsa, mos ulanish turini tanlab, havolani kiriting. Panelda kameraning muntazam yangilanadigan kadri va olingan vaqti ko‘rinadi. Ulanishlar desktop ilova ishlayotgan kompyuterdan ochiladi. Kompyuter kamera tarmog‘iga kira olishi kerak. Faqat ishlab chiqaruvchining yopiq bulut ilovasi orqali ishlaydigan kameraga standart oqim havolasi yoki mos videoregistrator kerak.

Kamerani tanlang va **A01’dan so‘rash** maydoniga «Darvoza ochiqmi?» kabi savol yozing. Jonli suhbatda ham kamera nomi bilan so‘rash mumkin, masalan «Hovli kamerasida nima ko‘rinyapti?». A01 tanlangan kameraning joriy kadri asosida javob beradi. Ovoz bilan savolda to‘rttagacha kamerani paneldagi nomi bilan aytish mumkin. Tahlil uchun desktopda sozlangan Gemini yoki OpenAI API kaliti ishlatiladi. Savol bilan tegishli kadrlar AI provayderiga yuboriladi. Seansda ekran ulashish yoqilgan bo‘lsa, ekranda ko‘rinayotgan kamera tasvirlari ham ulashilgan ekranga kiradi. Kamera ulanish sozlamalari mahalliy profilning `data/home-cameras.json` faylida saqlanadi.

**Cockpit** rejimida reysni tanlab kabinadan yoki samolyot ortidan qarash mumkin. Balandlik, yerga nisbatan tezlik, kurs va oxirgi kuzatuv vaqti ADSB.lol xabaridan olinadi. Yer manzarasi uchish yo‘nalishiga burilgan OpenStreetMap xaritasidir. **Transit → Toshkent · avtobus** ochiq OpenStreetMap ma’lumotidagi yo‘nalishlar, bekatlar va oxirgi manzillarni ko‘rsatadi. Yo‘nalishni xaritada yoki ro‘yxatda tanlang. **Jonli xaritani ochish** Yandex Maps transport sahifasiga o‘tkazadi. **Toshkent · metro** 50 bekatli rasmiy sxemani ochadi. Yo‘lni yoki bekatni tanlash mumkin. **Boston · 1-avtobus** tanlanganda MBTA yuborgan transport nuqtalari va tanlangan avtobusning kuzatuv izi ko‘rinadi. [OpenStreetMap ma’lumot litsenziyasi](https://www.openstreetmap.org/copyright) · [Toshkent metro sxemasi](https://uzmetro.uz/uz/metro-xaritasi) · [MBTA V3 API](https://api-v3.mbta.com/docs/swagger/index.html)

Toshkent uchun HUD bilan ishlaydigan ochiq ATTO yoki 3TM API manzili tasdiqlanmagan. **ATTO**, **3TM** va **Jonli xaritani ochish** tegishli yo‘lovchi xizmatlarini ochadi. Operator GTFS Realtime VehiclePositions oqimini taqdim etsa, desktop jarayoniga `HPA_TASHKENT_VEHICLES_URL` (HTTPS manzili) beriladi. Oqim Bearer tokenidan foydalansa, token `HPA_TASHKENT_GPS_TOKEN` orqali beriladi. `HPA_TASHKENT_GTFS_ZIP` ayni provayder jadvalining mahalliy ZIP fayliga ishora qiladi. Jadval marshrut raqami va oxirgi manzilni dasturga bog‘laydi. Avtobusni tanlaganda sariq chiziq HUD kuzatgan GPS nuqtalaridan chiziladi. [GTFS Realtime](https://gtfs.org/documentation/realtime/reference/)

**Dunyo → Kameralar** tugmasi xarita ostidagi ochiq kameralar ro‘yxatiga olib boradi. Kameralar 16:9 kartalarda ko‘rinadi. Jonli efir mavjud kartani bosing. Oi-Qaragai va Aqtas kurortlarining to‘qqizta ochiq kamerasi ilova ichidagi pleyerda ochiladi. [Oi-Qaragai kameralari](https://oiqaragai.com/ru/live)

Toshkentdagi Yangi Baxt, Voha, Jomiy, San’at, 4U Tashkent va Botanika Saroyi qurilish kameralarining so‘nggi kadrlari olinadi. NRG-BI jonli efirini kamera kartasidagi **Jonli efirni manbada ochish** tugmasidan ko‘ring. [NRG-BI kameralari](https://nrg-bi.uz/uz-ru/live/1185)

Siyosiy videolar Oliy Majlis palatalari, AQSH Vakillar palatasi, Fransiya Milliy majlisi, Yevrokomissiya, Bundestag, BMT va PBS siyosat tahririyatidan. Kanal majlis vaqtida oqim uzatsa, HUD uning holatini ko‘rsatadi. Rasmiy sahifa tugmasi majlis yozuvlarini yoki tashqi pleyerni ochadi. Siyosiy sarlavhalar mintaqaviy nashrlar, Prezident matbuot xizmati, BBC Politics, PBS, TASS va BMT manbalaridan olinadi.

**Siyosiy aloqalar** tanlovidan chiqishlarni tanlang va **Dalillar**ni oching. Unda ikki manba, sanalar va mavjud videolar ko‘rinadi. Mavzudosh chiqishlar punktir chiziq bilan bog‘lanadi. «Javob» uchun oldingi chiqishga javob berilgani haqidagi manba kerak. Arxiv yozuvlarida yil ko‘rsatiladi. Joriy efir nutqlarini mavzuga bog‘lash kanal bergan subtitrlarga tayanadi.

Kun.uz va Gazeta.uz xabarlari o‘zbekcha olinadi. Boshqa tillardagi sarlavhalar, tavsiflar, Telegram signallari va bilim grafigi dalillarini kompyuterdagi model tarjima qiladi. Xotira oynasida hujjat matnlari, Wiki sahifalari va faktlar ham tarjima qilinadi. **Asl tilni ko‘rish** tugmasi manba matniga qaytaradi. Birinchi tarjima uchun taxminan 625 MB yuklanadi. Tarjima tugaguncha asl matn va holati ko‘rinadi. Model CC BY-NC 4.0 litsenziyasida. [Tarjima modeli](https://huggingface.co/mydubber-org/nllb-200-distilled-600M-ct2-int8)

Xaritada NASA Blue Marble relyefi, 2016-yilgi Black Marble tungi chiroqlari va Natural Earth davlat chegaralaridan foydalaniladi.

[NASA Black Marble](https://science.nasa.gov/earth/earth-observatory/earth-at-night/maps/) · [NASA GIBS Blue Marble](https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?SERVICE=WMS&REQUEST=GetCapabilities) · [Interfeys uchun namuna sifatida o‘rganilgan God’s Eye View](https://github.com/bilawalsidhu/gods-eye-view)

## Ishga tushirish

Windows’da `A01-Setup.exe`ni oching. O‘rnatish tugagach, **A01’ni ochish** tugmasini bosing. Keyingi safar Start menyusidagi **A01** orqali kirasiz. macOS’da arxivdagi `A01.app`ni Applications papkasiga ko‘chiring. Paketlar imzolanmagan. Birinchi ishga tushirishda kerakli kutubxonalar avtomatik yuklanadi. Windows jurnali `%LOCALAPPDATA%\Yordamchi-Desktop\setup.log`, Mac jurnali `~/Library/Application Support/Yordamchi Desktop/launch.log` manzilida.

Birinchi ochilishda **Sozlashni boshlash** tugmasini bosing. Hisobga kirishni brauzerda tasdiqlaganingizdan so‘ng A01 javobni tekshiradi. **Sozlamalar → Kompyuter ruxsatlari** bo‘limida ruxsatlarni tekshiring.

- **Windows.** **Mikrofon sozlamalarini ochish** tugmasini bosing va **Let desktop apps access your microphone** bandini yoqing. Ekran, kursor va klaviatura ruxsatlarini A01 oynasida yoqing. Mikrofon yoki karnay tanlash uchun **Ovoz qurilmalari sozlamalari**ni oching.
- **macOS.** **Microphone sozlamalari**, **Screen & System Audio Recording sozlamalari** va **Accessibility sozlamalari** tugmalari tegishli tizim bo‘limlarini ochadi. A01’ga kerakli ruxsatlarni bering. Ekranga ruxsat bergach, A01’ni qayta oching va **Kompyuter ruxsatlarini tekshirish**ni bosing.

**Ulanishlar → Ovoz** bo‘limida OpenRouter, Gemini Live yoki OpenAI Realtime xizmatini tanlang. OpenRouter’da bitta kalit bilan jonli suhbat modeli, STT, TTS va gapiruvchi ovozni sozlang. **Chat ovozi → OpenRouter** orqali shu STT, TTS va ovozni chatlarga ham qo‘llang. Gemini Live uchun Google AI Studio, OpenAI Realtime uchun OpenAI Platform kaliti ishlatiladi.

BotFather tokenini kiritgandan keyin bot havolasini oching va Telegram’da **Start** tugmasini bosing. Ilovaga qaytib **Bog‘lanishni tekshirish**ni bosing. Telegram akkaunti ixtiyoriy. Google ulanishi uchun Google Cloud’dagi Desktop app OAuth JSON fayli, Instagram uchun esa professional akkauntga ruxsatli Meta tokeni kerak.

**Ulanishlar → Telegram akkaunti** orqali Telegram API ma’lumotlarini kiriting va telefon raqamini tasdiqlang. Ulangan akkaunt A01 ochilganda saqlangan sessiya bilan boshlanadi. Bu sozlamani shu bo‘limda o‘zgartirish mumkin. Agar sessiya muddati tugasa, saqlangan API ma’lumotlari bilan Telegram kodini qayta oling. VPS’da ishlayotgan seansni A01 o‘zi kompyuterga ko‘chirmaydi.

VPS’da A01’ning Docker boti Telegram xabarlarini qabul qiladi. Bot uchun ajratilgan Hermes profilida Telegram adapteri o‘chiriladi. Agar **409 Conflict** takrorlansa, ayni bot tokenini ishlatayotgan boshqa jarayon yoki webhook holatini tekshiring. Ovozli qo‘ng‘iroq uchun Windows yoki macOS’dagi A01 ilovasida Telegram akkaunt xizmatini ishga tushiring.

### Instagram studiyasi

**Sozlamalar → Ulanishlar → Instagram studiyasi** orqali Creator yoki Business akkauntini ulang. **Instagram Login** uchun Instagram user tokeni ishlatiladi. Meta ilovasida `instagram_business_basic`, `instagram_business_content_publish`, `instagram_business_manage_comments` va `instagram_business_manage_insights` ruxsatlarini yoqing. Mahalliy video faylini to‘g‘ridan-to‘g‘ri yuklash uchun **Facebook Login** va Instagramga bog‘langan Facebook Page tokenini tanlang. Bu usulda `instagram_basic`, `instagram_content_publish`, `instagram_manage_comments`, `instagram_manage_insights` va tegishli Page ruxsatlari kerak. Tokenni studiyadagi maxfiy maydonga kiriting. [Meta nashr qo‘llanmasi](https://developers.facebook.com/documentation/instagram-platform/content-publishing) · [Tahlil ruxsatlari](https://developers.facebook.com/documentation/instagram-platform/insights)

- **Nashr** bo‘limida rasm, Reel, Story yoki karuselni tayyorlang. Meta URL orqali olinadigan JPEG yoki videoga ochiq HTTPS havola ishlatadi. Karuselga bir qatorga bittadan havola yozing. Video havolasini `video https://…` shaklida kiriting. Meta mediani tayyorlagach, matn va akkauntni tekshirib **Instagram’da e’lon qilish**ni bosing. Story nashri akkauntning Meta’dagi imkoniyatlariga bog‘liq.
- **Izohlar** bo‘limida postni tanlang, izoh va javoblarini ko‘ring, javob yozing, izohni yashiring yoki oching. Avtojavobni yoqish uchun tanlangan postga kalit ibora va yuboriladigan javobni kiriting. A01 ochiq turganda yangi izohlarni vaqti-vaqti bilan tekshiradi va bir izohga qayta avtomatik javob bermaydi. [Meta izohlar qo‘llanmasi](https://developers.facebook.com/documentation/instagram-platform/comment-moderation)
- **Hisob va tahlil** profil, postlar va Meta qaytargan ko‘rsatkichlarni ko‘rsatadi. **SMM** ulangan A01 AI hisobi orqali kontent rejasi, Reel ssenariysi yoki profil auditi qoralamasini tayyorlaydi. Profil statistikasi kiritilishi ixtiyoriy.
- **Montaj** mahalliy faylni qisqartiradi, kadrni 9:16 ga qirqadi yoki sig‘diradi, kerak bo‘lsa ovozni olib tashlaydi. MP4 kompyuterdagi A01 ish maydoniga saqlanadi va Reel qoralamasiga o‘tkazilishi mumkin. A01’ning `instagram-smm` va `instagram-reel-editor` ko‘nikmalari uchun mavjud profilda `a01 install-skill` buyrug‘i ham ishlaydi.

Telegram orqali qo‘ng‘iroq qilish uchun **Qo‘ng‘iroqlar → Telegramni sozlash**ni oching. Mavjud sessiya topilsa, Telegram’dagi **API development tools** sahifasidan API ID va API Hash’ni kiriting va **Sessiyani tiklash**ni bosing. Sessiya tasdiqlangach, **Shu kompyuter → Ishga tushirish**ni bosing.

Ilovada VPS’ni tanlasangiz, Linux serverda Docker va Docker Compose tayyor bo‘lishi kerak. IP, SSH login va parolni kiriting, serveringiz panelidagi fingerprint bilan solishtiring va o‘rnatishni boshlang. Bot serverda OpenRouter yoki Claude API orqali ishlaydi. Ovozli boshqaruv kompyuterning desktop seansida qoladi.

| Rejim | Suhbatda nima qilish mumkin |
|---|---|
| Faqat ovoz | Savol-javob, javobni bo‘lib yangi savol berish, tanlangan muhitdagi shaxsiy bilim omborini qidirish. |
| Ekran bo‘yicha maslahat | Asosiy monitor tasvirini ulashish, ochiq oynalarni sanash, kerakli joyni suhbat panelidagi ekran nusxasida belgilatish. |
| Kursor va klaviatura | Dastur va sayt ochish, brauzerda qidirish, oynani oldinga chiqarish, tugmalarni bosish, sudrash, aylantirish va matn kiritish. Ovoz bilan qayd, eslatma va fon ishini rejalashtirish. |

A01 suhbatni ilovani sozlashda berilgan ruxsatlarga mos ravishda boshlaydi. Sinov uchun «Bloknotni och», «Brauzerda example.com’ni och» yoki «YouTube’dan musiqa qo‘y» deng. Qo‘shiq nomi yoki YouTube havolasini aytsangiz, A01 shu videoni brauzerda ochadi. Pleyerning avtomatik boshlanishi brauzer sozlamalariga bog‘liq.

**Qarsak bilan uyg‘otish**ni kompyuter ruxsatlaridan yoqing va mahalliy ovoz xizmatini ulang. A01 ochiq turganda bir marta qarsak chaling va uch soniya ichida «Salom, Agent 01» deng. Qarsak qurilmaning o‘zida aniqlanadi. Ibora tekshiruvi uchun qarsakdan keyingi qisqa yozuv ovoz provayderiga yuboriladi. «Xayr», «Ko‘rishguncha» yoki «Suhbatni yakunla» deganda A01 suhbatni yopadi.

**Telegram orqali boshqarish**ni kompyuter ruxsatlaridan yoqing. Mahalliy bot yoki Telegram akkaunt xizmatini ishga tushiring. Buyruqni juftlangan egasining shaxsiy chatidan yuboring. Bitta Telegram akkaunti bilan **Saqlangan xabarlar**ga yozing. A01 ochiq va ish stoli qulfdan ochilgan bo‘lsin. Buyruqlar ro‘yxati uchun `/kompyuter` yuboring. Masalan, `/kompyuter dastur Chrome`, `/kompyuter sayt a01.uz`, `/kompyuter youtube musiqa`, `/kompyuter oynalar` yoki `/kompyuter tugmalar`. Jonli suhbat tugagach Telegram’dan navbatdagi kompyuter buyrug‘ini yuborishingiz mumkin.

Jonli suhbat o‘zbekcha boshlanadi. A01 boshqa tilga faqat suhbatdosh aniq so‘raganda o‘tadi. «Shu javobni inglizcha ayt» deyilsa, keyingi javob yana o‘zbekcha bo‘ladi. «Inglizcha davom et» deyilsa, A01 shu suhbatda inglizcha davom etadi.

Gemini Live asosiy monitor tasvirini taxminan 1,25 soniyada bir marta oladi. OpenAI Realtime asosiy monitor tasvirini kerak bo‘lganda so‘raydi. Windows’da boshqaruv ochiq seans va odatiy ilovalarga tegishli. macOS’da mikrofon, Screen Recording va Accessibility ruxsatlarini tizim so‘raydi. Mac qurilmasida amaliy sinov talab qilinadi.

**Ixcham oyna** yordamchini boshqa dastur ustida saqlaydi. Suhbat paytida mikrofonni o‘chirib-yoqish mumkin. Kursor rejimida **Ctrl + Alt + Esc** butun suhbatni to‘xtatadi. Ilovani yopish ham audio va asosiy ekranni ulashishni yakunlaydi. Yangi suhbat boshlanganda oldingi suhbatning paneldagi matni tozalanadi.

Karnay ishlatilganda mikrofon A01’ning javobi va undan keyingi qisqa vaqt davomida pauzada bo‘ladi. **Gapni bo‘lish** tugmasi ovozni to‘xtatadi. A01 yana tinglashga o‘tgach gapiring. Suhbatdan oldin **Quloqchin ishlatyapman** katagini belgilasangiz, gap ustida ovoz bilan bo‘lish mumkin.

**Audio qurilmalari** orqali mikrofon va karnayni tanlang. Tanlov keyingi suhbatda ishlatiladi. Mikrofon signali harakatlanmasa, qurilma ovozsiz holatdan chiqarilganini va tizimda mikrofon ruxsati yoqilganini tekshiring.

## Server bilan ishlash

**Sozlamalar → Serverni sozlash** orqali A01’ni SSH kaliti tasdiqlangan shaxsiy Linux serverga ulang. Yangi o‘rnatish uchun serverda oddiy SSH foydalanuvchisi, systemd va shu foydalanuvchiga login seansisiz xizmat ishlatish imkoniyati kerak. Profilni nusxalashni tanlasangiz, Telegram sozlamalari, tanlangan API kalitlari, A01 xotirasi, vazifalari va vidjetlari shu serverga ko‘chadi. Loyiha papkalarini alohida tanlash mumkin. Mahalliy AI obunasi uchun ishlatilgan shaxsiy OAuth sessiyasini serverda alohida sozlang.

**Server** muhitini tanlaganingizda A01 vazifalar, xotira, loyihalar va Dunyo vidjetlarini serverdagi nusxadan ochadi. Shu muhitdagi Telegram xizmati kompyuter o‘chiq paytda ham ishlaydi. Lokal va server papkalaridagi keyingi fayl o‘zgarishlari avtomatik birlashtirilmaydi.

Serverda shu versiyadagi agent va uning Gemini kaliti, desktopda serverga kira oladigan SSH alias kerak. Native server uchun mavjud `a01` wrapper ishlaydi. Docker Compose bilan loyiha papkasida:

```sh
docker compose build
docker compose run --rm agent setup --terminal
docker compose up -d
chmod +x scripts/desktop-container.sh
```

Avvaldan sozlangan doimiy volume ishlatilsa, qayta ustadan o‘tish shart emas. Yangi nusxaning hisoblari va sozlash tartibi loyihaning README faylida. Rejalashtirilgan ish yoki Telegram eslatmasini yuborish uchun agent xizmati sozlangan va ishlayotgan bo‘lishi kerak. Coolify foydalanuvchilari compose konfiguratsiyasidagi `HPA_AUTOSTART` va volume yo‘llarini hisobga olishlari kerak. Compose wrapper xizmat ishga tushgan loyiha nomi va compose fayli bilan ishlashi kerak.

Desktop nusxasi uchun manba reposida:

```sh
uv run --frozen a01 desktop-config --ssh-alias mening-vps --remote-wrapper '~/yordamchi/scripts/desktop-container.sh'
```

`~/yordamchi` o‘rniga haqiqiy serverdagi loyiha yo‘lini yozing. Keyin paneldan **Server → Jonli yordamchi**ni tanlang. Server bir seanslik Gemini tokenini SSH orqali beradi va bilim ombori, qaydlar, reja hamda fon vazifalariga javob beradi. Mikrofon va ulashilgan ekran desktopdan bevosita Gemini’ga uzatiladi. Kursor va klaviatura ilova ochilgan kompyuterda ishlaydi. Lokal desktop yopilganda serverdagi jadval va Telegram xizmati ishlashda davom etadi.

### Dunyo vidjetlari

**Dunyo → Vidjet qo‘shish** orqali Instagram statistikasi, ochiq RSS, JSON, ochiq sahifa elementi yoki sayt havolasini qo‘shing. HTML sahifasidagi qiymat uchun `h1`, `#total` yoki `.price` kabi elementni ko‘rsating. Ma’lumot vidjetlari ochiq Dunyo sahifasida belgilangan intervalda yangilanadi. Agentga ham shu sozlamalarni topshirishingiz mumkin.

Ochiq veb-panel ichki ko‘rinishga ruxsat bersa, uni vidjetda ko‘ring. Shaxsiy CRM yoki login talab qiladigan panelni **Brauzerda ochish** orqali ochib, provayderning o‘zida kiring. Uchinchi tomon sahifasidagi autentifikatsiya orqali yopiq raqamlarni avtomatik o‘qish uchun o‘sha xizmat bilan maxsus ulanish kerak.

## Dars uchun bitta amaliy topshiriq

1. Xotira bo‘limiga uch vazifali sinov rejasini qo‘shing. Windows’da Notepad yoki Mac’da TextEdit’ning bo‘sh oynasini oching.
2. Ilovani sozlashda ekranni ko‘rishga ruxsat bering. Suhbatni boshlab, “Qaysi dasturlar ochiq? Matn yozadigan oynani ko‘rsat” deb so‘rang.
3. Seansni yakunlang, sozlashda kursor va klaviaturaga ruxsat bering hamda yangi suhbatni boshlang. “Sinov rejamni xotiradan top, muharrir oynasiga o‘t, uchta vazifani yoz va ekranda nima chiqqanini o‘qib ber” deb ayting.
4. O‘quvchi muharrirdagi matnni asl reja bilan solishtiradi. Keyin mikrofonni o‘chiradi, seansni tugatadi va ekran ulashish to‘xtaganini tekshiradi.

## O‘rganilgan repolar

| Manba | Ko‘rib chiqilgan mexanizm | Yordamchidagi yechim |
|---|---|---|
| FatihMakes/Mark-LVII, `752ff61` | `core/screenview.py`, `core/screenact.py`, `core/tasks/`, HUD va ovoz provayderlari | Kursor harakatini yangi ekran kadri bilan bog‘lash, maslahat va boshqaruv rejimlari, Hermes jadvalida fon ishi va takrorlash. |
| EricTechPro ovozli yordamchisi, `af7465f` | `sidecar/livecall.mjs`, `pointing.mjs`, `tools.mjs`, Windows va macOS hands modullari | Ovoz, subtitr va amallar bir seansda; gapni bo‘lish; ekranda nuqtani izohlash; ixcham oyna; bilim omboridan foydalanish. |

Yangi modullar ushbu repo uchun mustaqil yozildi. Yordamchi Windows UI Automation yoki macOS Accessibility orqali faol oynadagi nomlangan elementlarni o‘qiydi va tanlangan tugmani qayta tekshirib bosadi. Maslahat rejimida suhbatga kerakli joy belgilangan ekran tasvirini chiqaradi. Butun ekran ustiga erkin chizish, uyg‘otuvchi so‘z, mahalliy offline ovoz modeli, bir nechta monitor tanlash va o‘tkazilgan amalni umumiy bekor qilish donor loyihalaridagi alohida imkoniyatlardir.

[Mark-LVII manba kodi](https://github.com/FatihMakes/Mark-LVII/tree/752ff618a4e6a4bf2e675866b993071d739cfce2) · [EricTechPro GitHub profili](https://github.com/EricTechPro) · [Gemini Live ovoz va video](https://ai.google.dev/gemini-api/docs/live-guide) · [Bir seanslik token](https://ai.google.dev/gemini-api/docs/ephemeral-tokens)

## Paket yig‘ish va tekshirish

`python scripts/build_desktop.py` macOS app arxivini, Windows’da esa qo‘shimcha ravishda .NET launcher bilan Windows arxivini yig‘adi. Manba kodidan ishga tushirish uchun `uv run --python 3.11 --frozen --extra calls --extra desktop a01 desktop`. Backend testlari uchun `uv run --python 3.11 --frozen --extra calls --extra dev pytest -q`. Windows paketini izolyatsiyalangan profil bilan `python scripts/verify-desktop-package.py` tekshiradi; sinov oynasi oldinda turishi kerak.
