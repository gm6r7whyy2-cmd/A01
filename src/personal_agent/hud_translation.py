"""Local Uzbek display translations. The source database remains authoritative."""
import re
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

MODEL = 'mydubber-org/nllb-200-distilled-600M-ct2-int8'
REVISION = '9e63a771e9ec358ef812d2ea149d97e16d5f8cee'
FILES = ['*.bin', '*.json', '*.model', 'LICENSE']
LANGUAGES = dict(pair.split(':') for pair in (
    'en:eng_Latn ru:rus_Cyrl uz:uzn_Latn kk:kaz_Cyrl ky:kir_Cyrl tg:tgk_Cyrl tk:tuk_Latn '
    'tr:tur_Latn fa:pes_Arab ar:arb_Arab de:deu_Latn fr:fra_Latn es:spa_Latn zh:zho_Hans '
    'uk:ukr_Cyrl it:ita_Latn ko:kor_Hang ja:jpn_Jpan ur:urd_Arab hi:hin_Deva az:azj_Latn '
    'he:heb_Hebr pt:por_Latn nl:nld_Latn pl:pol_Latn fi:fin_Latn sv:swe_Latn id:ind_Latn '
    'et:est_Latn ro:ron_Latn hu:hun_Latn bg:bul_Cyrl el:ell_Grek vi:vie_Latn ta:tam_Taml '
    'af:afr_Latn am:amh_Ethi as:asm_Beng be:bel_Cyrl bn:ben_Beng '
    'bs:bos_Latn ca:cat_Latn cs:ces_Latn cy:cym_Latn da:dan_Latn eo:epo_Latn eu:eus_Latn '
    'fo:fao_Latn ga:gle_Latn gl:glg_Latn gu:guj_Gujr ha:hau_Latn hr:hrv_Latn hy:hye_Armn '
    'is:isl_Latn jv:jav_Latn ka:kat_Geor km:khm_Khmr kn:kan_Knda ku:kmr_Latn '
    'lb:ltz_Latn lo:lao_Laoo lt:lit_Latn lv:lvs_Latn mg:plt_Latn '
    'mk:mkd_Cyrl ml:mal_Mlym mn:khk_Cyrl mr:mar_Deva ms:zsm_Latn mt:mlt_Latn '
    'my:mya_Mymr nb:nob_Latn ne:npi_Deva nn:nno_Latn no:nob_Latn oc:oci_Latn '
    'or:ory_Orya pa:pan_Guru ps:pbt_Arab qu:quy_Latn rw:kin_Latn '
    'si:sin_Sinh sk:slk_Latn sl:slv_Latn so:som_Latn sq:als_Latn sr:srp_Cyrl '
    'sw:swh_Latn te:tel_Telu th:tha_Thai tl:tgl_Latn ug:uig_Arab '
    'xh:xho_Latn yi:ydd_Hebr yo:yor_Latn zu:zul_Latn'
).split())


@lru_cache(maxsize=1)
def engine():
    import ctranslate2
    import sentencepiece
    from huggingface_hub import snapshot_download
    options = dict(revision=REVISION, allow_patterns=FILES)
    try:
        folder = snapshot_download(MODEL, local_files_only=True, **options)
    except OSError:
        folder = snapshot_download(MODEL, **options)
    model = ctranslate2.Translator(folder, device='cpu', compute_type='int8', intra_threads=4)
    tokenizer = sentencepiece.SentencePieceProcessor(model_file=str(Path(folder)/'sentencepiece.bpe.model'))
    return model, tokenizer


@lru_cache(maxsize=2048)
def detect(text):
    import py3langid
    if re.search(r"[oOgG][‘ʻ’ʼ'`]|\b(?:bilan|uchun|haqida|qilish|qanday|salom|bo‘yicha|o‘zbekiston|hamda|yoki|kerak)\b",text,re.I):
        return 'uz'
    return py3langid.classify(text)[0]


def translate(text, language):
    if not text.strip() or not any(ch.isalpha() for ch in text):
        return text
    lang = language or detect(text)
    if lang == 'uz':
        return text
    if lang not in LANGUAGES:
        raise ValueError('Qo‘llanmagan manba tili')
    model, tokenizer = engine()
    tokens = tokenizer.encode(text, out_type=str)
    chunks = [[LANGUAGES[lang], *tokens[i:i+300], '</s>'] for i in range(0,len(tokens),300)]
    decoded = model.translate_batch(chunks, target_prefix=[['uzn_Latn'] for _ in chunks],
                                    beam_size=2, max_decoding_length=480, repetition_penalty=1.1)
    return ' '.join(tokenizer.decode(row.hypotheses[0][1:]) for row in decoded).strip() or text


class UzbekDisplay:
    def __init__(self):
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix='hud-uz')
        self.lock = threading.Lock()
        self.cache = OrderedDict()
        self.jobs = set()

    def _run(self, key):
        language, text = key
        try:
            value, retry = translate(text, language), 0
        except Exception:
            value, retry = text, time.monotonic()+90
        with self.lock:
            self.jobs.discard(key)
            self.cache[key] = value, retry
            if len(self.cache)>2048:
                self.cache.popitem(last=False)

    def field(self, text, language):
        if language == 'uz' or not text:
            return text, ''
        key = language, text
        with self.lock:
            if key in self.cache:
                value, retry = self.cache[key]
                if not retry or time.monotonic() < retry:
                    self.cache.move_to_end(key)
                    return value, 'error' if retry else ''
                del self.cache[key]
            if key not in self.jobs and len(self.jobs) < 240:
                self.jobs.add(key)
                self.pool.submit(self._run, key)
            return text, 'pending'

    def snapshot(self, data):
        # A relation's evidence is a better language sample than its short labels.
        for field_list, entries in [(('title','detail'),data.get('items',[])),
                                    (('title','evidence','subject','predicate','object'),data.get('relations',[]))]:
            for row in entries:
                if row.get('language')=='uz':
                    continue
                lang=row.get('language') or ('en' if row.get('kind')=='news' else '')
                if not lang:
                    sample=row.get('evidence') or row.get('detail') or row.get('title','')
                    lang=detect(sample) if sample.strip() else 'uz'
                original={}
                flags=set()
                for field in (*field_list, 'topic') if row.get('kind')=='telegram' else field_list:
                    source=row.get(field,'')
                    if not source:
                        continue
                    value, state=self.field(source,lang)
                    if value!=source:
                        original[field]=source
                        row[field]=value
                    if state:
                        flags.add(state)
                if original:
                    row['original']=original
                if flags:
                    row['translation_state']='error' if 'error' in flags else 'pending'
        return data
