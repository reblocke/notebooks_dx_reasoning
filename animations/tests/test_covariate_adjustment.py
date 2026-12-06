"""Contract between the supplied packet, production estimates, and film selections."""

import csv
from dataclasses import replace
from itertools import combinations
import json
from pathlib import Path
import wave

import numpy as np
import pytest

from core.films import resolve_film, film_for_slug
from core.provenance import source_files_for_film, digest
from core.speech_timeline import GRID, SAMPLE_RATE, SAMPLES_PER_FRAME
from core.story07 import (
    COUNTER,
    DATA,
    DEMO,
    HEIGHT_DEMO,
    METHODS,
    allocation_estimates,
    binary_example,
    cohort,
    compare,
    distribution,
    forecast,
    interval,
    truth,
    untreated_sd,
    validate_fixtures,
)
from core.story07_clinical import scene_range, selection_slug, prepare_selection
from scripts.finalize_film import validate_segmented_tracks


ROOT = Path(__file__).resolve().parents[1]
EXPECTED = json.loads((DATA / 'expected_results.json').read_text())
REF_METHOD = dict(raw='raw', single='m1', rich='m2', reverse='mbad')


@pytest.mark.parametrize('example,assignment', [('height', HEIGHT_DEMO), ('bp', DEMO)])
def test_production_rows_scores_and_every_assignment(example, assignment):
    validate_fixtures()
    people = cohort(example)
    with (DATA / f'{example}_participants.csv').open() as stream:
        supplied = list(csv.DictReader(stream))
    assert [p.id for p in people] == list(range(1, len(people) + 1))
    for mode, ref in REF_METHOD.items():
        scores = [forecast(example, p.x, p.z, mode) for p in people]
        np.testing.assert_allclose(
            scores, [0 if mode == 'raw' else float(r[ref]) for r in supplied], atol=1e-10
        )
        estimates = distribution(example, mode)
        target = EXPECTED[example]['enumeration'][ref]
        assert len(estimates) == target['n']
        for val, key in [
            (estimates.mean(), 'mean'),
            (estimates.var(), 'variance'),
            (estimates.min(), 'min'),
            (estimates.max(), 'max'),
        ]:
            assert val == pytest.approx(target[key], abs=1e-8)
        np.testing.assert_allclose(estimates + estimates[::-1], 2 * truth(example), atol=1e-9)
        result = compare(example, assignment, mode)
        selected = EXPECTED[example]['demo'][ref]
        for field, key in [
            ('observed', 'observed_difference'),
            ('residual', 'delta'),
            ('score', 'predicted_difference'),
        ]:
            assert result.difference(field) == pytest.approx(selected[key], abs=1e-8)
        assert result.difference('residual') == pytest.approx(
            result.difference('observed') - result.difference('score')
        )
        if example == 'bp':
            assert untreated_sd(example, mode) ** 2 == pytest.approx(
                EXPECTED['bp']['residual_sample_variance'][ref]
            )
            c, t = result.standardize()
            for grid, key in [(c, 'standardized_control'), (t, 'standardized_treatment')]:
                assert len(grid) == len(people) and grid.mean() == pytest.approx(selected[key])
            assert t.mean() - c.mean() == pytest.approx(result.difference('residual'))


def test_counterexample_heterogeneity_and_secondary_examples():
    assert list(COUNTER) == EXPECTED['bp']['counter_ids'] and list(DEMO) == EXPECTED['bp']['demo_ids']
    raw = compare('bp', COUNTER, 'raw')
    rich = compare('bp', COUNTER, 'rich')
    assert abs(raw.difference('residual') + 5) < abs(rich.difference('residual') + 5)
    people = tuple(replace(p, y1=p.y0 - 5 + 0.1 * (p.x - 145)) for p in cohort('bp'))
    tau = np.mean([p.y1 - p.y0 for p in people])
    for method, ref in REF_METHOD.items():
        s = np.array([forecast('bp', p.x, p.z, method) for p in people])
        estimates = allocation_estimates(people, s)
        assert estimates.mean() == pytest.approx(tau)
        assert estimates.var() == pytest.approx(
            EXPECTED['bp']['heterogeneous_effect_test'][ref]['variance']
        )
        se, ci = interval(method)
        assert ci == pytest.approx(EXPECTED['large_trial'][ref]['ci'])
        assert se == pytest.approx(EXPECTED['large_trial'][ref]['se'])
    control, treat, cond, marg = binary_example()
    expected = EXPECTED['binary']
    assert list(treat) == pytest.approx(expected['p1'])
    assert (treat / (1 - treat)) / (control / (1 - control)) == pytest.approx([cond, cond])
    assert marg == pytest.approx(expected['marginal_or']) and abs(marg - cond) > 0.08
    assert treat.mean() - control.mean() == pytest.approx(expected['rd'])


def test_scalar_assignments_match_vectorized_distribution_at_each_illustrated_mask():
    for ex, shown in [
        ('height', [HEIGHT_DEMO, (1, 3, 5, 7)]),
        ('bp', [DEMO, COUNTER, tuple(i for i in range(1, 17) if i not in DEMO)]),
    ]:
        ids = tuple(p.id for p in cohort(ex))
        masks = list(combinations(ids, len(ids) // 2))
        for assignment in shown:
            for method in METHODS:
                trial = compare(ex, assignment, method)
                assert distribution(ex, method)[masks.index(assignment)] == pytest.approx(
                    trial.difference('residual'), abs=1e-9
                )
                expected_y = [p.y1 if p.id in assignment else p.y0 for p in cohort(ex)]
                np.testing.assert_array_equal(trial.observed, expected_y)
    with pytest.raises(ValueError):
        compare('bp', (1, 1, 2, 2, 3, 3, 4, 4), 'rich')


def test_goal_routes_and_frozen_inputs():
    film = resolve_film('07')
    assert film.narrated
    with pytest.raises(ValueError):
        resolve_film('07', 'original')
    for bad in ['CA-00', 'CA-23', 'CA-14..CA-09', 'CA-5', '01', 'CA-03,CA-05']:
        with pytest.raises(ValueError):
            scene_range(bad)
    for spec in ['CA-01', 'CA-09..CA-14', 'CA-22', None]:
        slug = selection_slug(film, spec)
        assert film_for_slug(slug) == film
        files = source_files_for_film(ROOT, slug, film.scene, True)
        assert all(f.is_file() for f in files)
        assert DATA / 'height_participants.csv' in files and DATA / 'bp_participants.csv' in files
        assert ROOT / 'scripts/verify_adjustment_states.py' in files
    assert digest(ROOT / film.fixture_path) == film.fixture_hash


def test_clip_uses_exact_master_pcm_positions_and_subtitles(tmp_path, monkeypatch):
    from core import story07_clinical as story
    from core.speech_timeline import prepare

    # Deterministic synthetic speech for CI hosts without a macOS speech engine.
    pcm = np.full(2 * SAMPLE_RATE, 100, dtype='<i2').tobytes()

    def prepare_fake(film, root, output, *, slides):
        return prepare(film, root, output, lambda text, folder: pcm, slides=slides)

    monkeypatch.setattr(story, 'prepare', prepare_fake)
    film = resolve_film('07')
    cues, clip = prepare_selection(ROOT, tmp_path, film, 'CA-09..CA-14')
    name = selection_slug(film, 'CA-09..CA-14')
    out = tmp_path / name
    master = tmp_path / (film.slug + '_speech')
    assert len(cues) == 6 and cues[0].start == 0 and clip['entry_view'] == 'bp_rich_spread'
    assert clip['duration_frames'] / GRID == cues[-1].end
    record = json.loads((out / f'{name}_narration_audio.json').read_text())
    validate_segmented_tracks(
        clip, record, [(out / f'{name}.{ext}').read_text() for ext in ('srt', 'vtt')]
    )
    with wave.open(str(master / f'{film.slug}_narration.wav')) as full, wave.open(
        str(out / f'{name}_narration.wav')
    ) as selected:
        full.setpos(clip['master_start_frame'] * SAMPLES_PER_FRAME)
        assert selected.readframes(selected.getnframes()) == full.readframes(
            clip['duration_frames'] * SAMPLES_PER_FRAME
        )
    assert all(0 <= e['start_frame'] < e['end_frame'] <= clip['duration_frames'] for e in clip['events'])


def test_repeated_render_preserves_a_finalized_delivery(tmp_path, monkeypatch):
    import sys
    import render

    film = resolve_film('07')
    folder = tmp_path / 'output' / film.slug
    folder.mkdir(parents=True)
    manifest = folder / f'{film.slug}_manifest.json'
    manifest.write_text('accepted candidate')
    monkeypatch.setattr(render, 'ROOT', tmp_path)
    monkeypatch.setattr(sys, 'argv', ['render.py', '--goal', '07', '--quality', 'final'])
    monkeypatch.setattr(render, 'render', lambda *args: pytest.fail('overwrote an accepted film'))
    with pytest.raises(ValueError, match='finalized'):
        render.main()
    assert manifest.read_text() == 'accepted candidate'


@pytest.mark.parametrize('quality', ['preview', 'final'])
@pytest.mark.parametrize('index', ['chapter_verification.json', 'chapters.md'])
def test_finalized_master_protects_only_its_indexed_chapter_folders(tmp_path, monkeypatch, quality, index):
    import sys
    import render

    film = resolve_film('07')
    output = tmp_path / 'output'
    master = output / film.slug
    master.mkdir(parents=True)
    (master / f'{film.slug}_manifest.json').write_text('{}')
    slug = selection_slug(film, 'CA-09')
    chapter = output / slug
    chapter.mkdir()
    movie = chapter / f'{slug}_preview.mp4'
    movie.write_bytes(b'accepted chapter')
    link = movie.relative_to(output)
    if index == 'chapters.md':
        (master / index).write_text(f'| CA-09 | [Chapter nine](../{link}) | 30 s |')
    else:
        (master / index).write_text(json.dumps([{'id': 'CA-09', 'mp4': str(link), 'sha256': digest(movie)}]))

    monkeypatch.setattr(render, 'ROOT', tmp_path)
    calls = []
    monkeypatch.setattr(render, 'render', lambda args, film, slug: calls.append(slug))
    monkeypatch.setattr(sys, 'argv', ['render.py', '--goal', '07', '--quality', quality,
                                    '--scene', 'CA-09'])
    with pytest.raises(ValueError, match='finalized'):
        render.main()
    assert calls == []
    assert movie.read_bytes() == b'accepted chapter'

    sys.argv[-1] = 'CA-09..CA-14'
    render.main()
    assert calls == [selection_slug(film, 'CA-09..CA-14')]


def test_lock_excludes_two_writers_for_the_same_selection(tmp_path):
    import fcntl
    from core.story07_clinical import output_lock

    with output_lock(tmp_path, 'selected'):
        with (tmp_path / '.locks/selected.lock').open('a') as other:
            with pytest.raises(BlockingIOError):
                fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with output_lock(tmp_path, 'independent'):
            pass
    with (tmp_path / '.locks/selected.lock').open('a') as other:
        fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
