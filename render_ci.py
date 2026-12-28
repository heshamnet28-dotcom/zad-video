import json, os, re, shutil, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import pipeline
import textmode

idea = (os.environ.get('IDEA') or '').strip()
body = os.environ.get('ISSUE_BODY') or ''
issue = os.environ.get('ISSUE') or ''
voice = 'instinct'
m = re.search(r'voice:\s*(instinct|shakir|salma|hamed)', body)
if m:
    voice = m.group(1)

def log(x): print(x, flush=True)
def progress(stage, pct, label): print(f'[{stage} {pct}%] {label}', flush=True)

# وضع النص الكامل (صفحة test.html): كل جملة مشهد. بيرجع None لو ده مش وضع النص.
fixed = textmode.parse(idea, body, log)
style = (fixed or {}).get('style') or ('template' if fixed else 'images')
if fixed:
    idea = fixed['title']

if not idea:
    print('no idea'); sys.exit(1)

jid = 'v' + (issue or str(int(time.time())))

meta = pipeline.build(jid, idea, log, progress, voice=voice, fixed_script=fixed, style=style)

videos_dir = ROOT / 'videos'
videos_dir.mkdir(exist_ok=True)
shutil.copyfile(ROOT / 'public' / 'media' / jid / 'video.mp4', videos_dir / f'{jid}.mp4')

index = ROOT / ('videos_test.json' if style == 'template' else 'videos.json')
data = json.loads(index.read_text()) if index.exists() else {'videos': []}
data['videos'] = [v for v in data['videos'] if v.get('id') != jid]
data['videos'].insert(0, {
    'id': jid, 'title': meta['title'], 'idea': idea,
    'duration': meta['duration'], 'size_mb': meta['size_mb'],
    'voice': meta.get('voice_label') or '', 'voice_note': meta.get('voice_note') or '',
    'file': f'videos/{jid}.mp4', 'at': time.strftime('%Y-%m-%d %H:%M'), 'style': style,
})
index.write_text(json.dumps(data, ensure_ascii=False, indent=1))
(ROOT / 'last.json').write_text(json.dumps(meta, ensure_ascii=False))
print('DONE', json.dumps(meta, ensure_ascii=False))
