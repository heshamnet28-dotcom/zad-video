"""وضع النص الكامل: كل جملة تبقى مشهد لوحده بصورة وصوت.

بيشتغل بس لما نص الـissue يبدأ بـ«mode: text»، فالصفحة الحالية (فكرة في سطر واحد)
بتمشي على نفس المسار القديم بالظبط من غير أي تغيير.
"""
import re

import pipeline

MAX_SCENES = 20
MAX_CHARS = 130
MARK = re.compile(r'^\s*mode\s*:\s*text\s*$', re.I | re.M)


def _clean(line):
    s = line.strip()
    s = re.sub(r'^[-*•·–—]+\s*', '', s)
    s = re.sub(r'^\(?\d{1,2}[\.\)]\s*', '', s)
    return s.strip()


def _split_long(s):
    if len(s) <= MAX_CHARS:
        return [s]
    out = []
    for p in re.split(r'[،,]\s*', s):
        p = p.strip()
        if not p:
            continue
        while len(p) > MAX_CHARS:
            cut = p.rfind(' ', 0, MAX_CHARS)
            if cut < 40:
                cut = MAX_CHARS
            out.append(p[:cut].strip())
            p = p[cut:].strip()
        if p:
            out.append(p)
    return out


def sentences(text):
    out = []
    for raw in re.split(r'\r?\n', text):
        line = _clean(raw)
        if not line:
            continue
        for part in re.split(r'[.!?؟…؛]+', line):
            part = part.strip()
            if not part:
                continue
            out += _split_long(part)
    return [s for s in out if len(s) > 2]


IMG_SYS = 'انت مدير تصوير لفيديو قصير. بتختار صورة واحدة لكل جملة. بترجّع JSON بس، من غير أي كلام قبله أو بعده.'

IMG_TMPL = (
    'الجمل دي مشاهد فيديو بالترتيب:\n{lines}\n\n'
    'رجّع JSON بالشكل ده بالظبط:\n'
    '{{"images":["english visual prompt"]}}\n\n'
    'قواعد:\n'
    '- عدد البرومبتات = عدد الجمل، وبنفس الترتيب.\n'
    '- كل برومبت إنجليزي قصير يوصف مكان أو حاجة أو ضوء قريب من معنى الجملة.\n'
    '- الوصف لازم يكون **لقطة قريبة (close up / macro) لحاجة أو مادة أو تفصيلة** قريبة من معنى الجملة.\n'
    '- ممنوع تمامًا: أى إنسان (ست، بنت، راجل، وش، إيد، ظل إنسان)، وأى مشهد واسع (شارع، ممر، باب، غرفة، مبنى، مدينة، ساحة، طريق، \n'
    '  نهر، جبل، سماء واسعة، غابة، جمهور). لو الجملة عن مكان، اوصف حاجة صغيرة جواه بدل المكان كله.\n'
    '- ممنوع أي كتابة أو لوجو أو علامة مائية.\n'
    '- JSON صحيح بس.'
)


PERSON = re.compile(
    r'\b(woman|women|girl|girls|lady|ladies|female|females|person|people|human|humans|'
    r'man|men|boy|boys|child|children|kid|kids|face|faces|hand|hands|silhouette|'
    r'crowd|figure|figures|model|shopper|shoppers|businessman|businesswoman|portrait|'
    r'someone|somebody|worker|workers|customer|customers|owner|buyer|seller|'
    r'family|friends|team|group of)\b', re.I)

WIDE = re.compile(
    r'\b(street|streets|corridor|hallway|alley|alleyway|road|roads|doorway|doorways|'
    r'door|doors|gate|gates|room|rooms|hall|building|buildings|city|town|village|'
    r'skyline|square|plaza|path|paths|tunnel|bridge|staircase|stairs|window view|'
    r'landscape|horizon|forest|field|fields|beach|desert|mountain|mountains|valley|'
    r'crowd|market|station|airport|platform|street view|wide shot|establishing shot)\b', re.I)


SAFE_SCENES = [
    'stack of gold bars on dark wood, warm light, macro, no people',
    'gold coins spilling across black velvet, macro, no people',
    'a single gold ring on dark cloth, spotlight, macro, no people',
    'an old brass balance scale close up, side light, no people',
    'a jeweller loupe next to gold chains, macro, no people',
    'a worn leather wallet open on a table, macro, no people',
    'a paper ledger with handwritten numbers, warm light, macro, no people',
    'a burning candle next to an old book, macro, no people',
    'a brass key on dark stone, macro, no people',
    'an old padlock close up, rust and light, macro, no people',
    'a green seedling in dark soil, macro, no people',
    'water drops on a green leaf, macro, no people',
    'a hand of wheat against dark background, macro, no people',
    'folded linen fabric texture, warm light, macro, no people',
    'an old mechanical watch face close up, macro, no people',
    'coins piled in a glass jar, macro, no people',
    'a calculator and receipts on a desk, warm light, macro, no people',
    'a stock chart glowing on a dark screen, macro, no people',
    'a glass of tea with steam, warm light, macro, no people',
    'roasted coffee beans close up, macro, no people',
    'fresh bread crust close up, warm light, macro, no people',
    'coarse salt crystals on dark slate, macro, no people',
    'honey dripping from a wooden dipper, macro, no people',
    'golden olive oil in a glass bottle, backlight, macro, no people',
    'a spool of thread with a needle, macro, no people',
    'thick rope coiled on stone, macro, no people',
    'a rusty iron chain on concrete, macro, no people',
    'old iron nails scattered on wood, macro, no people',
    'worn hand tools on a workbench, warm light, macro, no people',
    'an antique mirror reflecting warm light, macro, no people',
    'an ink pen resting on paper, macro, no people',
    'yellowed book pages close up, warm light, macro, no people',
    'an old clock face with roman numerals, macro, no people',
    'a compass on a wooden table, macro, no people',
    'rough gemstones on dark cloth, spotlight, macro, no people',
    'rain running down a window pane, backlit, macro, no people',
    'sunlight falling on a textured wall, dust in the air, macro, no people',
    'a stack of old newspapers tied with string, macro, no people',
    'dry cracked earth close up, warm light, macro, no people',
    'gold dust in a small glass vial, macro, no people',
]


def safe_prompt(p, i):
    """أي وصف فيه إنسان أو مشهد واسع يتبدل بلقطة قريبة آمنة."""
    bad = bool(PERSON.search(p)) or bool(WIDE.search(p))
    return SAFE_SCENES[i % len(SAFE_SCENES)] if bad else p


def image_prompts(sents, log=print):
    """برومبت صورة لكل جملة. لو الخدمة المجانية مش متاحة، نكمّل بصور جاهزة."""
    try:
        body = {
            'model': 'openai-fast',
            'messages': [
                {'role': 'system', 'content': IMG_SYS},
                {'role': 'user', 'content': IMG_TMPL.format(
                    lines='\n'.join(f'{i + 1}. {s}' for i, s in enumerate(sents)))},
            ],
        }
        data = pipeline._post_llm(body, timeout=60)
        txt = data['choices'][0]['message']['content']
        js = pipeline.extract_json(txt) or {}
        imgs = [str(x).strip() for x in (js.get('images') or []) if str(x).strip()]
        if len(imgs) >= len(sents):
            out = [safe_prompt(p, i) for i, p in enumerate(imgs[:len(sents)])]
            changed = sum(1 for a, b in zip(out, imgs[:len(sents)]) if a != b)
            if changed:
                log(f'استبدلت {changed} وصف فيه إنسان بمشهد آمن')
            log('صور المشاهد اتوصفت من النص')
            return out
        log(f'وصف الصور رجّع {len(imgs)} من {len(sents)} — هكمّل بصور جاهزة')
    except Exception as e:
        log(f'وصف الصور فشل: {repr(e)[:110]}')
    return [pipeline.FALLBACK_IMAGES[i % len(pipeline.FALLBACK_IMAGES)] for i in range(len(sents))]


def parse(idea, body, log=print):
    """يرجّع سكريبت جاهز (title + scenes) لو ده وضع النص، وإلا None."""
    body = body or ''
    if not MARK.search(body):
        return None

    title = ''
    text = re.sub(r'^\s*mode\s*:\s*text\s*$', '', body, count=1, flags=re.I | re.M)
    m = re.search(r'^\s*title\s*:\s*(.+)$', text, re.I | re.M)
    if m:
        title = m.group(1).strip()
        text = text[:m.start()] + text[m.end():]
    text = re.sub(r'^\s*voice\s*:\s*.+$', '', text, count=1, flags=re.I | re.M)
    text = re.sub(r'^\s*--+\s*$', '', text, count=1, flags=re.M)

    sents = sentences(text)
    if not sents:
        log('وضع النص: مفيش جمل مفهومة في النص')
        return None
    if len(sents) > MAX_SCENES:
        log(f'وضع النص: النص فيه {len(sents)} جملة — هستخدم أول {MAX_SCENES} بس')
        sents = sents[:MAX_SCENES]

    if not title:
        title = sents[0][:48]
    log(f'وضع النص: {len(sents)} جملة، كل جملة مشهد لوحدها')

    imgs = image_prompts(sents, log)
    scenes = [{'text': s, 'image': imgs[i], 'source': ''} for i, s in enumerate(sents)]
    return {'title': title[:70], 'scenes': scenes}
