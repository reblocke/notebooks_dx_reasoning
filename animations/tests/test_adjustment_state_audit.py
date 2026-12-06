"""Exercise the state auditor on actual Manim marks for CA-06 and CA-18."""
from copy import deepcopy
import json
from pathlib import Path

import pytest
from manim import tempconfig

from core.adjustment_exhibits import exhibit
from core.films import resolve_film
from core.provenance import capture_render_sources, digest, input_names
from scripts import verify_adjustment_states


@pytest.fixture(scope='module')
def plotted_states(tmp_path_factory):
    events = ['CA-06_bp_scatter', 'CA-06_bp_diagonal', 'CA-06_bp_slope',
              'CA-18_std_grid', 'CA-18_std_means']
    with tempconfig({'media_dir': str(tmp_path_factory.mktemp('manim'))}):
        return [
            dict(event=event, frame15=i, participants=exhibit(event.split('_', 1)[1]).participants,
                 quantities={}, labels=[])
            for i, event in enumerate(events, start=1)
        ]


def audit_marks(tmp_path, states):
    film = resolve_film('07')
    folder = tmp_path / film.slug
    folder.mkdir()
    for name in input_names(film.slug, True):
        (folder / name).write_text('test input')
    timing = {'events': [{'id': s['event'], 'end_frame': s['frame15']} for s in states]}
    (folder / f'{film.slug}_timing.json').write_text(json.dumps(timing))
    binding = capture_render_sources(Path(__file__).resolve().parents[1], folder, film.slug,
                                     film.scene, True, 'preview')
    movie = folder / f'{film.slug}_preview.mp4'
    movie.write_bytes(b'test movie')
    plotted = folder / f'{movie.stem}_states.json'
    plotted.write_text(json.dumps(states))
    storage = dict(render_sources=binding, video_sha256=digest(movie), scene_states_sha256=digest(plotted))
    (folder / f'{movie.stem}_storage.json').write_text(json.dumps(storage))
    return verify_adjustment_states.audit(folder, 'preview')


def test_audit_checks_all_scatter_and_standardized_marks(tmp_path, plotted_states):
    result = audit_marks(tmp_path, plotted_states)
    assert (result['status'], result['checked_states'], result['participant_marks']) == ('passed', 5, 112)


@pytest.mark.parametrize('event,field,wrong', [
    ('CA-06_bp_scatter', 'point', [999, 0]),
    ('CA-06_bp_diagonal', 'value', 999),
    ('CA-06_bp_slope', 'arm', 1),
    ('CA-18_std_grid', 'value', 999),
    ('CA-18_std_means', 'point', [0, 999]),
    ('CA-18_std_grid', 'arm', 1),  # Duplicates the first participant's treatment prediction.
    ('CA-06_bp_slope', 'id', 2),
])
def test_audit_rejects_corrupt_marks_even_when_storage_hash_matches(tmp_path, plotted_states, event, field, wrong):
    states = deepcopy(plotted_states)
    state = next(s for s in states if s['event'] == event)
    state['participants'][0][field] = wrong
    with pytest.raises((ValueError, AssertionError), match=event):
        audit_marks(tmp_path, states)


def test_failed_reaudit_replaces_a_previous_passing_receipt(tmp_path, monkeypatch):
    path = tmp_path / f'{tmp_path.name}_final_state_audit.json'
    path.write_text(json.dumps({'status': 'passed'}))

    def fail(folder, quality):
        assert json.loads(path.read_text())['status'] == 'pending'
        raise ValueError('incorrect plotted position')

    monkeypatch.setattr(verify_adjustment_states, 'audit', fail)
    with pytest.raises(ValueError, match='plotted position'):
        verify_adjustment_states.write_audit(tmp_path, 'final')
    assert json.loads(path.read_text())['status'] == 'failed'
