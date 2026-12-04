# A01’ni o‘rnatish va yangilash

[Relizlar](https://github.com/xamidjonovk/A01/releases/latest) sahifasidan o‘z qurilmangizga mos faylni tanlang. Birinchi ishga tushirishda internet va bir necha gigabayt bo‘sh joy kerak. Siz ulaydigan xizmatlarning AI obunasi yoki API to‘lovlari alohida.

## Windows

1. **A01-Setup.exe** faylini oching va o‘rnatishni yakunlang.
2. Start menyusidan **A01**’ni ishga tushiring. Birinchi ishga tushirishda WebView2 va Python kutubxonalari yuklanishi mumkin.
3. O‘rnatuvchi o‘rniga **A01-Windows.zip** ishlatsangiz, avval ZIP’ni to‘liq ajrating. Keyin ichidagi `A01.exe` faylini ishga tushiring.

## macOS

1. **A01-macOS.dmg**’ni oching. **A01.app**’ni oynadagi **Applications** belgisi ustiga sudrang.
2. Applications’dan A01’ni oching. Birinchi ochilishda kerakli kutubxonalar yuklanadi. Paket Apple notarizatsiyasidan o‘tmagan. macOS paketni bloklasa, relizdagi SHA-256 qiymatini tekshiring va macOS xavfsizlik xabariga rioya qiling.
3. Telegram ovozli qo‘ng‘iroqlari Apple Silicon va macOS 14+ da ishlaydi.

## Birinchi sozlash

Windows va macOS’da **Sozlashni boshlash** tugmasini bosing. A01 Hermes’ni tayyorlayotganda boshqa ulanishlarni sozlash mumkin. **ChatGPT’ga kirish** tugmasini bosib, brauzerda hisobingizga kiring. A01 javobni avtomatik tekshiradi. Claude Max bilan qo‘shimcha kredit, Claude API yoki OpenRouter’dan ham foydalanishingiz mumkin.

Hermes tayyorlashda xato chiqsa, oynaning pastidagi **Qayta urinib ko‘rish** tugmasini bosing. Hisob ulanganidan keyin javob kelmasa, **AI javobini sinash** tugmasidan foydalaning yoki boshqa modelni tanlang. Ovoz va Telegram ulanishlarini istalgan payt yakunlash mumkin.

**AI hisobi** bo‘limida ulangan ChatGPT yoki Claude obunasining standart modelini ro‘yxatdan tanlang va **Modelni saqlash** tugmasini bosing. A01 saqlashdan oldin yangi modelni shu hisobda sinaydi.

**Ovoz va Telegram** bosqichida **Ovoz** bo‘limini oching. OpenRouter kalitini saqlab, jonli suhbat modeli, ovozni matnga aylantirish (STT), matnni ovozga aylantirish (TTS) va gapiruvchi ovozni tanlang. Shu tanlovlarni ovozli chatlarda ishlatish uchun **Chat ovozi** bo‘limidan OpenRouter’ni tanlang. Gemini Live uchun Google AI Studio, OpenAI Realtime uchun OpenAI Platform kaliti kerak.

Telegram orqali xabar va fayl yuborish uchun akkaunt yoki botni ulang. Bu sozlamalar **Sozlamalar → Ulanishlar → Barcha ulanishlar** ichida ham mavjud.

**Hujjat va media.** A01 Python muhiti Word, PowerPoint, Excel va PDF bilan ishlash kutubxonalarini o‘rnatadi. HyperFrames video vositasi birinchi foydalanishda tayyorlanadi.

## Linux

ZIP’ni ajrating, papkani terminalda oching va quyidagini bajaring.

```sh
bash scripts/install.sh
```

Qayta ochish uchun shu papkada `.venv/bin/a01 web` buyrug‘ini ishlating. Mahalliy panelning manzili terminalda ko‘rinadi. Docker ishlatsangiz, loyiha ichida `docker compose config` bilan konfiguratsiyani tekshiring, so‘ng `docker compose run --rm agent setup` va `docker compose up -d` ni bajaring.

## Telefon va HTTPS

QR sahifasi kompyuterdagi A01’ga bog‘langan. Vaqtinchalik HTTPS manzilini localhost.run relay’i beradi va bu manzil qayta ulanishda o‘zgarishi mumkin. Administrator barqaror manzil uchun ishga tushirishdan oldin `HPA_PHONE_PUBLIC_ORIGIN=https://phone.example.org` ni va shu manzilning reverse proxy’sini mahalliy port `18838` ga yo‘naltirishi mumkin. A01 telefon API’sini kompyuterning loopback interfeysiga bog‘laydi. HTTPS sertifikati ishonchli bo‘lishi kerak.

QR besh daqiqa amal qiladi va birinchi ulanishdan keyin qayta ishlatilmaydi. **Telefonlarni uzish** ulanishni bekor qiladi. PWA sahifa qobig‘ini mahalliy keshlaydi. Suhbat, yangiliklar va xotira uchun kompyuterga faol ulanish kerak.

## Yangilash va tekshirish

Yangi relizni avvalgi platforma bo‘yicha o‘rnating. Profil va konfiguratsiya dastur katalogidan tashqarida bo‘ladi. Qurilmangiz ma’lumot papkasini `a01 doctor` ko‘rsatadi. Yangilashdan avval kerakli shaxsiy ma’lumotlarni zaxiralang.

Windows PowerShell’da `Get-FileHash -Algorithm SHA256 .\A01-Setup.exe`, macOS’da `shasum -a 256 A01-macOS.dmg`, Linux’da `sha256sum A01-source.zip` orqali qiymatni relizdagi **SHA256SUMS.txt** bilan solishtiring.

Xato haqidagi ommaviy GitHub xabariga API kalitlari, telefon raqamlari, Telegram sessiyalari, shaxsiy jurnal yoki profillarni joylamang.


## Ochiq sayt va domen

Landing sahifasi GitHub Pages’da, manba kodi esa loyiha ichidagi site papkasida. Asosiy branchga sayt o‘zgarishi yuborilganda faqat shu papka nashr qilinadi. Joriy manzil https://xamidjonovk.github.io/A01/ . A01.uz bilan ishlash bosqichida domen egaligini GitHub’da tasdiqlash, GitHub Pages sozlamasiga maxsus domen kiritish va registratordagi DNS yozuvlarini moslash kerak.

A01 yangi Python importi personal_agent va yangi a01 terminal buyrug‘i bilan ishlaydi. Mavjud ma’lumot papkasi, hpa terminal taxallusi va platforma identifikatorlari yangilanishlar bilan moslik uchun saqlanadi.
