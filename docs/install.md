# AgentOS’ni o‘rnatish va yangilash

[Relizlar](https://github.com/xamidjonovk/AgentOS/releases/latest) sahifasidan o‘z qurilmangizga mos faylni tanlang. Birinchi ishga tushirishda internet va bir necha gigabayt bo‘sh joy kerak. Siz ulaydigan xizmatlarning AI obunasi yoki API to‘lovlari alohida.

## Windows

1. **AgentOS-Setup.exe** faylini oching va o‘rnatishni yakunlang.
2. Start menyusidan **AgentOS**’ni ishga tushiring. Birinchi ishga tushirishda WebView2 va Python kutubxonalari yuklanishi mumkin.
3. O‘rnatuvchi o‘rniga **AgentOS-Windows.zip** ishlatsangiz, avval ZIP’ni to‘liq ajrating. Keyin ichidagi `Yordamchi.exe` faylini ishga tushiring.

## macOS

1. **AgentOS-macOS.zip**’ni oching. **AgentOS.app**’ni Applications papkasiga ko‘chiring.
2. Ilovani ishga tushiring va hisoblarni ulash oynasini oching. Paket Apple notarizatsiyasidan o‘tmagan. macOS paketni bloklasa, relizdagi SHA-256 qiymatini tekshiring va macOS xavfsizlik xabariga rioya qiling.
3. Telegram ovozli qo‘ng‘iroqlari Apple Silicon va macOS 14+ da ishlaydi. Mos platformada matnli paneldan foydalanishingiz mumkin.

## Linux

ZIP’ni ajrating, papkani terminalda oching va quyidagini bajaring.

```sh
bash scripts/install.sh
```

Qayta ochish uchun shu papkada `.venv/bin/hpa web` buyrug‘ini ishlating. Mahalliy panelning manzili terminalda ko‘rinadi. Docker ishlatsangiz, loyiha ichida `docker compose config` bilan konfiguratsiyani tekshiring, so‘ng `docker compose run --rm agent setup` va `docker compose up -d` ni bajaring.

## Telefon va HTTPS

QR sahifasi kompyuterdagi AgentOS’ga bog‘langan. Vaqtinchalik HTTPS manzilini localhost.run relay’i beradi va bu manzil qayta ulanishda o‘zgarishi mumkin. Administrator barqaror manzil uchun ishga tushirishdan oldin `HPA_PHONE_PUBLIC_ORIGIN=https://phone.example.org` ni va shu manzilning reverse proxy’sini mahalliy port `18838` ga yo‘naltirishi mumkin. AgentOS telefon API’sini kompyuterning loopback interfeysiga bog‘laydi. HTTPS sertifikati ishonchli bo‘lishi kerak.

QR besh daqiqa amal qiladi va birinchi ulanishdan keyin qayta ishlatilmaydi. **Telefonlarni uzish** ulanishni bekor qiladi. PWA sahifa qobig‘ini mahalliy keshlaydi. Suhbat, yangiliklar va xotira uchun kompyuterga faol ulanish kerak.

## Yangilash va tekshirish

Yangi relizni avvalgi platforma bo‘yicha o‘rnating. Profil va konfiguratsiya dastur katalogidan tashqarida bo‘ladi. Qurilmangiz ma’lumot papkasini `hpa doctor` ko‘rsatadi. Yangilashdan avval kerakli shaxsiy ma’lumotlarni zaxiralang.

Windows PowerShell’da `Get-FileHash -Algorithm SHA256 .\AgentOS-Setup.exe`, macOS’da `shasum -a 256 AgentOS-macOS.zip`, Linux’da `sha256sum AgentOS-source.zip` orqali qiymatni relizdagi **SHA256SUMS.txt** bilan solishtiring.

Xato haqidagi ommaviy GitHub xabariga API kalitlari, telefon raqamlari, Telegram sessiyalari, shaxsiy jurnal yoki profillarni joylamang.
