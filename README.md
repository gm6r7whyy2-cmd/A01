<div align="center">
  <img src="site/assets/a01-wordmark.png" width="156" alt="A01 logotipi">
  <h1>A01</h1>
  <p><a href="https://github.com/xamidjonovk/A01/actions/workflows/ci.yml"><img src="https://github.com/xamidjonovk/A01/actions/workflows/ci.yml/badge.svg" alt="Platforma sinovlari"></a></p>
  <p><strong>Kompyuteringizda ishlaydigan shaxsiy AI yordamchi.</strong></p>
  <p>Suhbat, ovoz, Telegram, xotira va telefoningizdagi boshqaruv — o‘zbek tilida.</p>
  <p><a href="https://a01.uz/">A01 sayti</a> · <a href="#ornatish">O‘rnatish</a> · <a href="#telefonni-ulash">Telefonni ulash</a> · <a href="docs/architecture.md">Arxitektura</a> · <a href="https://github.com/xamidjonovk/A01/releases">Relizlar</a></p>
</div>

## Nimalar qila oladi?

- **Agent** — Jarvis bilan yozishing yoki gaplashing, loyihalar va subagentlarga topshiriq bering.
- **Xotira** — hujjatlar va qaydlarni qo‘shing, topilgan ma’lumot manbasini tekshiring.
- **Ofis fayllari** — DOCX, PPTX, XLSX, PDF, JPEG, MP3 va MP4 fayllarini suhbatga biriktiring. Jarvis mazmunini tahlil qiladi va tahrirlangan yoki yangi faylni javobga qo‘shadi.
- **Telegram** — yordamchi akkauntidan chat, xabar, eslatma va ovozli qo‘ng‘iroqlarni boshqaring.
- **Dunyo** — yangiliklar va ommaviy efirlarni manbasi bilan ko‘ring.
- **Telefon** — QR bilan kompyuterga bog‘laning va A01’ni bosh ekranga o‘rnating.

<a id="ornatish"></a>

## O‘rnatish

| Qurilma | Qayerdan boshlash kerak |
| --- | --- |
| **Windows 10/11 x64** | [A01-Setup.exe](https://github.com/xamidjonovk/A01/releases/latest/download/A01-Setup.exe) faylini ishga tushiring. Keyin **Start → A01**. [Portativ ZIP](https://github.com/xamidjonovk/A01/releases/latest/download/A01-Windows.zip) ham mavjud. |
| **macOS** | [A01-macOS.dmg](https://github.com/xamidjonovk/A01/releases/latest/download/A01-macOS.dmg) faylini oching va **A01.app**’ni **Applications** belgisi ustiga sudrang. Telegram qo‘ng‘iroqlari uchun macOS 14+ va Apple Silicon kerak. |
| **Linux x86‑64** | [A01-source.zip](https://github.com/xamidjonovk/A01/releases/latest/download/A01-source.zip) faylini oching. Ajratilgan papkada terminal ochib, `bash scripts/install.sh` ni ishga tushiring. A01 brauzerda ochiladi. |
| **Android va iPhone** | Kompyuterdagi A01’ni o‘rnating va [telefonni QR bilan ulang](#telefonni-ulash). |

Birinchi ishga tushirishda internet kerak. O‘rnatuvchi Python va loyiha kutubxonalarini tayyorlaydi. Dastlab **Hisoblarni ulash** bo‘limida AI hisobingizni tanlang va sinov javobini oling. Telegram va jonli ovozni kerak bo‘lganda ulang. Mahalliy bilimlar va ayrim panel funksiyalari hisob ulanmasdan ham ochiladi.

Reliz sahifasida fayllarni tekshirish uchun **SHA256SUMS.txt** bor. Windows va macOS paketlari kod imzosisiz tarqatiladi. Brauzer varianti, platforma talablari va yangilash bo‘yicha [o‘rnatish qo‘llanmasi](docs/install.md) bor.

## Telefonni ulash

1. Kompyuterda **Agent → Ulanishlar → Android va iPhone → QR kod yaratish** ni tanlang.
2. Kamera bilan QR kodni skanerlang. Android’da Chrome, iPhone’da Safari orqali oching.
3. A01’da **Bosh ekranga qo‘shish** ni bosing. iPhone’da Safari menyusidagi **Ulashish → Bosh ekranga qo‘shish** ni tanlang.
4. O‘rnatilgan ilova qaytadan ulashni so‘rasa, kompyuterda yangi QR havolasini nusxalang va telefondagi **QR havolasi** maydoniga kiriting.

Telefon orqali **Suhbat**, **Xotira** va **Yangiliklar** ishlaydi. Kompyuter va telefon ulanishi faol bo‘lishi kerak. Vaqtinchalik HTTPS manzili o‘zgarsa, yangi QR kod va yangi bosh ekran belgisi kerak bo‘lishi mumkin. [Telefon ulanishi va HTTPS sozlamalari](docs/install.md#telefon-va-https)

<details>
<summary>Telefon interfeysini ko‘rish</summary>

<img src="docs/a01-mobile.png" width="350" alt="A01 telefon interfeysi va suhbat namunasi">
</details>

## Telegram va maxfiylik

Telegram matni va ovozli qo‘ng‘iroqlar uchun yordamchiga alohida inson akkauntini ulang. **Boshqa egani ulash** orqali buyruq beradigan asosiy akkauntni tanlang. Bir Telegram akkaunti uchun bir vaqtning o‘zida bitta xizmatni ishga tushiring. Jonli Telegram ovozi uchun Gemini kaliti kerak.

Guruhdagi ovozli xabar, dumaloq video, oddiy video yoki hujjatga `/yordamchi Mazmunini tahlil qil va qarorlarni Word faylga chiqar` deb javob bering. Natija egasiga shaxsiy xabarda keladi. Chat tarixi va oldingi media uchun guruhga a’zo Telegram akkauntidan foydalaning. Bot qabul qilgan xabarlar bilan ishlaydi va 20 MB gacha fayl yuklaydi. Rasm va video tahlili, ovozni transkripsiya qilish, skanerlangan PDF’ni o‘qish va ovoz yaratish Gemini ulanishidan foydalanadi.

Ofis vositalari, FFmpeg, yt-dlp va HyperFrames standart o‘rnatishga kiradi. HyperFrames mahalliy render uchun kerak bo‘lsa Chromium’ni yuklaydi. YouTube va ijtimoiy tarmoq tahlili uchun **Agent → Connectorlar va MCP → vidIQ** orqali hisobingizga kiring. Terminalda `a01 office tools` tayyor kutubxonalarni ko‘rsatadi.

Profil, sessiyalar, kalitlar va bilimlar sizning A01 ma’lumot papkangizda saqlanadi. AI va ovoz so‘rovlari tanlangan provayderga yuboriladi. Vaqtinchalik telefon ulanishi HTTPS relay xizmatidan foydalanadi. [Xavfsizlik siyosati](SECURITY.md) · [Ma’lumot oqimi](docs/architecture.md)

## Ishlab chiqish

```sh
uv sync --frozen --extra dev --extra calls --extra desktop
uv run --no-sync pytest -q
uv run --no-sync python scripts/privacy_scan.py --history
```

[Arxitektura](docs/architecture.md) · [Ish stoli qo‘llanmasi](docs/jonli-desktop.md) · [Xato haqida xabar berish](https://github.com/xamidjonovk/A01/issues/new)

**Muallif · Komiljon Xamidjonov**

[MIT litsenziyasi](LICENSE)
