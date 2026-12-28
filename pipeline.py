import json, os, re, shutil, subprocess, urllib.error, time, urllib.parse, urllib.request, random, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PUB = ROOT / 'public'
JOBS = ROOT / 'jobs'
FFMPEG = shutil.which('ffmpeg') or '/opt/instinct/media/bin/ffmpeg'
FFPROBE = shutil.which('ffprobe') or '/opt/instinct/media/bin/ffprobe'
FPS = 30
VOICE = 'ar-EG-ShakirNeural'
VOICE_DIR = ROOT / 'voices' / 'instinct'
VOICE_LABELS = {
    'instinct': 'صوت إنستنكت',
    'shakir': 'صوت مصري رجالي',
    'salma': 'صوت مصري نسائي',
    'hamed': 'صوت عربي فصيح',
}
VOICE_ENGINES = {
    'shakir': 'ar-EG-ShakirNeural',
    'salma': 'ar-EG-SalmaNeural',
    'hamed': 'ar-SA-HamedNeural',
}
FALLBACK_ORDER = ['shakir', 'salma', 'hamed']
ACCENTS = ['#E9B44C', '#8FD3C0', '#9BB4FF', '#F0A48C', '#C7A6FF']

ACCENT_NAMES = {'#E9B44C': 'ذهبي', '#8FD3C0': 'فيروزي', '#9BB4FF': 'أزرق', '#F0A48C': 'مرجاني', '#C7A6FF': 'بنفسجي'}

def run(cmd, cwd=None, timeout=600):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    if p.returncode != 0:
        raise RuntimeError(f'cmd failed: {cmd[:3]} :: {p.stderr[-800:]}')
    return p

def ffprobe_dur(path):
    p = subprocess.run([FFPROBE, '-v', 'error', '-show_entries', 'format=duration',
                        '-of', 'default=nw=1:nk=1', str(path)], capture_output=True, text=True)
    try:
        return float(p.stdout.strip())
    except Exception:
        return 0.0

# ---------- script ----------
SYS = (
    'انت كاتب سكريبت لفيديوهات قصيرة بالعامية المصرية. بتكتب بلغة بسيطة دافئة، جمل قصيرة تتقال بصوت واحد. '
    'بترجّع JSON بس، من غير أي كلام قبله أو بعده.'
)

USER_TMPL = (
    'الفكرة: {idea}\n\n'
    'رجّع JSON بالشكل ده بالظبط:\n'
    '{{"title":"عنوان قصير جذاب من 3 لـ6 كلمات","scenes":[{{"text":"جملة واحدة بالعامية المصرية من 8 لـ14 كلمة","image":"english visual prompt","source":""}}]}}\n\n'
    'قواعد:\n'
    '- 5 مشاهد بالظبط.\n'
    '- كل مشهد جملة واحدة قصيرة، تبدأ من غير كلام زيادة.\n'
    '- المشاهد متسلسلة: افتتاحية، فكرة، مثال أو صورة، تحوّل، خاتمة عملية.\n'
    '- "image": وصف إنجليزي لمشهد بصري (مكان أو حاجة أو ضوء)، من غير أشخاص، ومن غير أي كتابة أو لوجو.\n'
    '- لو المحتوى ديني: حط في "source" المرجع الكامل (اسم السورة ورقم الآية، أو اسم الحديث ورقمه). ومتكتبش أي آية أو حديث بنصه؛ اتكلم عن المعنى بس.\n'
    '- JSON صحيح بس، بدون تعليقات.'
)

def _post_llm(body, timeout=90):
    req = urllib.request.Request(
        'https://text.pollinations.ai/openai',
        data=json.dumps(body).encode(),
        headers={'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0'},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raw = e.read().decode('utf-8', 'ignore')
        wait = 45
        m = re.search(r'Retry after (\d+)s', raw)
        if m:
            wait = min(60, int(m.group(1)) + 2)
        err = urllib.error.HTTPError(e.url, e.code, raw[:200], e.hdrs, None)
        err.retry_after = wait
        raise err

def llm_script(idea, log):
    body = {
        'model': 'openai-fast',
        'messages': [
            {'role': 'system', 'content': SYS},
            {'role': 'user', 'content': USER_TMPL.format(idea=idea)},
        ],
    }
    deadline = time.time() + 30
    for attempt in range(3):
        if time.time() > deadline:
            break
        try:
            data = _post_llm(body, timeout=min(50, max(15, deadline - time.time())))
            txt = data['choices'][0]['message']['content']
            js = extract_json(txt)
            if js and js.get('scenes'):
                log('السكريبت اتكتب بالذكاء الاصطناعي المجاني')
                return normalize(js, idea)
            log('رد الذكاء الاصطناعي مش JSON مفهوم')
        except Exception as e:
            wait = min(getattr(e, 'retry_after', 12), max(2, deadline - time.time()))
            log(f'محاولة سكريبت {attempt+1} فشلت: {repr(e)[:110]} — هستنى {wait} ثانية')
            time.sleep(wait)
            continue
        time.sleep(6)
    log('الكاتب الذكي مش متاح دلوقتي — استخدمت الكاتب الداخلي')
    return fallback_script(idea)

def extract_json(txt):
    if not txt:
        return None
    i, j = txt.find('{'), txt.rfind('}')
    if i < 0 or j <= i:
        return None
    for cand in (txt[i:j+1],):
        try:
            return json.loads(cand)
        except Exception:
            try:
                return json.loads(re.sub(r',\s*([}\]])', r'\1', cand))
            except Exception:
                return None

FALLBACK_IMAGES = [
    'vast desert dunes at golden hour, soft warm light, cinematic wide shot, no people, no text',
    'quiet old library with sunbeams through tall windows, dust in the light, cinematic, no people, no text',
    'calm sea at sunrise, gentle waves, soft pastel sky, cinematic, no people, no text',
    'narrow old city street at dusk, warm lamps, stone walls, cinematic, no people, no text',
    'clear night sky full of stars over silent mountains, deep blue, cinematic, no people, no text',
    'green field after rain, water drops on leaves, soft morning light, cinematic macro, no people, no text',
]


TOPICS = {
 'صبر': ['الصبر مش استسلام… الصبر إنك تكمّل وانت مش شايف النتيجة.',
         'كل حاجة حلوة اتأخرت، كانت بتتجهّز في وقتها.',
         'اللي بيصبر سنة، بيلاقي راحة عشر سنين.',
         'متستعجلش الحصاد وانت لسه بتزرع.',
         'اصبر شوية… الفرج بييجي في اللحظة اللي بتفكر فيها إنه بعيد.'],
 'والدين': ['أغلى حاجة عندك، أبوك وأمك.',
            'دعوة أمك في ضهرك، بتوصل قبلك.',
            'زورهم وانت مشغول، مش وانت فاضي.',
            'كلمة حلوة منهم بتعدّل يومك كله.',
            'برّهم دلوقتي… قبل ما تندم إنك اتأخرت.'],
 'فجر': ['صلاة الفجر… أول نور في يومك.',
         'اللي يصحى للفجر، ربنا بيباركله في وقته.',
         'متقولش مش قادر، قول هحاول.',
         'خمس دقايق هتدفعهم، وهتكسب يومك كله.',
         'ابدأ بالفجر، وشوف يومك اتغيّر إزاي.'],
 'ذكر': ['لسانك بيذكر، قلبك بيطمن.',
         'الذكر مش وقت زيادة… الذكر هو الحياة.',
         'سبحان الله وبحمده… جملة وزنها خفيف وأجرها كبير.',
         'لما تضيق، ارجع للذكر.',
         'خلي ذكرك دايم، تلاقي قلبك ساكن.'],
 'نجاح': ['النجاح مش حظ، النجاح تعب متكرر.',
           'ابدأ صغير، بس ابدأ دلوقتي.',
           'كل يوم خطوة… وبعد سنة تلاقي نفسك بعيد.',
           'اللي بيستسلم بدري، بيخسر الحاجة اللي كانت قربت.',
           'كمّل… الطريق بيوضح وانت ماشي.'],
 'رزق': ['الرزق مكتوب، والسعي عليك.',
         'اطلب حلال، وارتاح.',
         'اللي فاتك مش رزقك، واللي جاي هيوصلك.',
         'استغفر… الرزق بييجي مع الاستغفار.',
         'اطمن، اللي رزقك أول يوم هيرزقك آخر يوم.'],
}
def topic_lines(idea):
    for k, v in TOPICS.items():
        if k in idea:
            return v
    return None

GENERIC = [
    'خد نفس عميق، وابدأ من أول خطوة صغيرة.',
    'اللي بيفرق مش السرعة، اللي بيفرق إنك مكمّل.',
    'كل يوم بتقرب فيه شبر، حتى لو مش حاسس.',
    'سيب اللي فات، وركّز في اللي جاي.',
    'ابدأ دلوقتي، وبكرة هتشكر نفسك.',
]

def split_sentences(t):
    parts = re.split(r'[.،!؟\n]+', t)
    return [p.strip() for p in parts if len(p.strip()) > 3]

def fallback_script(idea):
    sents = split_sentences(idea)
    tl = topic_lines(idea)
    texts = sents[:5]
    if tl:
        texts = [sents[0]] + tl[1:] if sents else tl
    while len(texts) < 5:
        texts.append(GENERIC[len(texts) % len(GENERIC)])
    title = (sents[0] if sents else idea).strip()
    if len(title) > 48:
        title = title[:46] + '…'
    scenes = []
    for i, t in enumerate(texts[:5]):
        if len(t) > 95:
            t = t[:93] + '…'
        scenes.append({'text': t, 'image': FALLBACK_IMAGES[i % len(FALLBACK_IMAGES)], 'source': ''})
    return {'title': title, 'scenes': scenes}

def normalize(js, idea):
    title = str(js.get('title') or idea).strip()[:70]
    scenes = []
    for s in (js.get('scenes') or [])[:6]:
        t = str(s.get('text', '')).strip()
        if not t:
            continue
        scenes.append({
            'text': t[:140],
            'image': str(s.get('image', '')).strip(),
            'source': str(s.get('source', '') or '').strip(),
        })
    while len(scenes) < 3:
        scenes.append({'text': GENERIC[len(scenes)], 'image': FALLBACK_IMAGES[len(scenes)], 'source': ''})
    return {'title': title, 'scenes': scenes[:6]}

# ---------- voice ----------
def vkey(text):
    import hashlib
    return hashlib.sha1(re.sub(r'\s+', ' ', text).strip().encode()).hexdigest()[:16]

def instinct_clip(text):
    f = VOICE_DIR / (vkey(text) + '.wav')
    if f.exists() and f.stat().st_size > 3000:
        return f
    return None

def tts(text, path, log, voice='instinct'):
    """Returns the voice key actually used, or None."""
    if voice == 'instinct':
        clip = instinct_clip(text)
        if clip:
            shutil.copyfile(clip, path)
            return 'instinct'
        log('مفيش تسجيل لصوت إنستنكت للجملة دي — هستخدم الصوت المصري')
        voice = 'shakir'
    order = [voice] + [v for v in FALLBACK_ORDER if v != voice]
    for key in order:
        engine = VOICE_ENGINES.get(key)
        if not engine:
            continue
        if _edge_tts(text, path, engine, log):
            return key
    return None

def _edge_tts(text, path, engine, log):
    import asyncio, edge_tts
    clean = re.sub(r'[\u2026\u00ab\u00bb\u201c\u201d\u2013\u2014"\'\u061f]', ' ', text)
    clean = re.sub(r'\s+', ' ', clean).strip()
    if not clean:
        return False
    async def go(voice):
        c = edge_tts.Communicate(clean, voice, rate='+6%')
        await c.save(str(path))
    for i in range(2):
        try:
            if path.exists():
                path.unlink()
            asyncio.run(go(engine))
            if path.exists() and path.stat().st_size > 1500:
                return True
        except Exception as e:
            log(f'الصوت فشل ({engine}) محاولة {i+1}: {repr(e)[:90]}')
        time.sleep(2.5)
    return False

# ---------- images ----------
SAFETY = (', empty scene with no people, no women, no girls, no female figures; if a person is '
          'unavoidable it must be a man, fully clothed, seen from behind or far away, no faces; '
          'no text, no watermark, no logo, cinematic photograph, shallow depth of field, warm natural light')

NEG = ('woman, women, girl, girls, female, females, lady, ladies, person, people, human, humans, '
       'face, faces, hands, silhouette, figure, crowd, child, children, portrait, model')

IMG_GAP = 46.0          # الخدمة المجانية: صورة واحدة كل 45 ثانية للشبكة الواحدة
_next_ok = [0.0]

def _retry_after(text):
    m = re.search(r'[Rr]etry after (\d+)', text or '')
    return int(m.group(1)) if m else 0

def _img_pace(log):
    wait = _next_ok[0] - time.time()
    if wait > 0.5:
        log(f'تهدئة {int(wait)} ثانية قبل الصورة الجاية (حد خدمة الصور المجانية)')
        time.sleep(wait)
    _next_ok[0] = time.time() + IMG_GAP

def gen_image(prompt, path, seed, log, attempts=3):
    q = urllib.parse.quote(prompt + SAFETY)
    url = (f'https://image.pollinations.ai/prompt/{q}?width=768&height=768&nologo=true'
           f'&model=sana&seed={seed}&negative_prompt={urllib.parse.quote(NEG)}')
    for i in range(attempts):
        _img_pace(log)
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=95) as r:
                data = r.read()
            if len(data) > 8000 and data[:2] == b'\xff\xd8':
                path.write_bytes(data)
                return True
            log(f'الصورة {seed} محاولة {i+1}: رد مش صورة ({len(data)} بايت)')
            w = _retry_after(data.decode('utf-8', 'ignore'))
            if w:
                _next_ok[0] = max(_next_ok[0], time.time() + w)
        except Exception as e:
            body = ''
            if isinstance(e, urllib.error.HTTPError):
                try:
                    body = e.read().decode('utf-8', 'ignore')
                except Exception:
                    body = ''
                w = _retry_after(body)
                if w:
                    _next_ok[0] = max(_next_ok[0], time.time() + w)
            log(f'الصورة {seed} محاولة {i+1}: {repr(e)[:90]}')
    return False


def local_bg(path, seed, accent, log):
    """خلفية مولّدة بالكود: نسيج داكن + زخرفة هندسية إسلامية خفيفة + تدرج دافئ. مفيش بشر خالص."""
    import math
    from PIL import Image, ImageDraw, ImageFilter
    rnd = random.Random(seed)
    W = H = 768

    def hx(c):
        c = (c or '#d4a94e').lstrip('#')
        try:
            return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
        except Exception:
            return (212, 169, 78)

    base = hx(accent)
    gold = (212, 175, 90)

    tint = rnd.choice([(10, 12, 18), (8, 12, 20), (14, 11, 12), (9, 14, 16)])
    img = Image.new('RGB', (W, H), tint)
    d = ImageDraw.Draw(img)

    for k in range(3):
        f = rnd.uniform(0.26, 0.46)
        col = tuple(int(v * f) for v in base)
        r = rnd.randint(240, 430)
        cx = rnd.randint(-60, W + 60)
        cy = rnd.choice([rnd.randint(-40, 190), rnd.randint(H - 190, H + 40)])
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
    img = img.filter(ImageFilter.GaussianBlur(110))

    pat = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    dp = ImageDraw.Draw(pat)
    step = rnd.choice([112, 128, 144])
    off = rnd.randint(0, step)
    rad = int(step * 0.46)
    alpha = rnd.randint(34, 52)
    line = gold + (alpha,)
    for gy in range(-step, H + step, step):
        for gx in range(-step, W + step, step):
            cx = gx + off + (step // 2 if (gy // step) % 2 else 0)
            cy = gy + off
            for rot in (0, 45):
                pts = []
                for i in range(4):
                    a = math.radians(rot + i * 90)
                    pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
                dp.polygon(pts, outline=line, width=2)
            dp.ellipse([cx - rad * 0.28, cy - rad * 0.28, cx + rad * 0.28, cy + rad * 0.28],
                       outline=gold + (max(12, alpha - 8),), width=2)
    pat = pat.filter(ImageFilter.GaussianBlur(0.6))
    img = Image.alpha_composite(img.convert('RGBA'), pat).convert('RGB')

    noise = Image.effect_noise((W, H), 22).convert('L')
    img = Image.composite(img, img.point(lambda v: min(255, v + 8)), noise)

    shade = Image.new('L', (W, H), 0)
    ds = ImageDraw.Draw(shade)
    ds.ellipse([-W * 0.15, H * 0.42, W * 1.15, H * 1.05], fill=95)
    shade = shade.filter(ImageFilter.GaussianBlur(120))
    dark = Image.new('RGB', (W, H), (6, 8, 13))
    img = Image.composite(img, dark, Image.eval(shade, lambda v: 255 - v))

    v = Image.new('L', (W, H), 0)
    dv = ImageDraw.Draw(v)
    dv.ellipse([-W * 0.25, -H * 0.25, W * 1.25, H * 1.25], fill=140)
    v = v.filter(ImageFilter.GaussianBlur(150))
    dark2 = Image.new('RGB', (W, H), (4, 6, 12))
    img = Image.composite(img, dark2, v)

    dg = ImageDraw.Draw(img)
    dg.line([(int(W * 0.12), int(H * 0.885)), (int(W * 0.88), int(H * 0.885))],
            fill=tuple(int(v * 0.75) for v in gold), width=3)
    img.save(path, quality=90)
    log('خلفية مولّدة بالكود (من غير صور ولا بشر)')


# ---------- build ----------
def _build_template(job_id, script, log, progress):
    """قالب الموشن جرافيك: كروت زجاجية + عدّاد، من غير صور ومن غير تعليق صوتي."""
    import template as tpl

    jobdir = JOBS / job_id
    jobdir.mkdir(parents=True, exist_ok=True)
    pub = PUB / 'media' / job_id
    pub.mkdir(parents=True, exist_ok=True)

    title = script.get('title') or ''
    specs = tpl.plan([s['text'] for s in script['scenes']], title)
    if not specs:
        raise RuntimeError('مفيش جمل تتعمل مشاهد')
    log(f'قالب الموشن: {len(specs)} مشهد')
    progress('render', 66, 'بيرندر الفيديو بقالب الموشن')
    final = pub / 'video.mp4'
    info = tpl.render_script(specs, final, title=title, workdir=jobdir / 'tpl',
                             log=log, progress=progress)
    meta = {
        'voice': None,
        'voice_label': 'من غير تعليق صوتي',
        'voice_note': 'الفيديو بقالب الموشن — الصوت بيتضاف بعدين يدويًا',
        'title': title,
        'accent': 'gold',
        'style': 'template',
        'scenes': [{'text': sp['text'], 'source': ''} for sp in specs],
        'duration': info['duration'],
        'video': f'/v/{job_id}.mp4',
        'size_mb': round(final.stat().st_size / 1048576, 1),
    }
    (jobdir / 'meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    return meta


def build(job_id, idea, log, progress, voice='instinct', fixed_script=None, style='images'):
    if style == 'template':
        return _build_template(job_id, fixed_script, log, progress)
    jobdir = JOBS / job_id
    jobdir.mkdir(parents=True, exist_ok=True)
    pub = PUB / 'media' / job_id
    pub.mkdir(parents=True, exist_ok=True)
    accent = random.choice(ACCENTS)
    seed0 = random.randint(1, 99999)

    progress('script', 6, 'بيكتب السكريبت')
    script = fixed_script or llm_script(idea, log)
    progress('script', 18, 'السكريبت جاهز')

    scenes = script['scenes']
    n = len(scenes)

    # voice
    audios = []
    used = []
    for i, s in enumerate(scenes):
        p = pub / f'v{i}.mp3'
        key = tts(s['text'], p, log, voice)
        used.append(key)
        audios.append(p if key else None)
        progress('voice', 18 + int(16 * (i + 1) / n), f'بيسجل الصوت {i+1}/{n}')
    if all(a is None for a in audios):
        raise RuntimeError('الصوت مش راضي يتعمل')

    # images
    imgs = []
    for i, s in enumerate(scenes):
        p = pub / f'i{i}.jpg'
        if s.get('bg') == 'local':
            local_bg(p, seed0 + i, accent, log)
            imgs.append(p)
            progress('visuals', 34 + int(24 * (i + 1) / n), f'بيعمل الخلفيات {i+1}/{n}')
            continue
        prompt = s['image'] or FALLBACK_IMAGES[i % len(FALLBACK_IMAGES)]
        ok = gen_image(prompt, p, seed0 + i * 7, log)
        if not ok:
            local_bg(p, seed0 + i, accent, log)
        imgs.append(p)
        progress('visuals', 34 + int(24 * (i + 1) / n), f'بيعمل الصور {i+1}/{n}')

    # timings
    frames = []
    for i, s in enumerate(scenes):
        d = ffprobe_dur(audios[i]) if audios[i] else 0
        f = int(round((max(d, 2.2) + 1.35) * FPS))
        frames.append(max(75, min(f, 330)))

    props = {
        'title': script['title'],
        'accent': accent,
        'outro': 'زاد فيديو',
        'scenes': [
            {'text': s['text'], 'img': f'media/{job_id}/i{i}.jpg', 'frames': frames[i], 'source': s.get('source') or ''}
            for i, s in enumerate(scenes)
        ],
    }
    (jobdir / 'props.json').write_text(json.dumps(props, ensure_ascii=False))

    # audio track
    progress('edit', 60, 'بيجمّع الصوت على الفيديو')
    total_frames = 60 + sum(frames) + 66
    total = total_frames / FPS
    inputs, filters, labels = [], [], []
    inputs += ['-f', 'lavfi', '-t', f'{total:.2f}', '-i', 'anullsrc=r=44100:cl=mono']
    filters.append(f'[0:a]atrim=0:{total:.2f},asetpts=N/SR/TB[base]')
    labels.append('[base]')
    t = 60 / FPS + 0.35
    nxt = 1
    for i, a in enumerate(audios):
        if a is None:
            t += frames[i] / FPS
            continue
        inputs += ['-i', str(a)]
        ms = int(t * 1000)
        filters.append(f'[{nxt}:a]adelay={ms}|{ms}[a{i}]')
        labels.append(f'[a{i}]')
        nxt += 1
        t += frames[i] / FPS
    fc = ';'.join(filters) + ';' + ''.join(labels) + f'amix=inputs={len(labels)}:normalize=0:duration=longest[aout]'
    audio_out = jobdir / 'voice.m4a'
    run([FFMPEG, '-y', *inputs, '-filter_complex', fc, '-map', '[aout]',
         '-ar', '44100', '-ac', '2', '-c:a', 'aac', '-b:a', '128k', str(audio_out)])

    # render
    progress('render', 66, 'بيرندر الفيديو (ده الجزء الأطول)')
    silent = jobdir / 'silent.mp4'
    run(['npx', 'remotion', 'render', 'src/index.ts', 'Vid', str(silent),
         f'--props={jobdir / "props.json"}', '--concurrency=1', '--image-format=jpeg',
         '--jpeg-quality=88', '--x264-preset=ultrafast', '--bundle-cache=false', '--log=error'], cwd=str(ROOT), timeout=1800)

    progress('edit', 92, 'بيضيف الصوت ويطلع النسخة النهائية')
    final = pub / 'video.mp4'
    run([FFMPEG, '-y', '-i', str(silent), '-i', str(audio_out), '-c:v', 'copy',
         '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', str(final)])

    voice_used = next((k for k in used if k), None)
    note = ''
    if voice == 'instinct' and voice_used != 'instinct':
        note = 'صوت إنستنكت مش متاح دلوقتي، فالفيديو اتعمل بـ' + VOICE_LABELS.get(voice_used or 'shakir', 'صوت مصري')
    elif voice != 'instinct' and voice_used and voice_used != voice:
        note = 'الصوت المطلوب مش متاح، فالفيديو اتعمل بـ' + VOICE_LABELS.get(voice_used, voice_used)
    meta = {
        'voice': voice_used,
        'voice_label': VOICE_LABELS.get(voice_used or '', ''),
        'voice_note': note,
        'title': script['title'],
        'accent': accent,
        'scenes': [{'text': s['text'], 'source': s.get('source') or ''} for s in scenes],
        'duration': round(total, 1),
        'video': f'/v/{job_id}.mp4',
        'size_mb': round(final.stat().st_size / 1048576, 1),
    }
    (jobdir / 'meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    return meta

