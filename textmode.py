"""وضع النص الكامل: كل جملة تبقى مشهد لوحده بصورة وصوت.

بيشتغل بس لما نص الـissue يبدأ بـ«mode: text»، فالصفحة الحالية (فكرة في سطر واحد)
بتمشي على نفس المسار القديم بالظبط من غير أي تغيير.
"""
import re

import pipeline

MAX_SCENES = 20
MAX_CHARS = 130
MARK = re.compile(r'^\s*mode\s*:\s*text\s*$', re.I | re.M)
STYLE = re.compile(r'^\s*style\s*:\s*(\w+)\s*$', re.I | re.M)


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
    'دول المشاهد الجاهزة المسموحة (كلها لقطات قريبة لحاجات، من غير أي إنسان):\n{catalog}\n\n'
    'رجّع JSON بالشكل ده بالظبط:\n'
    '{{"picks":[1,2,3]}}\n\n'
    'قواعد:\n'
    '- عدد الأرقام = عدد الجمل، وبنفس الترتيب.\n'
    '- كل رقم اختار بيه أقرب مشهد من القايمة لمعنى الجملة (لقطة قريبة لحاجة أو مادة أو تفصيلة).\n'
    '- ممنوع أي مشهد فيه إنسان أو مكان واسع. الأرقام من القايمة بس.\n'
    '- JSON صحيح بس.'
)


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
    'a stack of old coins on a wooden shelf, warm light, macro, no people',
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


def image_prompts(sents, log=print):
    """لقطة قريبة آمنة لكل جملة، مختارة من قايمة جاهزة (مفيش وصف حر = مفيش بشر)."""
    catalog = '\n'.join(f'{i + 1}. {x}' for i, x in enumerate(SAFE_SCENES))
    try:
        body = {
            'model': 'openai-fast',
            'messages': [
                {'role': 'system', 'content': IMG_SYS},
                {'role': 'user', 'content': IMG_TMPL.format(
                    lines='\n'.join(f'{i + 1}. {s}' for i, s in enumerate(sents)),
                    catalog=catalog)},
            ],
        }
        data = pipeline._post_llm(body, timeout=60)
        txt = data['choices'][0]['message']['content']
        js = pipeline.extract_json(txt) or {}
        picks = js.get('picks') or js.get('images') or []
        out = []
        for i, v in enumerate(picks[:len(sents)]):
            try:
                idx = int(v) - 1
            except Exception:
                idx = i
            out.append(SAFE_SCENES[idx % len(SAFE_SCENES)])
        if len(out) == len(sents):
            log(f'اختارت {len(out)} لقطة قريبة من القايمة')
            return out
        log(f'الاختيار رجّع {len(out)} من {len(sents)} — هكمّل بالتناوب')
    except Exception as e:
        log(f'اختيار الصور فشل: {repr(e)[:110]}')
    return [SAFE_SCENES[i % len(SAFE_SCENES)] for i in range(len(sents))]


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
    style = 'template'
    m = STYLE.search(text)
    if m:
        style = m.group(1).strip().lower()
        text = STYLE.sub('', text, count=1)
    if style not in ('template', 'images'):
        style = 'template'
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

    if style == 'template':
        log('وضع النص: قالب الموشن (كروت زجاجية + عدّاد) — مفيش صور ولا بشر ولا صوت')
        scenes = [{'text': s, 'image': '', 'source': ''} for s in sents]
    else:
        log('وضع النص: خلفيات مولّدة بالكود — مفيش صور ولا بشر')
        scenes = [{'text': s, 'image': '', 'source': '', 'bg': 'local'} for s in sents]
    return {'title': title[:70], 'scenes': scenes, 'style': style}
