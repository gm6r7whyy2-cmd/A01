# A01 ommaviy xizmatini boshqarish

Desktop relizlari GitHub Releases’da tarqatiladi. Instagram Login uchun alohida, bir jarayonli HTTPS xizmati ishlaydi. Har foydalanuvchining A01 xotirasi, Telegram sessiyasi va Instagram ulanishi o‘z kompyuterida saqlanadi.

## Meta ilovasi

1. A01 egasi [Meta Apps](https://developers.facebook.com/apps/) sahifasida ilova yaratadi va Instagram API with Instagram Login mahsulotini qo‘shadi.
2. Instagram → API setup with Instagram Login → Business login settings ichida Instagram App ID va Instagram App Secret olinadi. Serverga `INSTAGRAM_APP_ID`, `INSTAGRAM_APP_SECRET` va `A01_PUBLIC_ORIGIN` kiritiladi. Secret faqat serverdagi maxfiy sozlamada saqlanadi.
3. Valid OAuth Redirect URIs maydoniga aynan `https://connect.a01.uz/instagram/callback` kiritiladi. Privacy Policy URL va Data Deletion Instructions maydonlari uchun [A01 ma’lumotlar sahifasi](https://a01.uz/instagram-privacy.html) ishlatiladi.
4. Ilova roliga ega test akkaunti bilan kirish, post ro‘yxati, izoh, javob, nashr va tahlil sinab ko‘riladi. Ilovani hammaga ochish uchun Meta talab qilgan Business Verification va App Review yakunlanadi. So‘raladigan ruxsatlar `instagram_business_basic`, `instagram_business_content_publish`, `instagram_business_manage_comments` va `instagram_business_manage_insights`.
5. Foydalanuvchi A01 → Sozlamalar → Ulanishlar → Instagram → **Instagram orqali kirish** tugmasini bosadi. Creator yoki Business akkauntida ruxsat beradi va A01’da profil nomini ko‘radi. Kirishni bekor qilish va muddati tugagan token bilan qayta ulash ham tekshiriladi.

[Meta Business Login hujjati](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login/business-login/)

## VPS

`compose.public.yml` faqat ommaviy ulanish xizmatini ishga tushiradi. U localhost orqali port 20003 da tinglaydi. HTTPS reverse proxy shu portga yo‘naltiriladi. Proxy jurnalida callback query parametrlarini yozishni o‘chiring. Bir martalik kirish so‘rovlari operativ xotirada besh daqiqagacha amal qiladi. Token almashish chiptasi bir daqiqa amal qiladi. Xizmat qayta ishga tushsa, foydalanuvchi kirishni takrorlaydi.

`GET /health` javobidagi `ok` xizmat ishlashini, `instagram_login` esa server sozlamalari kiritilganini bildiradi. Meta ruxsatlari tasdiqlanganini alohida professional hisob bilan tekshiring.

## Reliz

Versiyani `pyproject.toml` va `src/personal_agent/__init__.py` da bir xil oshiring, ildizda `uv lock` bajaring. Teg nomi `vX.Y.Z`. CI platforma sinovlari va paket tekshiruvlaridan keyin GitHub relizini yaratadi. Eski reliz fayllarini almashtirish o‘rniga tuzatilgan versiya uchun yangi teg chiqaring.

O‘rnatilgan Windows va yozish huquqi bor macOS ilovasi ishga tushganda va har olti soatda yangi barqaror relizni tekshiradi. Yangilash tugmasi rasmiy paketni yuklaydi, hajmi va GitHub qaytargan SHA-256 qiymatini tekshiradi, so‘ng ilovani qayta ochadi. Windows SmartScreen yoki macOS Gatekeeper tizim siyosatiga qarab tekshiruv ko‘rsatishi mumkin. 0.12.20 va oldingi versiyalarda yangilagich yo‘q; ular uchun 0.12.21 yoki yangiroq paket bir marta o‘rnatiladi.

## Reklama

Kampaniyani repo tahrirlash huquqi bor administrator [desktop-campaign.json](../site/desktop-campaign.json) orqali boshqaradi. GitHub Pages o‘zgarishni e’lon qiladi. Yoqilgan kampaniyada quyidagi shakldagi ma’lumotlar bo‘ladi.

```json
{"enabled":true,"id":"december-event","text":"Tadbirga yozilish ochildi.","url":"https://a01.uz/","starts_at":"2026-12-08T00:00:00+05:00","ends_at":"2026-12-15T00:00:00+05:00"}
```

O‘chirish uchun `{"enabled":false}` saqlanadi. Desktop kampaniyani ishga tushganda va har olti soatda tekshiradi. Tugash vaqtida banner yashiriladi. Foydalanuvchi yopgan kampaniya ID’si shu kompyuterda eslab qolinadi.
