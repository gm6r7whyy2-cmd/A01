# A01 ommaviy xizmatini boshqarish

Desktop relizlari GitHub Releases’da tarqatiladi. Instagram Login uchun alohida, bir jarayonli HTTPS xizmati ishlaydi. Har foydalanuvchining A01 xotirasi, Telegram sessiyasi va Instagram ulanishi o‘z kompyuterida saqlanadi.

## Meta ilovasi

1. A01 egasi [Meta Apps](https://developers.facebook.com/apps/) sahifasida **Manage messaging & content on Instagram** use case’iga ega, biznes portfolioga qarashli ilova yaratadi.
2. **API setup with Unified login** uchun konfiguratsiya yaratiladi. A01 konfiguratsiyasi bitta Instagram hisobini va profil, nashr, izoh, tahlil hamda `instagram_manage_messages` ruxsatini so‘raydi. Mavjud hisoblar DM ruxsatini berish uchun A01 orqali qayta ulanadi. Serverga `META_APP_ID`, `META_INSTAGRAM_CONFIG_ID`, `META_APP_SECRET` va `A01_PUBLIC_ORIGIN` kiritiladi.
3. Redirect URL sifatida `https://connect.a01.uz/instagram/callback` kiritiladi. Privacy Policy URL va Data Deletion Instructions maydonlari uchun [A01 ma’lumotlar sahifasi](https://a01.uz/instagram-privacy.html) ishlatiladi.
4. Instagram Tester roli taklifini professional Instagram hisobidan qabul qiling. Kirish, postlar, izohlar, nashr va tahlilni sinang. Ommaviy ulanish uchun Meta App Review orqali Advanced Access va Live rejimi kerak.
5. A01 → Sozlamalar → Ulanishlar → Instagram → **Instagram orqali kirish** bosiladi. Meta oynasida portfolio va bitta Creator yoki Business profili tanlanadi. A01 ulangan profil nomini ko‘rsatadi. Token muddati tugasa, foydalanuvchi qayta ulanadi.

[Meta Unified Login hujjati](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-unified-login/get-started)

Oldingi Meta ilovalari uchun Instagram Login `INSTAGRAM_APP_ID` va `INSTAGRAM_APP_SECRET` bilan ishlaydi. Unified Login’da Meta tokeni va biznes ID serverning yopiq diskida saqlanadi. Desktop faqat A01 seans kalitini oladi.

## VPS

`compose.public.yml` faqat ommaviy ulanish xizmatini ishga tushiradi. U localhost orqali port 20003 da tinglaydi. HTTPS reverse proxy shu portga yo‘naltiriladi. Proxy jurnalida callback query parametrlarini yozishni o‘chiring. Bir martalik kirish so‘rovlari operativ xotirada besh daqiqagacha amal qiladi. Token almashish chiptasi bir daqiqa amal qiladi. Xizmat qayta ishga tushsa, foydalanuvchi kirishni takrorlaydi.

`GET /health` javobidagi `ok` xizmat ishlashini, `unified_login` esa Unified Login sozlamalari kiritilganini bildiradi. Meta ruxsatlari tasdiqlanganini alohida professional hisob bilan tekshiring.

Ega A01 agenti yoki Telegram orqali tasdiqlagan foto, Reel, karusel va Story nashrlari VPS jadvaliga yoziladi. Server Meta konteynerini nashrdan oldin tayyorlaydi va belgilangan vaqtda nashrga yuboradi. Media uchun Meta yuklab ola biladigan HTTPS havola kerak. Natijani Instagram jadvalidan tekshiring. Nashrga yuborilgach aloqa uzilsa, server Meta konteyner holatini tekshiradi. Jadval oxirgi Unified Login seansi uzilganda o‘chadi.

## Reliz

Versiyani `pyproject.toml` va `src/personal_agent/__init__.py` da bir xil oshiring, ildizda `uv lock` bajaring. Teg nomi `vX.Y.Z`. CI platforma sinovlari va paket tekshiruvlaridan keyin GitHub relizini yaratadi. Eski reliz fayllarini almashtirish o‘rniga tuzatilgan versiya uchun yangi teg chiqaring.

O‘rnatilgan Windows va yozish huquqi bor macOS ilovasi ishga tushganda va har olti soatda yangi barqaror relizni tekshiradi. Yangilash tugmasi rasmiy paketni yuklaydi, hajmi va GitHub qaytargan SHA-256 qiymatini tekshiradi, so‘ng ilovani qayta ochadi. Windows SmartScreen yoki macOS Gatekeeper tizim siyosatiga qarab tekshiruv ko‘rsatishi mumkin. 0.12.20 va oldingi versiyalarda yangilagich yo‘q; ular uchun 0.12.21 yoki yangiroq paket bir marta o‘rnatiladi.

## Xabarlar, reklama va ilova statistikasi

`A01_ADMIN_TOKEN` serverning maxfiy muhit sozlamasida kamida 32 belgili tasodifiy kalit bo‘lishi kerak. [A01 boshqaruv paneli](https://connect.a01.uz/admin) orqali xabar yoki reklama matnini, ko‘rinish davrini, tizim va versiya chegaralarini boshqaring. Desktop xabarlarni ishga tushganda va har besh daqiqada tekshiradi.

**Sozlamalar → Ilova statistikasi** orqali rozilik bergan qurilmalardan tasodifiy ID, tizim va A01 versiyasi yuboriladi. Panel oxirgi 24 soat, 30 kun va 120 kundagi qurilmalar sonini hamda versiyalar kesimini ko‘rsatadi. Rozilik bekor qilinganda shu qurilmaning yozuvi o‘chiriladi. 120 kun davomida ulanmagan yozuvlar panel statistikasi yuklanganda tozalanadi.

### Avvalgi desktop versiyalari

Kampaniyani repo tahrirlash huquqi bor administrator [desktop-campaign.json](../site/desktop-campaign.json) orqali boshqaradi. GitHub Pages o‘zgarishni e’lon qiladi. Yoqilgan kampaniyada quyidagi shakldagi ma’lumotlar bo‘ladi.

```json
{"enabled":true,"id":"december-event","text":"Tadbirga yozilish ochildi.","url":"https://a01.uz/","starts_at":"2026-12-08T00:00:00+05:00","ends_at":"2026-12-15T00:00:00+05:00"}
```

O‘chirish uchun `{"enabled":false}` saqlanadi. Desktop kampaniyani ishga tushganda va har olti soatda tekshiradi. Tugash vaqtida banner yashiriladi. Foydalanuvchi yopgan kampaniya ID’si shu kompyuterda eslab qolinadi.
