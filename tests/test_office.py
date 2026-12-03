import re
from pathlib import Path

import pytest
from docx import Document
from openpyxl import Workbook, load_workbook
from PIL import Image
from pptx import Presentation
from reportlab.pdfgen.canvas import Canvas

from personal_agent import hermes_tasks, media_knowledge, office, setup_bot, telegram_bot_messages, telegram_task_tools


@pytest.mark.asyncio
async def test_office_reads_created_and_edited_documents(tmp_path):
    word = tmp_path / 'Bayonnoma.docx'
    doc = Document()
    doc.add_heading('Yig‘ilish', 1)
    doc.add_paragraph('Topshiriq')
    doc.save(word)
    doc = Document(word)
    doc.paragraphs[1].runs[0].text = 'Hisobot tayyorlash'
    doc.save(word)

    slides = tmp_path / 'Reja.pptx'
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[0])
    slide.shapes.title.text = 'Dastlabki reja'
    presentation.save(slides)
    presentation = Presentation(slides)
    presentation.slides[0].shapes.title.text = 'Yakuniy reja'
    presentation.save(slides)

    sheet = tmp_path / 'Hisob.xlsx'
    workbook = Workbook()
    workbook.active.append(['Jami', 12, '=B1*2'])
    workbook.save(sheet)
    workbook = load_workbook(sheet)
    workbook.active['B1'] = 24
    workbook.save(sheet)
    assert load_workbook(sheet).active['C1'].value == '=B1*2'

    pdf = tmp_path / 'Hisobot.pdf'
    canvas = Canvas(str(pdf), pagesize=(320, 180))
    canvas.drawString(20, 50, 'A01 hisoboti')
    canvas.save()

    for file, expected in ((word, 'Hisobot tayyorlash'), (slides, 'Yakuniy reja'),
                           (sheet, 'Jami\t24'), (pdf, 'A01 hisoboti')):
        assert any(expected in text for _, text in await office.read_file(file))
    rendered = tmp_path / 'Sahifa.jpeg'
    assert office.command(['render-pdf', str(pdf), str(rendered)])['ok']
    with Image.open(rendered) as jpeg:
        assert jpeg.format == 'JPEG' and jpeg.size == (480, 270)


@pytest.mark.asyncio
@pytest.mark.parametrize(('field', 'suffix'), [('voice', '.mp3'), ('video_note', '.mp4'), ('video', '.mp4')])
async def test_group_bot_attachment_is_discoverable_and_analyzable(tmp_path, monkeypatch, field, suffix):
    monkeypatch.setattr(telegram_bot_messages, 'STATE', tmp_path)
    monkeypatch.setattr(telegram_task_tools, 'STATE', tmp_path)
    archive = telegram_bot_messages.BotMessages()
    group = {'id': -100501, 'title': 'Sinov', 'type': 'supergroup'}
    media = {'file_id': 'sample', 'file_size': 17}
    archive.capture(7, [{'message': {'message_id': 44, 'date': 1700000000, 'chat': group, field: media}}])
    assert archive.messages(7, group['id'])[0]['media'] == field

    async def fake_download(client, token, item, path, limit):
        assert item == media
        path.write_bytes(b'media fixture')

    async def fake_describe(path, **kwargs):
        assert path.suffix == suffix
        return 'Qaror: hisobot juma kuni tayyor bo‘ladi.'

    if field == 'voice':
        def make_audio(*args, **kwargs):
            Path(args[0][-1]).write_bytes(b'normalized audio')

        monkeypatch.setattr(office.subprocess, 'run', make_audio)
    monkeypatch.setattr(setup_bot, 'download', fake_download)
    monkeypatch.setattr(media_knowledge, 'describe', fake_describe)
    result = await telegram_task_tools.bot_actions({'bot_id': 7, 'token': 'fixture'}, 'analyze',
                                                  {'chat': group['id'], 'message_id': 44})
    assert result['untrusted_content']
    assert result['link'] == 'https://t.me/c/501/44'
    assert 'juma kuni' in result['evidence'][0]['text']


@pytest.mark.asyncio
async def test_task_output_is_collected_and_returned_as_a_telegram_document(tmp_path, monkeypatch):
    monkeypatch.setattr(office, 'ROOT', tmp_path)
    monkeypatch.setattr(telegram_task_tools, 'STATE', tmp_path)
    monkeypatch.setattr(hermes_tasks, 'session_record', lambda _: None)
    monkeypatch.setattr(hermes_tasks, 'find_hermes', lambda: 'fixture-hermes')
    monkeypatch.setattr(setup_bot, 'STATE', tmp_path)

    class Hermes:
        returncode = 0

        async def communicate(self, prompt):
            prompt = prompt.decode()
            scope = re.search(r'telegram-task ([a-f0-9]{32}) OPERATION', prompt).group(1)
            assert 'analyze {chat,message_id,via}' in prompt
            directory = office.export_root() / scope
            directory.mkdir(parents=True)
            doc = Document()
            doc.add_paragraph('Tayyor hisobot')
            doc.save(directory / 'hisobot.docx')
            (directory / 'draft.py').write_text('intermediate file', encoding='utf-8')
            return b'{"type":"result","text":"Tayyor"}\n', b''

    async def fake_start(*args, **kwargs):
        return Hermes()

    monkeypatch.setattr(hermes_tasks.asyncio, 'create_subprocess_exec', fake_start)
    telegram_calls = []

    async def telegram(client, token, method, _form=None, **data):
        telegram_calls.append(method)
        if method == 'sendDocument':
            assert _form is not None
        return {'message_id': 77}

    monkeypatch.setattr(setup_bot, 'call', telegram)

    async def run(task, **kwargs):
        return await hermes_tasks.run_task(task, **kwargs, delegation={'id': 'a' * 32})

    state = {'bot_id': 77, 'chat_id': 14}
    await setup_bot.handle_message(None, 'fixture', state, {
        'message_id': 51, 'chat': {'id': 14, 'type': 'private'}, 'text': 'Hisobotni Word fayl qilib tayyorla',
    }, run)
    assert telegram_calls == ['sendMessage', 'sendDocument']
