"""Audit the settled objects emitted by a goal 07 render against its frozen CSVs."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.films import film_for_slug
from core.provenance import verify_render_sources


STATE_AUDIT_VERSION = 2


def check_labels(labels):
    for i, label in enumerate(labels):
        left, bottom, right, top = label['box']
        if left < -6.70 or right > 6.70 or bottom < -2.87 or top > 3.94:
            raise ValueError(f"Label outside the caption-safe composition: {label['text']}")
        for other in labels[i + 1 :]:
            l, b, r, t = other['box']
            if min(right, r) - max(left, l) > 0.035 and min(top, t) - max(bottom, b) > 0.035:
                raise ValueError(f"Overlapping labels: {label['text']} / {other['text']}")


def check_cohort(state, rows, expected_arm):
    measures = state['quantities']
    ids = [int(row['id']) for row in rows]
    arm = measures['assignment']
    if sorted(arm) != sorted(expected_arm):
        raise ValueError('Participant assignment differs from the teaching allocation')
    scores = {'single': 'm1', 'rich': 'm2', 'reverse': 'mbad'}
    method = measures['method']
    score = np.array([0 if method == 'raw' else float(row[scores[method]]) for row in rows])
    y = np.array([float(row['y1' if i in arm else 'y0']) for i, row in zip(ids, rows)])
    raw = np.array([float(row['x']) for row in rows])
    for key, expected in [('observed', y), ('forecast', score), ('residual', y - score)]:
        np.testing.assert_allclose(measures[key], expected, rtol=0, atol=1e-8)
    series = {
        'observed': y,
        'paired': y,
        'residual': y - score,
        'baseline': raw,
        'stable': raw,
        'scores': score,
    }
    reference = {'residual': np.zeros(len(rows)), 'paired': score, 'stable': raw}
    mode = measures['shown']
    expected_kinds = {mode}
    if mode in reference:
        expected_kinds.add('reference')
    if {p['kind'] for p in state['participants']} != expected_kinds:
        raise ValueError('Missing participant or reference layer')
    lo, hi = measures['scale']
    for kind in expected_kinds:
        dots = [p for p in state['participants'] if p['kind'] == kind]
        if [p['id'] for p in dots] != ids:
            raise ValueError('Lost or reordered participant IDs')
        values = reference[mode] if kind == 'reference' else series[kind]
        np.testing.assert_allclose([p['value'] for p in dots], values, rtol=0, atol=1e-8)
        np.testing.assert_allclose(
            [p['point'][1] for p in dots], -1.25 + 2.90 * (values - lo) / (hi - lo), rtol=0, atol=1e-8
        )
        np.testing.assert_allclose(
            [p['point'][0] for p in dots], np.linspace(-5.30, 2.07, len(rows)), rtol=0, atol=1e-8
        )
        for p in dots:
            if p['arm'] is not None and p['arm'] != int(p['id'] in arm):
                raise ValueError('Marker arm differs from the plotted allocation')


def check_marks(state, kind, expected):
    """Check each (participant, arm) once against its value and plotted x/y."""
    event = state['event']
    for mark in state['participants']:
        key = (mark['id'], mark['arm'])
        if mark['kind'] != kind or key not in expected:
            raise ValueError(f'{event}: unexpected or duplicate {kind} mark {key}')
        np.testing.assert_allclose(
            [mark['value'], *mark['point']], expected.pop(key), rtol=0, atol=1e-8,
            equal_nan=False, err_msg=f'{event}: incorrect {kind} value or position for {key}',
        )
    if expected:
        raise ValueError(f'{event}: missing {kind} marks for {list(expected)}')


def check_scatter(state, rows):
    expected = {}
    for row in rows:
        baseline, untreated = float(row['x']), float(row['y0'])
        x = -5.64 + (baseline - 100) * 7.56 / 90
        y = -1.28 + (untreated - 100) * 3.02 / 90
        expected[int(row['id']), None] = (untreated, x, y)
    check_marks(state, 'synthetic y0', expected)


def check_standardized(state, rows, treated_ids):
    # Apply each observed arm's mean residual to every participant's frozen rich forecast.
    residuals = [[], []]
    for row in rows:
        assigned = int(row['id']) in treated_ids
        observed = float(row['y1'] if assigned else row['y0'])
        residuals[assigned].append(observed - float(row['m2']))
    offsets = [np.mean(values) for values in residuals]
    expected = {}
    for row, x in zip(rows, np.linspace(-5.10, 2.07, len(rows))):
        for arm, offset in enumerate(offsets):
            value = float(row['m2']) + offset
            y = -1.28 + (value - 105) * 3.12 / 70
            expected[int(row['id']), arm] = (value, x, y)
    check_marks(state, 'standardized prediction', expected)


def audit(folder, quality):
    slug = folder.name
    tag = 'preview' if quality == 'preview' else '1080p30'
    movie = folder / f'{slug}_{tag}.mp4'
    storage = json.loads((folder / f'{slug}_{tag}_storage.json').read_text())
    states_path = folder / f'{slug}_{tag}_states.json'
    state_bytes = states_path.read_bytes()
    states_hash = hashlib.sha256(state_bytes).hexdigest()
    if storage.get('scene_states_sha256') != states_hash:
        raise ValueError('Rendered state file differs from the production receipt')
    film = film_for_slug(slug)
    snapshot, _ = verify_render_sources(
        storage, movie, folder, slug=slug, scene=film.scene, audio_expected=True
    )
    fixtures = snapshot / 'data/covariate_adjustment'
    expected = json.loads((fixtures / 'expected_results.json').read_text())
    tables = {}
    for example in ('height', 'bp'):
        with (fixtures / f'{example}_participants.csv').open(newline='') as stream:
            tables[example] = list(csv.DictReader(stream))
    states = json.loads(state_bytes)
    events = json.loads((snapshot / f'{slug}_timing.json').read_text())['events']
    if [(s['event'], s['frame15']) for s in states] != [(e['id'], e['end_frame']) for e in events]:
        raise ValueError('Rendered states do not cover the selected spoken events')
    participants = 0
    for state in states:
        name = state['event'].split('_', 1)[1]
        check_labels(state['labels'])
        measures = state['quantities']
        if name in ('bp_scatter', 'bp_diagonal', 'bp_slope'):
            check_scatter(state, tables['bp'])
        elif name in ('std_grid', 'std_means'):
            check_standardized(state, tables['bp'], expected['bp']['demo_ids'])
        elif 'assignment' in measures:
            example = 'height' if measures['unit'] == 'cm' else 'bp'
            arm = [2, 4, 6, 8] if example == 'height' else expected['bp']['demo_ids']
            if name == 'height_other':
                arm = [1, 3, 5, 7]
            if name == 'bp_drop_counter':
                arm = expected['bp']['counter_ids']
            if name == 'bp_swap_scores':
                arm = [i for i in range(1, 17) if i not in arm]
            check_cohort(state, tables[example], arm)
        elif state['participants']:
            raise ValueError(f"Unexpected participant marks in {state['event']}")
        if name in ('bp_hist', 'bp_hist_close'):
            for method, values in measures.items():
                ref = expected['bp']['enumeration'][{'raw': 'raw', 'single': 'm1', 'rich': 'm2'}[method]]
                if sum(values['counts']) != ref['n']:
                    raise ValueError('Histogram omits allocation mass')
                np.testing.assert_allclose(
                    [values['center'], values['se']], [ref['mean'], ref['sd']], atol=1e-8
                )
        elif name.startswith('ci_'):
            for method, values in measures.items():
                ref = expected['large_trial'][{'raw': 'raw', 'rich': 'm2'}[method]]
                np.testing.assert_allclose([values['lower'], values['upper']], ref['ci'], atol=1e-8)
        participants += len(state['participants'])
    return dict(
        verification_version=STATE_AUDIT_VERSION,
        movie_sha256=storage['video_sha256'],
        source_manifest=storage['render_sources']['manifest_sha256'],
        states_sha256=states_hash,
        checked_states=len(states),
        participant_marks=participants,
        caption_safe_bounds='passed',
        overlapping_labels='none',
        status='passed',
    )


def write_audit(folder, quality):
    receipt = folder / f'{folder.name}_{quality}_state_audit.json'
    with tempfile.TemporaryDirectory(dir=folder) as staging:
        candidate = Path(staging) / receipt.name

        def publish(record):
            candidate.write_text(json.dumps(record, indent=2) + '\n')
            candidate.replace(receipt)

        publish(dict(verification_version=STATE_AUDIT_VERSION, status='pending'))
        try:
            result = audit(folder, quality)
        except Exception as exc:
            publish(dict(verification_version=STATE_AUDIT_VERSION, status='failed', error=str(exc)))
            raise
        publish(result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    location = parser.add_mutually_exclusive_group(required=True)
    location.add_argument('--slug')
    location.add_argument('--package', type=Path, help='Path to a retained film or chapter folder')
    parser.add_argument('--quality', choices=['preview', 'final'], required=True)
    args = parser.parse_args()
    output = args.package.resolve() if args.package is not None else ROOT / 'output' / args.slug
    result = write_audit(output, args.quality)
    print(json.dumps(result, indent=2))
