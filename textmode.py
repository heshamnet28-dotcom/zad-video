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
    '- اوصف المكان أو الحاجة أو الضوء بس. ممنوع تذكر أي إنسان في الوصف خالص: لا ست، لا بنت، لا راجل، لا وش، لا إيد، لا أشخاص، لا ظل إنسان. ممنوع أي كتابة أو لوجو أو علامة مائية.\n'
    '- JSON صحيح بس.'
)


PERSON = re.compile(
    r'\b(woman|women|girl|girls|lady|ladies|female|females|person|people|human|humans|'
    r'man|men|boy|boys|child|children|kid|kids|face|faces|hand|hands|hands|silhouette|'
    r'crowd|figure|figures|model|shopper|shoppers|businessman|businesswoman|portrait|'
    r'someone|somebody|worker|workers|customer|customers|owner|buyer|seller)\b', re.I)

SAFE_SCENES = [
    'stack of gold bars on a dark wooden table, warm light, close up, no people',
    'gold coins scattered on black velvet, soft light, macro, no people',
    'empty city street at dawn, long shadows, no people',
    'sunlight through a window onto an empty room wall, dust in the air, no people',
    'an old brass balance scale on a wooden desk, side light, no people',
    'gold jewelry laid out on dark cloth, warm spotlight, no people',
    'a quiet empty corridor with warm lamps, depth, no people',
    'stock market numbers on a screen in a dark room, blue light, no people',
    'a hand of wheat in a field at sunset, shallow depth, no people',
    'a wooden door slightly open with light coming through, no people',
]


def safe_prompt(p, i):
    """لو الوصف فيه أي إنسان نستبدله بمشهد حاجة/مكان آمن."""
    return p if not PERSON.search(p) else SAFE_SCENES[i % len(SAFE_SCENES)]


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
