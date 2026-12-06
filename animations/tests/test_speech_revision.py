"""Regressions for measured speech, new film selection and the changed clinical example."""
import copy
from fractions import Fraction as F
import hashlib
import importlib
import json
import math
from pathlib import Path
import wave

import numpy as np
import pytest

from core.films import film_for_slug, resolve_film
from core.frame_time import frame_count
from core.provenance import source_files_for_film
from core.speech_timeline import compile_timeline, prepare, protected_span
from core.story05 import story as test_model
from scripts.finalize_film import validate_segmented_tracks

ROOT = Path(__file__).resolve().parents[1]
test_model.__test__ = False


def pcm(text, directory):
    # Internal pauses and low-amplitude terminal consonants survive trimming.
    return np.array([0]*4000+[30]*12000+[0]*14000+[24]*95000+[0]*9000, dtype='<i2').tobytes()


def test_trim_keeps_quiet_speech_and_internal_pauses():
    data = pcm('',None)
    left, right = protected_span(data)
    assert (left,right) == (4000-960,4000+12000+14000+95000+1920)
    assert np.frombuffer(data[2*left:2*right],dtype='<i2')[13000] == 0
    with pytest.raises(ValueError,match='silent'):
        protected_span(bytes(1200))


@pytest.mark.parametrize('goal',[f'{i:02}' for i in range(1,7)])
def test_each_new_story_compiles_and_round_trips_without_synthesis(tmp_path,goal):
    film = resolve_film(goal,'clinical')
    previous = 2 if goal < '05' else 1
    assert film.slug.endswith(f'_v{previous+1}')
    assert film_for_slug(film.slug) == film
    assert film_for_slug(film.slug[:-1]+str(previous)).storyboard is None
    assert resolve_film(goal).cut == ('original' if goal < '05' else 'clinical')
    cues, timing = prepare(film,ROOT,tmp_path,pcm)
    record = json.loads((tmp_path/f'{film.slug}_narration_audio.json').read_text())
    tracks=[(tmp_path/f'{film.slug}.{ext}').read_text() for ext in ('srt','vtt')]
    validate_segmented_tracks(timing,record,tracks)
    for cue, speech in zip(cues[:-1], record['speech_intervals'][:-1],strict=True):
        assert 0 <= cue.end-speech['end'] < 1/15
    assert 1 <= cues[-1].end-record['speech_intervals'][-1]['end'] < 1+1/15
    assert frame_count(timing['duration_seconds'],30) == 2*timing['duration_frames']
    with wave.open(str(tmp_path/f'{film.slug}_narration.wav')) as wav:
        assert wav.getnframes() == timing['duration_frames']*3200
    assert prepare(film,ROOT,tmp_path,lambda *_:pytest.fail('resynthesized')) == (cues,timing)
    assert set(s['id'] for s in json.loads((ROOT/film.storyboard).read_text())) == {
        name[6:] for name in vars(importlib.import_module(f'scenes.{film.scene[:-3]}').RevisedClinicalFilm)
        if name.startswith('slide_')}
    files=source_files_for_film(ROOT,film.slug,film.scene,True)
    assert ROOT/film.storyboard in files and ROOT/film.fixture_path in files
    assert all(p.is_file() for p in files) and film.fixture_hash == hashlib.sha256((ROOT/film.fixture_path).read_bytes()).hexdigest()
    slides=json.loads((ROOT/film.storyboard).read_text())
    for fault in ('overlap','trimming','text','duration','voice','too_long'):
        bad = copy.deepcopy(record)
        changed = copy.deepcopy(slides)
        if fault=='overlap': bad['subtitle_intervals'][1]['start_sample']-=3200
        if fault=='trimming': bad['subtitle_intervals'][0]['trim_end']+=1
        if fault=='text': changed[0]['phrases'][0]+=' Extra.'
        if fault=='duration': bad['total_samples']+=3200
        if fault=='voice': bad['voice']='Different'
        if fault=='too_long': changed[0]['events']=[['overrun',1,400]]
        with pytest.raises(ValueError): compile_timeline(changed,bad)


def test_controlled_negative_and_positive_comparisons():
    film=resolve_film('05','clinical')
    path=ROOT/film.fixture_path
    fixture=json.loads(path.read_text())['goal_05']['profiles']
    profiles=test_model(path)['profiles']
    for row in fixture:
        profile=profiles[row['id']]
        se,sp=(F(row[k]['numerator'],row[k]['denominator']) for k in ('sensitivity','specificity'))
        plus,minus=se/(1-sp),(1-se)/sp
        for key,x in [('lr_positive',plus),('lr_negative',minus)]:
            assert F(row[key]['numerator'],row[key]['denominator']) == x
            assert profile[key] == pytest.approx(float(x),abs=1e-10,rel=0)
        for example, actual in zip(row['examples'],profile['examples'],strict=True):
            p=F(example['prior']['numerator'],example['prior']['denominator'])
            for name,rate in [('positive',plus),('negative',minus)]:
                odds=p/(1-p)*rate
                q=odds/(1+odds)
                ref=example['posterior_'+name]
                assert F(ref['numerator'],ref['denominator'])==q
                assert actual[name]==pytest.approx(float(q),abs=1e-10,rel=0)
        if 'counts' in row:
            totals=row['counts']
            for key,count in profile['counts'].items():
                assert totals[key]==count
            assert totals['disease_positive']==se*totals['disease_total']
            assert totals['no_disease_negative']==sp*totals['no_disease_total']
    a,d=profiles['A'],profiles['D']
    assert a['sensitivity']==d['sensitivity']==.99
    assert [p['counts']['disease_negative'] for p in (a,d)]==[1,1]
    assert [p['counts']['no_disease_negative'] for p in (a,d)]==[18,810]
    assert [f"{p['examples'][0]['negative']:.3%}" for p in (a,d)]==['5.263%','0.123%']
