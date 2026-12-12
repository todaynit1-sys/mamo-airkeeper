"""Import pre-recorded Korean narration and share clips for identical spoken text."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path, help='JSON object mapping displayed captions to MP3 files')
    parser.add_argument('--replace-all', action='store_true', help='Require a new recording for every spoken line')
    args = parser.parse_args()
    manifest = args.manifest.resolve()
    recordings = json.loads(manifest.read_text(encoding='utf-8-sig'))

    app = ROOT / 'app.js'
    source = app.read_text(encoding='utf-8')
    match = re.search(r'^var AUD=(.*);$', source, re.M)
    existing = json.loads(match.group(1))
    lines = json.loads(subprocess.check_output(
        ['node', str(ROOT / 'tools/list-narration.cjs'), '--spoken'], encoding='utf-8'))
    known = dict(lines)
    unknown = set(recordings) - known.keys()
    if unknown:
        parser.error('Unknown caption in manifest: ' + next(iter(sorted(unknown))))

    spoken_to_path = {}
    for caption, name in recordings.items():
        recording = (manifest.parent / name).read_bytes()
        if len(recording) < 1000 or Path(name).suffix.lower() != '.mp3':
            parser.error(f'Invalid recording for {caption}')
        filename = hashlib.sha256(recording).hexdigest()[:24] + '.mp3'
        spoken_to_path.setdefault(known[caption], (f'assets/audio/{filename}', recording))

    if not args.replace_all:
        for caption, spoken in lines:
            if caption in existing and (ROOT / existing[caption]).is_file():
                spoken_to_path.setdefault(spoken, (existing[caption], None))

    missing = [caption for caption, line in lines if line not in spoken_to_path]
    if missing:
        parser.error(f'{len(missing)} captions are missing audio. First: {missing[0]}')

    for path, recording in spoken_to_path.values():
        output = ROOT / path
        if recording is not None and not output.exists():
            output.write_bytes(recording)

    clips = {caption: spoken_to_path[spoken][0] for caption, spoken in lines}
    if clips != existing:
        mapping = json.dumps(clips, ensure_ascii=False, separators=(',', ':'))
        app.write_text(source[:match.start(1)] + mapping + source[match.end(1):], encoding='utf-8')
    print(f'{len(clips)} captions use {len(set(clips.values()))} audio files')


if __name__ == '__main__':
    main()
