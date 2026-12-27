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
    '- المشهد لازم يكون مكان أو حاجة أو ضوء، ومن غير أي إنسان خالص. ممنوع تمامًا أي ست أو بنت في الصورة. لو الشخص ضروري يبقى راجل متغطي ومن ضهره أو بعيد ومن غير وش. ومن غير أي كتابة أو لوجو أو علامة مائية.\n'
    '- JSON صحيح بس.'
)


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
            log('صور المشاهد اتوصفت من النص')
            return imgs[:len(sents)]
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
