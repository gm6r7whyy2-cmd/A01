<div align="center">
  <img src="src/hermes_personal_agent/desktop/phone-icon-512.png" width="112" height="112" alt="AgentOS logotipi">
  <h1>AgentOS</h1>
  <p><a href="https://github.com/xamidjonovk/AgentOS/actions/workflows/ci.yml"><img src="https://github.com/xamidjonovk/AgentOS/actions/workflows/ci.yml/badge.svg" alt="Platforma sinovlari"></a></p>
  <p><strong>Kompyuteringizda ishlaydigan shaxsiy AI yordamchi.</strong></p>
  <p>Suhbat, ovoz, Telegram, xotira va telefoningizdagi boshqaruv — o‘zbek tilida.</p>
  <p><a href="#ornatish">O‘rnatish</a> · <a href="#telefonni-ulash">Telefonni ulash</a> · <a href="docs/architecture.md">Arxitektura</a> · <a href="https://github.com/xamidjonovk/AgentOS/releases">Relizlar</a></p>
</div>

## Nimalar qila oladi?

- **Agent** — Jarvis bilan yozishing yoki gaplashing, loyihalar va subagentlarga topshiriq bering.
- **Xotira** — hujjatlar va qaydlarni qo‘shing, topilgan ma’lumot manbasini tekshiring.
- **Telegram** — yordamchi akkauntidan chat, xabar, eslatma va ovozli qo‘ng‘iroqlarni boshqaring.
- **Dunyo** — yangiliklar va ommaviy efirlarni manbasi bilan ko‘ring.
- **Telefon** — QR bilan kompyuterga bog‘laning va AgentOS’ni bosh ekranga o‘rnating.

<a id="ornatish"></a>

## O‘rnatish

| Qurilma | Qayerdan boshlash kerak |
| --- | --- |
| **Windows 10/11 x64** | [AgentOS-Setup.exe](https://github.com/xamidjonovk/AgentOS/releases/latest/download/AgentOS-Setup.exe) faylini ishga tushiring. Keyin **Start → AgentOS**. [Portativ ZIP](https://github.com/xamidjonovk/AgentOS/releases/latest/download/AgentOS-Windows.zip) ham mavjud. |
| **macOS** | [AgentOS-macOS.zip](https://github.com/xamidjonovk/AgentOS/releases/latest/download/AgentOS-macOS.zip) faylini oching va **AgentOS.app**’ni Applications papkasiga ko‘chiring. Telegram qo‘ng‘iroqlari uchun macOS 14+ va Apple Silicon kerak. |
| **Linux x86‑64** | [AgentOS-source.zip](https://github.com/xamidjonovk/AgentOS/releases/latest/download/AgentOS-source.zip) faylini oching. Ajratilgan papkada terminal ochib, `bash scripts/install.sh` ni ishga tushiring. AgentOS brauzerda ochiladi. |
| **Android va iPhone** | Kompyuterdagi AgentOS’ni o‘rnating va [telefonni QR bilan ulang](#telefonni-ulash). |

Birinchi ishga tushirishda internet kerak. O‘rnatuvchi Python va loyiha kutubxonalarini tayyorlaydi. Dastlab **Hisoblarni ulash** bo‘limida AI hisobingizni tanlang va sinov javobini oling. Telegram va jonli ovozni kerak bo‘lganda ulang. Mahalliy bilimlar va ayrim panel funksiyalari hisob ulanmasdan ham ochiladi.

Reliz sahifasida fayllarni tekshirish uchun **SHA256SUMS.txt** bor. Windows va macOS paketlari kod imzosisiz tarqatiladi. Brauzer varianti, platforma talablari va yangilash bo‘yicha [o‘rnatish qo‘llanmasi](docs/install.md) bor.

## Telefonni ulash

1. Kompyuterda **Agent → Ulanishlar → Android va iPhone → QR kod yaratish** ni tanlang.
2. Kamera bilan QR kodni skanerlang. Android’da Chrome, iPhone’da Safari orqali oching.
3. AgentOS’da **Bosh ekranga qo‘shish** ni bosing. iPhone’da Safari menyusidagi **Ulashish → Bosh ekranga qo‘shish** ni tanlang.
4. O‘rnatilgan ilova qaytadan ulashni so‘rasa, kompyuterda yangi QR havolasini nusxalang va telefondagi **QR havolasi** maydoniga kiriting.

Telefon orqali **Suhbat**, **Xotira** va **Yangiliklar** ishlaydi. Kompyuter va telefon ulanishi faol bo‘lishi kerak. Vaqtinchalik HTTPS manzili o‘zgarsa, yangi QR kod va yangi bosh ekran belgisi kerak bo‘lishi mumkin. [Telefon ulanishi va HTTPS sozlamalari](docs/install.md#telefon-va-https)

<details>
<summary>Telefon interfeysini ko‘rish</summary>

<img src="docs/agentos-mobile.png" width="350" alt="AgentOS telefon interfeysi va suhbat namunasi">
</details>

## Telegram va maxfiylik

Telegram matni va ovozli qo‘ng‘iroqlar uchun yordamchiga alohida inson akkauntini ulang. **Boshqa egani ulash** orqali buyruq beradigan asosiy akkauntni tanlang. Bir Telegram akkaunti uchun bir vaqtning o‘zida bitta xizmatni ishga tushiring. Jonli Telegram ovozi uchun Gemini kaliti kerak.

Profil, sessiyalar, kalitlar va bilimlar sizning AgentOS ma’lumot papkangizda saqlanadi. AI va ovoz so‘rovlari tanlangan provayderga yuboriladi. Vaqtinchalik telefon ulanishi HTTPS relay xizmatidan foydalanadi. [Xavfsizlik siyosati](SECURITY.md) · [Ma’lumot oqimi](docs/architecture.md)

## Ishlab chiqish

```sh
uv sync --frozen --extra dev --extra calls --extra desktop
uv run --no-sync pytest -q
uv run --no-sync python scripts/privacy_scan.py --history
```

[Arxitektura](docs/architecture.md) · [Ish stoli qo‘llanmasi](docs/jonli-desktop.md) · [Xato haqida xabar berish](https://github.com/xamidjonovk/AgentOS/issues/new)

**Muallif · Komiljon Xamidjonov**

[MIT litsenziyasi](LICENSE)
