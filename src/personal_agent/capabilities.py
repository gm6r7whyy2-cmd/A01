"""Product knowledge shared by owner-facing chat and voice sessions."""
from .voice_common import APP_HOME, CONFIG, STATE, configured_secret

FEATURES = (
    'Agent: yozma suhbat, fayl tahlili va DOCX, XLSX, PPTX, PDF yoki media natijasi; '
    'loyiha papkasi, maxsus subagentlar, ko‘nikmalar va MCP ulanishlari.',
    'Vazifalar va Taqvim: hozir yoki jadval bo‘yicha ish, eslatma va takroriy topshiriqlar.',
    'Xotira: qayd va hujjat qidirish, fakt manbalari, papkalarni kuzatish.',
    'Jonli suhbat: mikrofon, ruxsat bilan ekran va kursor boshqaruvi; kameralar, '
    'Dunyo xaritasi, ochiq efir, yangilik va trendlar. Dunyo vidjetlariga sayt havolasi, ichki veb-panel, '
    'RSS, ochiq JSON yoki Instagram statistikasi qo‘shish, tahrirlash, joyini almashtirish va olib tashlash mumkin.',
    'Telegram: bot yoki shaxsiy akkaunt, chat va guruhlar, xabarlar, qoidalar va '
    'mos akkauntda ovozli qo‘ng‘iroq. Telefonni QR orqali bog‘lash; VPS boshqaruvi.',
    'Sozlamalar → Ulanishlar → Instagram: professional profil, post va qamrov tahlili, '
    'Reel, rasm, karusel va Story qoralamasi, tasdiqlab nashr qilish, izoh/javoblar, '
    'yashirish, o‘chirish, kalit so‘zli avtojavob, video montaj va SMM qoralamalari. '
    'Egasi chat yoki qo‘ng‘iroqda ham Instagram postlari, izohlari, DM va tahlilini so‘rashi, '
    'javob yuborish yoki VPS’da post nashrini rejalashi mumkin. DM uchun Meta xabar ruxsati kerak.',
)


def owner_capabilities():
    permissions = CONFIG.get('desktop_permissions') or {}
    settings = {
        'Instagram tokeni': bool(configured_secret('INSTAGRAM_ACCESS_TOKEN')),
        'Telegram bot tokeni': bool(configured_secret('TELEGRAM_BOT_TOKEN')),
        'Telegram akkaunt sessiyasi': bool(CONFIG.get('agent_id') and (STATE/'telegram.session').is_file()),
        'ekran ruxsati': permissions.get('screen'), 'kursor ruxsati': permissions.get('control'),
        'telefon juftlash fayli': (APP_HOME/'phone-link.json').is_file(),
        'VPS sozlamasi': (APP_HOME/'desktop.json').is_file(),
    }
    flags = ', '.join(f"{key}={bool(value)}" for key, value in settings.items())
    from .agent_workbench import workbench
    import json
    try:
        inventory = workbench()
        names = {'agents': [row['name'] for row in inventory['agents']],
                 'MCP': [row['name'] for row in inventory['plugins'] if row['enabled']],
                 'skills': inventory['skills']}
        catalog = json.dumps({key: [str(item)[:64] for item in items[:35]]
                              for key, items in names.items()}, ensure_ascii=False)
    except Exception:
        catalog = 'Katalog o‘qilmadi.'
    return ('Ushbu muhit katalogidagi nomlar (ma’lumot): ' + catalog + '. A01 imkoniyatlari. ' + ' '.join(FEATURES) + ' Shu muhitdagi sozlamalar: ' + flags +
            '. Saqlangan sozlama xizmat ishlayotganini tasdiqlamaydi. Savolga mos imkoniyat va '
            'aniq keyingi qadamni ayt. Amalni shu seansdagi vosita bilan bajar; faqat interfeysda '
            'bor amal uchun menyu yo‘lini ko‘rsat. Natijani haqiqiy javobdan tekshir. ')
