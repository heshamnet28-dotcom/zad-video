"""قالب الموشن جرافيك الأساسي للمنصة (لوحة «ذهب فاخر» + كروت زجاجية).

كل جملة تبقى مشهد لوحدها: عنوان + كارت زجاجي + حركة سينمائية.
لو الجملة فيها رقم، الرقم بيطلع عدّاد كبير بيقف على الرقم بالظبط.
مفيش صور ولا بشر ولا خدمات مدفوعة — PIL + ffmpeg بس.
"""
import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1920, 1080
FPS = 30

ROOT = Path(__file__).resolve().parent
FONT_DIRS = [ROOT / 'fonts', Path.home() / '.fonts',
             Path('/usr/share/fonts/truetype'), Path('/usr/share/fonts')]

# لوحة «ذهب فاخر»
BG = (0x0C, 0x0A, 0x07)
PRIMARY = (0xFF, 0xC2, 0x2E)
SECOND = (0xFF, 0x8A, 0x1F)
TEXT = (0xFF, 0xF8, 0xEA)

FFMPEG = shutil.which('ffmpeg') or '/opt/instinct/media/bin/ffmpeg'

_fonts = {}
_resolved = {}


def _find_font(name):
    """يدوّر على ملف الخط في مجلدات الخطوط، ويرجّع أول موجود."""
    if name in _resolved:
        return _resolved[name]
    cands = [f'{name}.ttf', f'{name}-Regular.ttf', f'{name}.otf']
    for d in FONT_DIRS:
        for c in cands:
            p = d / c
            if p.exists():
                _resolved[name] = str(p)
                return _resolved[name]
        if d.exists():
            for p in d.rglob('*.ttf'):
                if p.stem.lower().startswith(name.lower()):
                    _resolved[name] = str(p)
                    return _resolved[name]
    _resolved[name] = None
    return None


HEAD_FALLBACK = ['Lalezar', 'Cairo', 'Amiri', 'DejaVuSans-Bold']
BODY_FALLBACK = ['ReadexPro', 'Cairo', 'Amiri', 'DejaVuSans']


def F(name, size):
    key = (name, size)
    if key in _fonts:
        return _fonts[key]
    chain = HEAD_FALLBACK if name in ('Lalezar',) else BODY_FALLBACK
    if name not in chain:
        chain = [name] + chain
    f = None
    for cand in chain:
        p = _find_font(cand)
        if not p:
            continue
        try:
            f = ImageFont.truetype(p, size)
            break
        except Exception:
            continue
    if f is None:
        f = ImageFont.load_default()
    _fonts[key] = f
    return f


def ease_out(t):
    return 1 - (1 - max(0.0, min(1.0, t))) ** 3


def ease_io(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def clamp(t, a=0.0, b=1.0):
    return max(a, min(b, t))


def mix(c1, c2, k):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * k) for i in range(3))


def rgba(c, a=255):
    return (c[0], c[1], c[2], int(a))


# ---------- خلفية ----------
def make_bg(seed=7):
    rng = np.random.default_rng(seed)
    y = np.linspace(0, 1, H).reshape(H, 1, 1)
    top = np.array(BG, dtype=float)
    bot = np.array((0x1B, 0x13, 0x07), dtype=float)
    arr = (top * (1 - y) + bot * y)
    arr = np.repeat(arr, W, axis=1)
    img = Image.fromarray(arr.astype(np.uint8), 'RGB')

    glow = Image.new('RGB', (W, H), (0, 0, 0))
    d = ImageDraw.Draw(glow)
    for k in range(3):
        cx = int(W * rng.uniform(0.15, 0.85))
        cy = int(H * rng.uniform(0.65, 1.05))
        r = int(W * rng.uniform(0.22, 0.38))
        col = mix(SECOND, BG, 0.35 + 0.25 * k)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
    glow = glow.filter(ImageFilter.GaussianBlur(140))
    img = Image.blend(img, Image.blend(img, glow, 0.55), 0.55)

    grid = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    dg = ImageDraw.Draw(grid)
    step = 64
    for x in range(0, W, step):
        dg.line([(x, 0), (x, H)], fill=(255, 255, 255, 6), width=1)
    for yy in range(0, H, step):
        dg.line([(0, yy), (W, yy)], fill=(255, 255, 255, 6), width=1)
    img = Image.alpha_composite(img.convert('RGBA'), grid).convert('RGB')

    noise = rng.normal(0, 5.5, (H, W, 1)).repeat(3, axis=2)
    arr = np.clip(np.asarray(img, dtype=float) + noise, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, 'RGB')


# ---------- أدوات رسم ----------
def glass(img, box, radius=36, alpha=42, border=110, glow=True):
    x0, y0, x1, y1 = box
    layer = Image.new('RGBA', img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle(box, radius=radius, fill=(10, 8, 5, max(150, alpha + 110)),
                        outline=rgba(PRIMARY, border), width=2)
    if glow:
        g = Image.new('RGBA', img.size, (0, 0, 0, 0))
        dg = ImageDraw.Draw(g)
        dg.rounded_rectangle([x0 - 6, y0 - 6, x1 + 6, y1 + 6], radius=radius + 6,
                             fill=rgba(PRIMARY, 26))
        g = g.filter(ImageFilter.GaussianBlur(28))
        layer = Image.alpha_composite(g, layer)
    return Image.alpha_composite(img.convert('RGBA'), layer).convert('RGB')


def text_w(txt, font):
    return font.getlength(txt, direction='rtl', language='ar')


def fit_font(name, txt, size, max_w, min_size=26):
    while size > min_size:
        f = F(name, size)
        if text_w(txt, f) <= max_w:
            return f
        size -= 3
    return F(name, min_size)


def text_layer(size, xy, txt, font, fill, anchor='mm', alpha=255):
    layer = Image.new('RGBA', size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.text(xy, txt, font=font, fill=rgba(fill, alpha), anchor=anchor,
           direction='rtl', language='ar')
    return layer


def paste_text(img, xy, txt, font, fill, anchor='mm', alpha=255):
    layer = text_layer(img.size, xy, txt, font, fill, anchor, alpha)
    return Image.alpha_composite(img.convert('RGBA'), layer).convert('RGB')


def text_h(font):
    a, d = font.getmetrics()
    return a + d


def blur_in(img, xy, txt, font, fill, p, anchor='mm'):
    p = clamp(p)
    if p <= 0:
        return img
    layer = text_layer(img.size, xy, txt, font, fill, anchor, alpha=int(255 * min(1, p * 1.4)))
    if p < 1:
        layer = layer.filter(ImageFilter.GaussianBlur((1 - p) * 14))
    return Image.alpha_composite(img.convert('RGBA'), layer).convert('RGB')


def mask_reveal(img, xy, txt, font, fill, p, anchor='mm', up=True):
    """النص بيطلع من ورا قناع (bottom-up) مع padding لذيول الحروف العربي."""
    p = clamp(p)
    if p <= 0:
        return img
    layer = text_layer(img.size, xy, txt, font, fill, anchor)
    bbox = layer.getbbox()
    if not bbox:
        return img
    x0, y0, x1, y1 = bbox
    y0 -= 8
    y1 += 10
    pad = 24
    mask = Image.new('L', layer.size, 0)
    dm = ImageDraw.Draw(mask)
    full = (y1 - y0)
    h = int(full * ease_out(p)) if p < 1 else full
    if up:
        dm.rectangle([x0 - pad, y1 - h, x1 + pad, y1 + pad], fill=255)
    else:
        dm.rectangle([x0 - pad, y0 - pad, x1 + pad, y0 + h], fill=255)
    layer.putalpha(Image.composite(layer.getchannel('A'), Image.new('L', layer.size, 0), mask))
    return Image.alpha_composite(img.convert('RGBA'), layer).convert('RGB')


def highlight(img, box, p, color=SECOND):
    p = clamp(p)
    if p <= 0:
        return img
    x0, y0, x1, y1 = box
    x1 = x0 + (x1 - x0) * ease_out(p)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([x0, y0, x1, y1], radius=(y1 - y0) / 2, fill=rgba(color))
    return img


def counter(img, xy, value, size=200, digits=4, color=PRIMARY):
    """عدّاد: أرقام حقيقية في خانات ثابتة، بيقف على الرقم النهائي بالظبط."""
    f = F('SpaceGrotesk', size)
    cell_w = int(size * 0.66)
    dh = int(size * 1.02)
    total_w = cell_w * digits
    x0 = int(xy[0] - total_w / 2)
    y0 = int(xy[1] - dh / 2)
    s = str(max(0, int(round(value)))).zfill(digits)[-digits:]
    layer = Image.new('RGBA', img.size, (0, 0, 0, 0))
    for i, ch in enumerate(s):
        cell = Image.new('RGBA', (cell_w, dh), (0, 0, 0, 0))
        dc = ImageDraw.Draw(cell)
        dc.text((cell_w / 2, dh / 2), ch, font=f, fill=rgba(color), anchor='mm')
        layer.alpha_composite(cell, (x0 + i * cell_w, y0))
    return Image.alpha_composite(img.convert('RGBA'), layer).convert('RGB')


def channel_mark(img, label='ل', right_text=''):
    box = 46
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([W - 92, 26, W - 92 + box, 26 + box], radius=12,
                        outline=rgba(PRIMARY, 150), width=2)
    img = paste_text(img, (W - 92 + box / 2, 26 + box / 2), label, F('Lalezar', 30), PRIMARY)
    if right_text:
        img = paste_text(img, (96, 52), right_text, F('ReadexPro', 30), TEXT, anchor='lm', alpha=155)
    return img


# ---------- تقسيم النص على سطور ----------
BREAK_AFTER = ('…', '؟', '!', ':', '؛', '،', '.', '?', '،')


def wrap(txt, name, size, max_w, max_lines=3, min_size=34):
    """يقسّم النص لسطور بالكلمات (وبيفضّل القطع عند علامات الوقف) ويصغّر الخط."""
    words = txt.split()
    while True:
        f = F(name, size)
        lines, cur = [], ''
        for w in words:
            trial = (cur + ' ' + w).strip()
            fits = text_w(trial, f) <= max_w
            if fits or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = w
                continue
            if w.endswith(BREAK_AFTER) and text_w(cur, f) > max_w * 0.45:
                lines.append(cur)
                cur = ''
        if cur:
            lines.append(cur)
        if len(lines) <= max_lines or size <= min_size:
            if len(lines) > max_lines:
                # دمج الزيادة في آخر سطر
                head = lines[:max_lines - 1]
                tail = ' '.join(lines[max_lines - 1:])
                lines = head + [tail]
            return lines, f
        size -= 4


DIGITS = {'٠': '0', '١': '1', '٢': '2', '٣': '3', '٤': '4',
          '٥': '5', '٦': '6', '٧': '7', '٨': '8', '٩': '9'}
NUM_RE = re.compile(r'[0-9٠-٩][0-9٠-٩,٬\s\.]*[0-9٠-٩]|[0-9٠-٩]')


def find_number(txt):
    """أول رقم في الجملة، كنص لاتيني من غير فواصل."""
    for m in NUM_RE.finditer(txt):
        raw = ''.join(DIGITS.get(c, c) for c in m.group(0))
        raw = re.sub(r'[,٬\s]', '', raw).rstrip('.')
        if raw and len(raw) <= 9:
            return raw
    return None


# ---------- خطط المشاهد ----------
def plan(sents, title=''):
    """كل جملة -> مواصفات مشهد (نوع + سطور + رقم)."""
    specs = []
    for i, s in enumerate(sents):
        s = s.strip()
        if not s:
            continue
        num = find_number(s)
        if i == 0:
            kind = 'hook'
        elif num and len(num) >= 2:
            kind = 'number'
        else:
            kind = 'text'
        specs.append({'kind': kind, 'text': s, 'num': num if kind == 'number' else None})
    if not specs:
        return specs
    return specs


def scene_seconds(spec):
    """مدة المشهد من غير صوت: على قد طول النص."""
    words = len(spec['text'].split())
    d = 2.6 + 0.34 * words
    if spec['kind'] == 'number':
        d += 0.7
    if spec['kind'] == 'hook':
        d += 0.5
    return round(clamp(d, 3.0, 7.0), 2)


# ---------- المشاهد ----------
def bg_frame(bg_big, t, dur, zoom=0.05):
    """زوم/درفت بطيء على الخلفية (خلفية أكبر شوية وبنقصّ منها)."""
    k = 1 + zoom * ease_io(clamp(t / max(dur, 0.1)))
    bw, bh = bg_big.size
    cw, chh = int(W / k), int(H / k)
    cx, cy = (bw - cw) // 2, (bh - chh) // 2
    return bg_big.crop((cx, cy, cx + cw, cy + chh)).resize((W, H), Image.BILINEAR)


def scene_hook(spec, t, dur, bg_big, right_text=''):
    img = bg_frame(bg_big, t, dur, 0.06)
    card = (150, 210, W - 150, H - 150)
    img = glass(img, card, radius=44, alpha=30)
    lines, f = wrap(spec['text'], 'Lalezar', 132, card[2] - card[0] - 150, max_lines=3, min_size=62)
    total_h = len(lines) * int(text_h(f) * 0.92)
    y = (card[1] + card[3]) / 2 - total_h / 2 + text_h(f) * 0.46
    for i, ln in enumerate(lines):
        col = PRIMARY if i == len(lines) - 1 and len(lines) > 1 else TEXT
        img = mask_reveal(img, (W / 2, y + i * text_h(f) * 0.92), ln, f, col,
                          clamp((t - 0.18 - i * 0.16) / 0.55))
    rule_y = int(y + (len(lines) - 1) * text_h(f) * 0.92 + text_h(f) * 0.46 + 56)
    img = highlight(img, (W / 2 - 300, rule_y, W / 2 + 300, rule_y + 12),
                    clamp((t - 0.9) / 0.6), color=PRIMARY)
    return channel_mark(img, 'ل', right_text)


def scene_text(spec, t, dur, bg_big, right_text=''):
    img = bg_frame(bg_big, t, dur, 0.05)
    card = (170, 230, W - 170, H - 190)
    img = glass(img, card, radius=40, alpha=28)
    lines, f = wrap(spec['text'], 'Lalezar', 150, card[2] - card[0] - 140, max_lines=3, min_size=56)
    lh = int(text_h(f) * 0.95)
    total_h = len(lines) * lh
    y = (card[1] + card[3]) / 2 - total_h / 2 + lh * 0.5
    for i, ln in enumerate(lines):
        col = PRIMARY if i == len(lines) - 1 and len(lines) > 1 else TEXT
        img = mask_reveal(img, (W / 2, y + i * lh), ln, f, col,
                          clamp((t - 0.15 - i * 0.18) / 0.5))
    rule_y = int(y + (len(lines) - 1) * lh + lh * 0.5 + 52)
    rule_w = int(min(260, max(140, text_w(lines[-1], f) * 0.42)))
    img = highlight(img, (W / 2 - rule_w, rule_y, W / 2 + rule_w, rule_y + 12),
                    clamp((t - 0.75) / 0.5), color=PRIMARY)
    return channel_mark(img, 'ل', right_text)


def scene_number(spec, t, dur, bg_big, right_text=''):
    img = bg_frame(bg_big, t, dur, 0.05)
    card = (140, 200, W - 140, H - 130)
    img = glass(img, card, radius=44, alpha=30)
    lines, f = wrap(spec['text'], 'Lalezar', 108, card[2] - card[0] - 150, max_lines=2, min_size=54)
    lh = int(text_h(f) * 0.95)
    top = card[1] + 90
    for i, ln in enumerate(lines):
        img = mask_reveal(img, (W / 2, top + i * lh), ln, f, TEXT,
                          clamp((t - 0.15 - i * 0.15) / 0.5))
    num = spec.get('num') or '0'
    digits = max(2, len(num))
    val = int(num)
    p = clamp((t - 0.45) / max(1.2, dur * 0.45))
    rule_y = int(top + len(lines) * lh + 26)
    img = highlight(img, (W / 2 - 260, rule_y, W / 2 + 260, rule_y + 10),
                    clamp((t - dur * 0.18) / 0.5), color=PRIMARY)
    num_size = 190 if digits <= 4 else 150
    img = counter(img, (W / 2, rule_y + 40 + int(num_size * 0.52)), val * ease_io(p),
                  size=num_size, digits=digits)
    return channel_mark(img, 'ل', right_text)


def scene_intro(title, t, dur, bg_big):
    img = bg_frame(bg_big, t, dur, 0.04)
    img = blur_in(img, (W / 2, H / 2 - 90), 'زاد فيديو', F('Lalezar', 64), PRIMARY,
                  clamp((t - 0.05) / 0.4))
    lines, f = wrap(title or 'فيديو جديد', 'Lalezar', 120, W - 500, max_lines=2, min_size=56)
    lh = int(text_h(f) * 0.95)
    y = H / 2 + 40 - (len(lines) - 1) * lh / 2
    for i, ln in enumerate(lines):
        img = mask_reveal(img, (W / 2, y + i * lh), ln, f, TEXT,
                          clamp((t - 0.15 - i * 0.12) / 0.45))
    return img


def scene_outro(t, dur, bg_big):
    img = bg_frame(bg_big, t, dur, 0.03)
    img = blur_in(img, (W / 2, H / 2 - 30), 'زاد فيديو', F('Lalezar', 150), PRIMARY,
                  clamp((t - 0.05) / 0.5))
    img = paste_text(img, (W / 2, H / 2 + 110), 'منصة الفيديوهات', F('ReadexPro', 44), TEXT,
                     alpha=int(200 * clamp((t - 0.35) / 0.5)))
    return img


RENDERERS = {'hook': scene_hook, 'text': scene_text, 'number': scene_number}


# ---------- الرندر ----------
def _write_clip(frames_iter, out_path, w=W, h=H, fps=FPS):
    cmd = [FFMPEG, '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}',
           '-r', str(fps), '-i', '-', '-an', '-c:v', 'libx264', '-preset', 'veryfast',
           '-crf', '20', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(out_path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE)
    try:
        for fr in frames_iter:
            proc.stdin.write(fr.tobytes())
        proc.stdin.close()
    finally:
        err = proc.stderr.read()
        proc.wait()
    if proc.returncode != 0:
        raise RuntimeError('ffmpeg فشل: ' + err.decode('utf-8', 'ignore')[-400:])


def render_script(specs, out_path, title='', workdir=None, log=print, progress=None):
    """يرندر كل المشاهد + مقدمة + خاتمة، ويطلع mp4 واحد من غير صوت."""
    workdir = Path(workdir or tempfile.mkdtemp(prefix='tpl-'))
    workdir.mkdir(parents=True, exist_ok=True)
    seed = 7
    bg_big = make_bg(seed).resize((int(W * 1.12), int(H * 1.12)), Image.LANCZOS)
    right = (title or '')[:28]

    clips = []
    # مقدمة ٢ ثانية
    intro = workdir / 'c_intro.mp4'
    n = int(2.0 * FPS)
    _write_clip((scene_intro(title, i / FPS, 2.0, bg_big) for i in range(n)), intro)
    clips.append(intro)

    durs = []
    for i, sp in enumerate(specs):
        dur = scene_seconds(sp)
        durs.append(dur)
        fn = RENDERERS.get(sp['kind'], scene_text)
        clip = workdir / f'c{i:02d}.mp4'
        n = max(int(round(dur * FPS)), 30)
        _write_clip((fn(sp, j / FPS, dur, bg_big, right) for j in range(n)), clip)
        clips.append(clip)
        if progress:
            progress('render', 66 + int(24 * (i + 1) / len(specs)), f'بيرندر المشهد {i+1}/{len(specs)}')
        log(f'مشهد {i+1}/{len(specs)}: {sp["kind"]} — {dur}ث')

    outro = workdir / 'c_outro.mp4'
    n = int(2.2 * FPS)
    _write_clip((scene_outro(i / FPS, 2.2, bg_big) for i in range(n)), outro)
    clips.append(outro)

    lst = workdir / 'list.txt'
    lst.write_text(''.join(f"file '{c}'\n" for c in clips), encoding='utf-8')
    subprocess.run([FFMPEG, '-y', '-f', 'concat', '-safe', '0', '-i', str(lst),
                    '-c', 'copy', '-movflags', '+faststart', str(out_path)],
                   check=True, capture_output=True)
    total = 2.0 + sum(durs) + 2.2
    return {'duration': round(total, 1), 'scenes': len(specs), 'durs': durs}
