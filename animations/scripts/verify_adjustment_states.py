"""Audit the settled objects emitted by a goal 07 render against its frozen CSVs."""

import argparse
import csv
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.films import film_for_slug
from core.provenance import digest, verify_render_sources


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


def audit(folder, quality):
    slug = folder.name
    tag = 'preview' if quality == 'preview' else '1080p30'
    movie = folder / f'{slug}_{tag}.mp4'
    storage = json.loads((folder / f'{slug}_{tag}_storage.json').read_text())
    states_path = folder / f'{slug}_{tag}_states.json'
    if storage.get('scene_states_sha256') != digest(states_path):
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
    states = json.loads(states_path.read_text())
    events = json.loads((snapshot / f'{slug}_timing.json').read_text())['events']
    if [(s['event'], s['frame15']) for s in states] != [(e['id'], e['end_frame']) for e in events]:
        raise ValueError('Rendered states do not cover the selected spoken events')
    participants = 0
    for state in states:
        name = state['event'].split('_', 1)[1]
        check_labels(state['labels'])
        measures = state['quantities']
        if 'assignment' in measures:
            example = 'height' if measures['unit'] == 'cm' else 'bp'
            arm = [2, 4, 6, 8] if example == 'height' else expected['bp']['demo_ids']
            if name == 'height_other':
                arm = [1, 3, 5, 7]
            if name == 'bp_drop_counter':
                arm = expected['bp']['counter_ids']
            if name == 'bp_swap_scores':
                arm = [i for i in range(1, 17) if i not in arm]
            check_cohort(state, tables[example], arm)
        elif name in ('bp_hist', 'bp_hist_close'):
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
        movie_sha256=storage['video_sha256'],
        source_manifest=storage['render_sources']['manifest_sha256'],
        states_sha256=digest(states_path),
        checked_states=len(states),
        participant_marks=participants,
        caption_safe_bounds='passed',
        overlapping_labels='none',
        status='passed',
    )


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--slug', required=True)
    parser.add_argument('--quality', choices=['preview', 'final'], required=True)
    args = parser.parse_args()
    output = ROOT / 'output' / args.slug
    result = audit(output, args.quality)
    (output / f'{args.slug}_{args.quality}_state_audit.json').write_text(
        json.dumps(result, indent=2) + '\n'
    )
    print(json.dumps(result, indent=2))
