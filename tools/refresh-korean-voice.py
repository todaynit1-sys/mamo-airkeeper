"""Regenerate existing narration with a Korean voice; preserve caption keys."""
import asyncio
import hashlib
import json
import pathlib
import re
import subprocess
import shutil
import tempfile


ROOT = pathlib.Path(__file__).resolve().parents[1]
CACHE = ROOT.parent / '.voice-build'
VOICE = 'ko-KR-SunHiNeural'
RATE = '-3%'

def spoken(text):
    text = text.replace('1/3', '삼 분의 일')
    text = re.sub(r'(\d+(?:\.\d+)?)\s*㎏/㎠', r'제곱센티미터당 \1 킬로그램', text)
    text = re.sub(r'(\d+(?:\.\d+)?)\s*kgf/㎠', r'제곱센티미터당 \1 킬로그램힘', text)
    text = re.sub(r'(\d+(?:\.\d+)?)\s*m/s', r'초속 \1 미터', text)
    text = re.sub(r'(\d+(?:\.\d+)?)\s*m\b', r'\1 미터', text)
    for unit, name in [('㎡', '제곱미터'), ('㎥', '세제곱미터'), ('㎝', '센티미터'), ('㎞', '킬로미터')]:
        text = text.replace(unit, ' ' + name)
    text = re.sub(r'제(\d+)(조|항|호)', r'제 \1 \2 ', text)
    text = text.replace('→', ', 다음은 ').replace('·', ', ').replace('/', ', ')
    text = re.sub(r'(\d+)~(\d+)', r'\1에서 \2', text)
    text = text.replace('(', ', ').replace(')', ', ').replace(':', ', ')
    return re.sub(r'\s+', ' ', text).strip(' ,')

async def main():
    path = ROOT / 'app.js'
    html = path.read_text(encoding='utf-8')
    match = re.search(r'var AUD=(.*?);\s*\n', html)
    old = json.loads(match.group(1))
    captions = json.loads(subprocess.check_output(['node', str(ROOT / 'tools/list-narration.cjs')], encoding='utf-8'))
    sem = asyncio.Semaphore(4)
    existing = {}
    for caption, clip in old.items():
        file = ROOT / clip
        if file.is_file() and file.stat().st_size >= 1000:
            existing.setdefault(spoken(caption), clip)

    async def make(transcript):
        if transcript in existing:
            return existing[transcript]
        filename = hashlib.sha256((VOICE + RATE + transcript).encode()).hexdigest() + '.mp3'
        target = CACHE / filename
        async with sem:
            if not target.exists() or target.stat().st_size < 1000:
                import edge_tts

                CACHE.mkdir(exist_ok=True)
                with tempfile.TemporaryDirectory(dir=CACHE) as folder:
                    download = pathlib.Path(folder) / 'voice.mp3'
                    for attempt in range(3):
                        try:
                            await edge_tts.Communicate(transcript, VOICE, rate=RATE).save(str(download))
                            if download.stat().st_size < 1000:
                                raise ValueError('Empty narration')
                            download.replace(target)
                            break
                        except Exception:
                            if attempt == 2:
                                raise
                            await asyncio.sleep(2 * (attempt + 1))
        output = ROOT / 'assets/audio' / (hashlib.sha256(target.read_bytes()).hexdigest()[:24] + '.mp3')
        output.parent.mkdir(exist_ok=True)
        if not output.exists():
            shutil.copyfile(target, output)
        return output.relative_to(ROOT).as_posix()

    transcripts = {caption: spoken(caption) for caption in captions}
    distinct = dict.fromkeys(transcripts.values())
    paths = await asyncio.gather(*(make(transcript) for transcript in distinct))
    by_transcript = dict(zip(distinct, paths))
    clips = {caption: by_transcript[transcript] for caption, transcript in transcripts.items()}
    if clips != old:
        html = html[:match.start(1)] + json.dumps(clips, ensure_ascii=False, separators=(',', ':')) + html[match.end(1):]
        path.write_text(html, encoding='utf-8')
    print(f'{len(clips)} captions use {len(set(clips.values()))} audio files', flush=True)

if __name__ == '__main__':
    asyncio.run(main())
