"""Build standalone selections by slicing one measured, full-film speech clock."""

from contextlib import contextmanager
import json
from pathlib import Path
import re
import tempfile
import wave

from .cues import Cue
from .narration import digest, write_narrated_sidecars
from .speech_timeline import GRID, SAMPLE_RATE, SAMPLES_PER_FRAME, prepare
from .story07 import validate_fixtures


@contextmanager
def output_lock(output_root, name):
    """Serialize writers of a shared narration or a particular deliverable."""
    import fcntl

    locks = output_root / '.locks'
    locks.mkdir(parents=True, exist_ok=True)
    with (locks / (name + '.lock')).open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def scene_range(selector):
    if selector is None:
        return 1, 22
    match = re.fullmatch(r'CA-(\d{2})(?:\.\.CA-(\d{2}))?', selector)
    if match:
        first = int(match[1])
        last = int(match[2] or match[1])
        if 1 <= first <= last <= 22:
            return first, last
    raise ValueError('Select CA-01 through CA-22, or an ascending range such as CA-09..CA-14')


def selection_slug(film, selector):
    first, last = scene_range(selector)
    if (first, last) == (1, 22):
        return film.slug
    end = f'_CA-{last:02}' if first != last else ''
    return f'{film.slug}__CA-{first:02}{end}'


def require_writable_selection(output_root, film, slug):
    selected = output_root / slug
    if (selected / f'{slug}_manifest.json').exists():
        raise ValueError('This film is finalized. Preserve that package before a new render.')
    master = output_root / film.slug
    if not (master / f'{film.slug}_manifest.json').is_file():
        return
    # Both qualities regenerate shared narration, timing and caption files in this folder.
    directory = selected.resolve()
    index = master / 'chapter_verification.json'
    indexed = index.is_file() and any(
        (output_root / chapter['mp4']).parent.resolve().is_relative_to(directory)
        for chapter in json.loads(index.read_text())
    )
    page = master / 'chapters.md'
    if indexed or (page.is_file() and f'](../{slug}/' in page.read_text()):
        raise ValueError(f'{slug} belongs to the finalized chapter index. Use a separate output directory.')


def storyboard(root):
    chapters = json.loads((root / 'stories/07.json').read_text())
    if [c['id'] for c in chapters] != [f'CA-{i:02}' for i in range(1, 23)]:
        raise ValueError('The storyboard must contain CA-01 through CA-22 in order')
    slides = []
    for c in chapters:
        phrases, events = [], []
        for beat in c['beats']:
            view = beat['view']
            frames = 24 if view.endswith('_res') else 12
            events.append([f"{c['id']}_{view}", len(phrases) + 1, frames])
            phrases.extend(beat['speech'])
        slides.append(
            dict(id=c['id'], title=c['title'], caption=c['caption'], phrases=phrases, events=events)
        )
    return slides


def clip_record(master, ids, origin, end, audio):
    def shift(row):
        return {
            **row,
            'start': (row['start_sample'] - origin) / SAMPLE_RATE,
            'end': (row['end_sample'] - origin) / SAMPLE_RATE,
            'start_sample': row['start_sample'] - origin,
            'end_sample': row['end_sample'] - origin,
        }

    rows = [shift(r) for r in master['subtitle_intervals'] if r['beat_id'] in ids]
    speech = []
    for ident in ids:
        parts = [p for p in rows if p['beat_id'] == ident]
        speech.append(dict(beat_id=ident, start=parts[0]['start'], end=parts[-1]['end']))
    return {
        **master,
        'master_audio_sha256': master['audio_sha256'],
        'master_start_sample': origin,
        'total_samples': end - origin,
        'audio_sha256': digest(audio),
        'speech_intervals': speech,
        'subtitle_intervals': rows,
    }


def prepare_selection(root, output_root, film, selector):
    validate_fixtures(root / 'data/covariate_adjustment')
    first, last = scene_range(selector)
    slug = selection_slug(film, selector)
    # The full track is shared by every clip. Keep it outside the delivery folder.
    master_dir = output_root / (film.slug + '_speech')
    master_dir.mkdir(parents=True, exist_ok=True)
    slides = storyboard(root)
    with output_lock(output_root, film.slug + '_speech'):
        _, timing = prepare(film, root, master_dir, slides=slides)
        master = json.loads((master_dir / f'{film.slug}_narration_audio.json').read_text())
    selected = timing['cues'][first - 1 : last]
    ids = [c['beat_id'] for c in selected]
    start_frame, end_frame = selected[0]['start_frame'], selected[-1]['end_frame']
    origin, end = start_frame * SAMPLES_PER_FRAME, end_frame * SAMPLES_PER_FRAME
    output = output_root / slug
    output.mkdir(parents=True, exist_ok=True)
    audio = output / f'{slug}_narration.wav'
    # A clip is PCM cut exactly on common 15/30 fps frame boundaries.
    with tempfile.TemporaryDirectory(dir=output) as folder:
        candidate = Path(folder) / 'clip.wav'
        with wave.open(str(master_dir / f'{film.slug}_narration.wav')) as src:
            src.setpos(origin)
            with wave.open(str(candidate), 'wb') as dst:
                dst.setparams(src.getparams())
                dst.writeframes(src.readframes(end - origin))
        record = clip_record(master, ids, origin, end, candidate)
        if audio.exists() and digest(audio) != record['audio_sha256']:
            raise ValueError(
                'Existing clip has different speech. Preserve the previous candidate first.'
            )
        candidate.replace(audio)
    (output / f'{slug}_narration_audio.json').write_text(json.dumps(record, indent=2) + '\n')

    cues, descriptions = [], []
    for c, speech in zip(selected, record['speech_intervals']):
        a, b = c['start_frame'] - start_frame, c['end_frame'] - start_frame
        cue = Cue(c['beat_id'], a / GRID, b / GRID, c['caption'], c['narration'])
        cues.append(cue)
        descriptions.append(
            dict(
                **vars(cue),
                title=c['title'],
                start_frame=a,
                end_frame=b,
                narration_start=speech['start'],
                narration_end=speech['end'],
                review_time=(b - 2) / GRID,
            )
        )
    events = []
    for e in timing['events']:
        if e['beat_id'] in ids:
            a, b = e['start_frame'] - start_frame, e['end_frame'] - start_frame
            events.append(
                dict(
                    **{k: e[k] for k in ('id', 'beat_id')},
                    start_frame=a,
                    end_frame=b,
                    start=a / GRID,
                    settled=b / GRID,
                )
            )
    write_narrated_sidecars(cues, record, output, slug)
    script = output / f'{slug}_narration.md'
    with script.open('a') as f:
        f.write('\n' + (root / 'stories/07_notes.md').read_text())
    clip = dict(
        duration_frames=end_frame - start_frame,
        duration_seconds=(end_frame - start_frame) / GRID,
        master_start_frame=start_frame,
        final_hold_seconds=int(last == 22),
        audio_expected=True,
        embedded_captions=True,
        cues=descriptions,
        events=events,
        subtitle_intervals=record['subtitle_intervals'],
        entry_view=(slides[first - 2]['events'][-1][0].split('_', 1)[1] if first > 1 else None),
    )
    (output / f'{slug}_timing.json').write_text(json.dumps(clip, indent=2) + '\n')
    return cues, clip
