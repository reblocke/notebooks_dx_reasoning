"""Resolve spoken slide boundaries from protected 48 kHz PCM sample indices."""
import hashlib
import json
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

from .cues import Cue, validate_cues
from .narration import digest, write_narrated_sidecars
from .subtitles import subtitle_rows
from .voice_config import VOICE, VOICE_RATE

SAMPLE_RATE = 48_000
GRID = 15
SAMPLES_PER_FRAME = SAMPLE_RATE // GRID
PHRASE_PAUSE = 7200  # 150 ms between spoken sentences on the same slide.
VERSION = 1


def ceil_frame(samples):
    return (samples + SAMPLES_PER_FRAME - 1) // SAMPLES_PER_FRAME


def protected_span(pcm):
    """Remove quiet edges only. Keep 20 ms before and 40 ms after audible samples."""
    signal = np.frombuffer(pcm, dtype='<i2').astype(np.int32)
    heard = np.flatnonzero(np.abs(signal) > 12)  # approximately -69 dBFS
    if not len(heard):
        raise ValueError('Synthesizer returned a silent phrase')
    return max(0, int(heard[0]) - 960), min(len(signal), int(heard[-1]) + 1 + 1920)


def synthesize(text, directory):
    part = Path(directory) / 'phrase.wav'
    subprocess.run(['/usr/bin/say', '-v', VOICE, '-r', str(VOICE_RATE),
                    '--file-format=WAVE', '--data-format=LEI16@48000', '-o', str(part), text],
                   check=True)
    with wave.open(str(part)) as audio:
        if (audio.getframerate(), audio.getsampwidth(), audio.getnchannels()) != (SAMPLE_RATE, 2, 1):
            raise ValueError('Synthesis did not produce 48 kHz mono PCM')
        return audio.readframes(audio.getnframes())


def phrase_identity(slides):
    return hashlib.sha256(json.dumps([(s['id'], s['phrases']) for s in slides],
                                     ensure_ascii=False).encode()).hexdigest()


def build_audio(slides, directory, filename, synth):
    rows, samples = [], 0
    with wave.open(str(filename), 'wb') as audio:
        audio.setparams((1, 2, SAMPLE_RATE, 0, 'NONE', ''))
        for index, slide in enumerate(slides):
            for number, phrase in enumerate(slide['phrases'], 1):
                pcm = synth(phrase, directory)
                left, right = protected_span(pcm)
                length = right - left
                audio.writeframesraw(pcm[2*left:2*right])
                rows.append(dict(beat_id=slide['id'], segment_id=f"{slide['id']}_{number:02}",
                                 text=phrase, source_samples=len(pcm)//2, trim_start=left,
                                 trim_end=len(pcm)//2-right, start_sample=samples,
                                 end_sample=samples+length, start=samples/SAMPLE_RATE,
                                 end=(samples+length)/SAMPLE_RATE))
                samples += length
                padding = PHRASE_PAUSE
                if number == len(slide['phrases']):
                    padding = ceil_frame(samples)*SAMPLES_PER_FRAME - samples
                    if index == len(slides)-1:
                        padding += SAMPLE_RATE
                audio.writeframesraw(bytes(2*padding))
                samples += padding
    speech = []
    for slide in slides:
        group = [row for row in rows if row['beat_id'] == slide['id']]
        speech.append(dict(beat_id=slide['id'], start=group[0]['start'], end=group[-1]['end']))
    return dict(version=VERSION, phrase_sha256=phrase_identity(slides), sample_rate=SAMPLE_RATE,
                audio_sha256=digest(filename), voice=VOICE, rate_wpm=VOICE_RATE,
                total_samples=samples, speech_intervals=speech, subtitle_intervals=rows)


def compile_timeline(slides, record):
    """Reconstruct cue, speech, event and review times without invoking a synthesizer."""
    if (record['version'], record['voice'], record['rate_wpm'], record['sample_rate'],
            record['phrase_sha256']) != (VERSION, VOICE, VOICE_RATE, SAMPLE_RATE, phrase_identity(slides)):
        raise ValueError('Existing audio does not match the authored speech or voice')
    cues, descriptions, events = [], [], []
    rows = iter(record['subtitle_intervals'])
    cursor = 0
    for index, slide in enumerate(slides):
        start_frame = cursor // SAMPLES_PER_FRAME
        parts = []
        for number, phrase in enumerate(slide['phrases'], 1):
            row = next(rows, None)
            if (row is None or row['text'] != phrase or row['beat_id'] != slide['id']
                    or row['segment_id'] != f"{slide['id']}_{number:02}" or row['start_sample'] != cursor):
                raise ValueError('Stale or missing measured phrase')
            length = row['end_sample'] - cursor
            if (length <= 0 or min(row['trim_start'], row['trim_end']) < 0
                    or length + row['trim_start'] + row['trim_end'] != row['source_samples']
                    or (row['start'], row['end']) != (cursor/SAMPLE_RATE, row['end_sample']/SAMPLE_RATE)):
                raise ValueError('Invalid protected speech interval')
            parts.append(row)
            cursor = row['end_sample'] + PHRASE_PAUSE
        if not parts:
            raise ValueError('A slide needs spoken phrases')
        cut_frame = ceil_frame(parts[-1]['end_sample'])
        end_frame = cut_frame + (GRID if index == len(slides)-1 else 0)
        cue = Cue(slide['id'], start_frame/GRID, end_frame/GRID, slide['caption'], ' '.join(slide['phrases']))
        cues.append(cue)
        previous = start_frame
        for name, phrase, frames in slide.get('events', []):
            if not 1 <= phrase <= len(parts) or not isinstance(frames, int) or frames < 1:
                raise ValueError(f'Invalid event {name}')
            first = ceil_frame(parts[phrase-1]['start_sample'])
            last = first + frames
            if first < previous or last*SAMPLES_PER_FRAME > parts[phrase-1]['end_sample']:
                raise ValueError(f'{name} does not fit its spoken phrase')
            events.append(dict(id=name, beat_id=cue.beat_id, start_frame=first, end_frame=last,
                               start=first/GRID, settled=last/GRID))
            previous = last
        descriptions.append(dict(**vars(cue), title=slide['title'], start_frame=start_frame,
                                 end_frame=end_frame, narration_start=parts[0]['start'],
                                 narration_end=parts[-1]['end'], caption_fully_visible_at=cue.start,
                                 caption_visible_end=cue.end, review_time=(cut_frame-1)/GRID))
        cursor = end_frame*SAMPLES_PER_FRAME
    if next(rows, None) is not None or cursor != record['total_samples']:
        raise ValueError('Narration duration or phrase count disagrees')
    if len({e['id'] for e in events}) != len(events):
        raise ValueError('Duplicate event IDs')
    validate_cues(cues, cursor/SAMPLE_RATE)
    subtitle_rows(cues, record)
    return cues, dict(speech_timeline_version=VERSION, grid_fps=GRID, duration_frames=cursor//SAMPLES_PER_FRAME,
                      duration_seconds=cursor/SAMPLE_RATE, final_hold_seconds=1, audio_expected=True,
                      cues=descriptions, events=events, subtitle_intervals=record['subtitle_intervals'])


def prepare(film, root, output, synth=synthesize, *, slides=None):
    if slides is None:
        slides = json.loads((root / film.storyboard).read_text())
    audio = output / f'{film.slug}_narration.wav'
    receipt = output / f'{film.slug}_narration_audio.json'
    if audio.exists() or receipt.exists():
        if not (audio.is_file() and receipt.is_file()):
            raise ValueError('Incomplete narration. Archive the candidate before resuming.')
        record = json.loads(receipt.read_text())
        if record['audio_sha256'] != digest(audio):
            raise ValueError('Existing narration WAV has changed')
        cues, timing = compile_timeline(slides, record)
    else:
        with tempfile.TemporaryDirectory(dir=output, prefix='synthesis-') as folder:
            wav = Path(folder) / 'narration.wav'
            record = build_audio(slides, folder, wav, synth)
            cues, timing = compile_timeline(slides, record)
            (Path(folder)/'receipt.json').write_text(json.dumps(record, indent=2)+'\n')
            wav.replace(audio)
            (Path(folder)/'receipt.json').replace(receipt)
    with wave.open(str(audio)) as wav:
        if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth(), wav.getnframes()) != (
                SAMPLE_RATE, 1, 2, record['total_samples']):
            raise ValueError('Recorded sample count or format does not match the narration WAV')
    write_narrated_sidecars(cues, record, output, film.slug)
    (output / f'{film.slug}_timing.json').write_text(json.dumps(timing, indent=2)+'\n')
    return cues, timing
