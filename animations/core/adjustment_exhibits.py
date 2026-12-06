"""Exhibits for the proof, exact allocations, and clinical interpretation."""

from collections import Counter

import numpy as np
from manim import Arrow, Dot, Rectangle

from .adjustment_graphics import (
    AMBER,
    BLUE,
    GRID,
    LIGHT,
    LILAC,
    MINT,
    MUTED,
    WHITE,
    Layers,
    bp_view,
    height_view,
    line,
    marker,
    point,
    scatter,
    sidebar,
    txt,
    cohort_plot,
)
from .story07 import (
    COUNTER,
    DEMO,
    binary_example,
    cohort,
    compare,
    distribution,
    interval,
    signed,
    truth,
    untreated_sd,
)


def strip_axis(lo, hi, x0, x1, y, ticks, *, labels=True):
    def coord(v):
        return x0 + (v - lo) / (hi - lo) * (x1 - x0)

    objs = [line(x0, y, x1, y, MUTED, 2)]
    for t in ticks:
        x = coord(t)
        objs.append(line(x, y - 0.06, x, y + 0.06, MUTED, 2))
        if labels:
            objs.append(txt(str(t).replace('-', '−'), x, y - 0.28, 19, MUTED, align='center'))
    return coord, objs


def exact_height(view):
    layer = Layers()
    raw = distribution('height', 'raw')
    adjusted = distribution('height', 'single')
    x, axis = strip_axis(-16, 20, -4.46, 5.72, -1.38, (-14, -6, 2, 10, 18))
    objects = axis + [
        txt('Estimated treatment effect (cm)', 0.63, -1.98, 23, MUTED, align='center'),
        txt(f'All {len(raw)} balanced assignments', -6.25, 2.18, 24, WHITE),
        line(x(2), -1.3, x(2), 1.80, MINT, 2, True),
    ]
    for name, values, base, color in [('Raw', raw, 0.70, LIGHT), ('Adjusted', adjusted, -0.72, MINT)]:
        if name == 'Adjusted' and view == 'height_exact':
            continue
        objects += [txt(name, -6.28, base + 0.14, 25, color), line(x(-16), base, x(20), base)]
        mass = Counter(values)
        layer.measures[name] = {str(val): count for val, count in mass.items()}
        for val, count in mass.items():
            # Each vertical mark represents one occupied mass and is labeled by count.
            h = 0.90 * count / len(raw)
            objects.extend(
                [
                    line(x(val), base, x(val), base + h, color, 3),
                    Dot(point(x(val), base + h), radius=0.055, color=color),
                    txt(str(count), x(val), base + h + 0.19, 17, color, align='center'),
                ]
            )
    objects.append(txt('Labels count assignments at each value', -6.25, 1.82, 19, MUTED))
    return layer.group('height-masses/' + view, *objects)


def proof(view):
    layer = Layers()
    trial = compare('bp', DEMO, 'rich')
    comp = compare('bp', tuple(i for i in trial.ids if i not in DEMO), 'rich')
    gap = trial.difference('score')
    formula = [
        txt('Adjusted difference', -4.24, 1.67, 31, MINT, 3.7, align='center', bold=True),
        txt('=', -2.10, 1.67, 35, WHITE, align='center'),
        txt('Observed gap', -0.14, 1.67, 31, LIGHT, 3.2, align='center', bold=True),
        txt('−', 1.75, 1.67, 36, WHITE, align='center'),
        txt('Forecast gap', 3.72, 1.67, 31, LILAC, 3.4, align='center', bold=True),
        line(-6.1, 1.20, 6.10, 1.20),
    ]
    layer.group('proof/formula', *formula)
    if view == 'proof_identity':
        for x, f, color in [
            (-4.24, 'residual', MINT),
            (-0.14, 'observed', LIGHT),
            (3.72, 'score', LILAC),
        ]:
            layer.group(
                'proof/value/' + f,
                txt(signed(trial.difference(f)), x, 0.37, 51, color, align='center', bold=True),
            )
        layer.group(
            'proof/one',
            txt('One assignment  ·  treated minus control (mmHg)', 0, -0.82, 25, MUTED, align='center'),
        )
    else:
        x, axis = strip_axis(-9, 9, -2.9, 3.65, -1.12, (-8, -4, 0, 4, 8))
        objects = axis + [
            line(x(0), -1.07, x(0), 0.93, MUTED, 1.8, True),
            txt('Forecast difference (mmHg)', 0.38, -1.78, 21, MUTED, align='center'),
        ]
        for label, y, d in [
            ('Original arms', 0.64, gap),
            ('Swapped arms', -0.22, comp.difference('score')),
        ]:
            objects.extend(
                [
                    txt(label, -5.95, y, 26, LIGHT),
                    line(x(0), y, x(d), y, LILAC, 6),
                    Dot(point(x(d), y), radius=0.084, color=LILAC),
                    txt(
                        signed(d),
                        x(d) + (0.16 if d > 0 else -0.16),
                        y,
                        24,
                        LILAC,
                        align='left' if d > 0 else 'right',
                    ),
                ]
            )
        layer.group('proof/partners', *objects)
        if view == 'proof_expectation':
            layer.group(
                'proof/average',
                txt('Mean gap', 4.53, 0.58, 23, MUTED, 1.48),
                txt('0', 5.12, -0.03, 46, MINT, align='center', bold=True),
            )
    return layer


def fitted(view):
    layer = Layers()
    layer.group('plans/head', txt('A prespecified analysis', -5.99, 1.91, 30, MINT, bold=True))

    def row(key, y, parts, color):
        objs = []
        for i, (heading, detail) in enumerate(parts):
            x = -6.0 + 4.15 * i
            objs.extend(
                [
                    txt(heading, x, y, 28, color, 3.6, bold=True),
                    txt(detail, x, y - 0.52, 22, LIGHT, 3.55),
                ]
            )
            if i < 2:
                objs.append(
                    Arrow(
                        point(x + 2.89, y),
                        point(x + 3.74, y),
                        buff=0,
                        stroke_width=2,
                        max_tip_length_to_length_ratio=0.2,
                        color=MUTED,
                    )
                )
        layer.group(key, *objs)

    planned = [
        ('Plan', 'Choose baseline inputs'),
        ('Assign', 'Randomize participants'),
        ('Fit and report', 'Use the specified rule'),
    ]
    row('plans/good', 1.02, planned, MINT)
    if view == 'planned_fit':
        layer.group(
            'plans/fit',
            line(-6, -0.05, 5.95, -0.05),
            txt('Fixed score', -5.95, -0.65, 26, WHITE),
            txt('Exact assignment-average argument', -2.31, -0.65, 25, LIGHT),
            txt('Fitted coefficient', -5.95, -1.46, 26, WHITE),
            txt('Inference depends on the estimator and design', -2.31, -1.46, 25, LIGHT, 7.75),
        )
    elif view == 'selective':
        layer.group(
            'plans/select-head',
            line(-6, -0.05, 5.95, -0.05),
            txt('Selecting a favorable analysis', -5.99, -0.56, 28, AMBER, bold=True),
        )
        row(
            'plans/bad',
            -1.28,
            [
                ('Inspect', 'Compare arm outcomes'),
                ('Try models', 'Look at treatment results'),
                ('Select', 'Report a favorable result'),
            ],
            AMBER,
        )
    return layer


def histograms(view):
    layer = Layers()
    methods = [('Raw', 'raw', LIGHT), ('Single', 'single', LILAC), ('Rich', 'rich', MINT)]
    edges = np.arange(-40, 32, 2)
    x, axis = strip_axis(edges[0], edges[-1], -4.15, 4.39, -1.55, (-35, -25, -15, -5, 5, 15, 25))
    obj = axis + [
        txt('Estimated effect (mmHg)', 0.10, -2.12, 22, MUTED, align='center'),
        txt('Balanced assignments per 2-mmHg bin', -6.25, 2.34, 23, LIGHT),
        txt('SE', 5.1, 2.30, 24, MUTED, align='center'),
        txt(f'{len(distribution("bp","raw")):,} assignments per row', -6.25, 1.99, 19, MUTED),
    ]
    if view == 'bp_hist_close':
        methods = [methods[0], methods[2]]
    levels = [1.10, 0.03, -1.04] if len(methods) == 3 else [0.96, -0.90]
    for (label, m, color), y in zip(methods, levels):
        estimates = distribution('bp', m)
        counts, _ = np.histogram(estimates, bins=edges)
        layer.measures[m] = dict(
            bin_edges=edges.tolist(),
            counts=counts.tolist(),
            center=float(estimates.mean()),
            se=float(estimates.std()),
        )
        if counts.sum() != len(estimates):
            raise ValueError('Histogram excludes assignments')
        obj.extend(
            [
                txt(label, -5.96, y + 0.21, 26, color),
                line(x(edges[0]), y, x(edges[-1]), y),
                txt(f'{estimates.std():.0f}', 5.10, y + 0.22, 35, color, align='center', bold=True),
            ]
        )
        for lo, hi, count in zip(edges, edges[1:], counts):
            if count:
                h = count / 2500
                bar = Rectangle(
                    width=x(hi) - x(lo) - 0.012,
                    height=h,
                    stroke_width=0,
                    fill_color=color,
                    fill_opacity=0.88,
                )
                obj.append(bar.move_to(point((x(lo) + x(hi)) / 2, y + h / 2)))
        if view == 'bp_hist':
            # Carry the displayed trial estimate to its actual bin in the enumeration.
            val = compare('bp', COUNTER, m).difference('residual')
            bin_index = np.searchsorted(edges, val, side='right') - 1
            layer.moving['estimate/' + m] = Dot(
                point(x(val), y + counts[bin_index] / 2500), radius=0.064, color=WHITE
            )
    if view == 'bp_hist':
        obj.append(txt('Dot = preceding assignment', 6.15, 1.98, 18, MUTED, align='right'))
    center = truth('bp')
    obj += [
        line(x(center), -1.48, x(center), 1.89, MINT, 2.1, True),
        txt('True effect', x(center) + 0.13, 1.90, 18, MINT),
    ]
    return layer.group('hist/' + view, *obj)


def efficiency(view):
    layer = Layers()
    methods = [('Raw', 'raw', LIGHT), ('Single', 'single', LILAC), ('Rich', 'rich', MINT)]
    for j, (label, method, color) in enumerate(methods):
        x = -0.15 + 2.08 * j
        layer.group('eff/column/' + method, txt(label, x, 1.71, 26, color, align='center', bold=True))
    rows = [
        ('Untreated SD', 'Between people', 1.0, [untreated_sd('bp', m) for _, m, _ in methods], 'mmHg')
    ]
    if view != 'eff_people':
        rows.append(
            (
                'Randomization SE',
                'Across estimates',
                -0.08,
                [distribution('bp', m).std() for _, m, _ in methods],
                'mmHg',
            )
        )
    if view == 'eff_info':
        rows.append(
            (
                'Variance',
                'Across estimates',
                -1.16,
                [distribution('bp', m).var() for _, m, _ in methods],
                'mmHg²',
            )
        )
    for label, detail, y, values, unit in rows:
        objects = [
            line(-6.0, y + 0.45, 5.65, y + 0.45),
            txt(label, -6.02, y + 0.05, 26, WHITE, bold=True),
            txt(detail + '  ·  ' + unit, -6.02, y - 0.32, 20, MUTED),
        ]
        for i, value in enumerate(values):
            objects.append(
                txt(f'{value:.0f}', -0.15 + 2.08 * i, y, 36, methods[i][2], align='center', bold=True)
            )
        layer.group('eff/' + label, *objects)
    if view == 'eff_info':
        gain = distribution('bp', 'raw').var() / distribution('bp', 'rich').var()
        layer.group(
            'eff/info',
            txt(f'100 ÷ 36 = {gain:.2f}× the information', 0, -2.02, 25, MINT, align='center'),
        )
    return layer


def intervals(view):
    layer = Layers()
    x, objs = strip_axis(-12, 2, -3.78, 5.97, -1.03, (-12, -10, -8, -6, -4, -2, 0, 2))
    objs.extend(
        [
            txt('Hypothetical 95% intervals', -6.05, 2.07, 26, LIGHT),
            line(x(0), -1.00, x(0), 1.71, MUTED, 2, True),
            txt('No effect', x(0), 1.86, 20, MUTED, align='center'),
            txt('Mean difference in 12-week pressure (mmHg)', 0.86, -1.72, 23, MUTED, align='center'),
        ]
    )
    layer.group('ci/axis', *objs)
    for method, label, y, color in [('raw', 'Raw', 0.92, LIGHT), ('rich', 'Rich forecast', -0.20, MINT)]:
        if method == 'rich' and view == 'ci_raw':
            continue
        se, (lo, hi) = interval(method)
        layer.measures[method] = dict(center=truth('bp'), se=se, lower=lo, upper=hi)
        layer.group(
            'ci/' + method,
            txt(label, -6.05, y, 25, color, 2.15),
            line(x(lo), y, x(hi), y, color, 5),
            line(x(lo), y - 0.13, x(lo), y + 0.13, color, 3),
            line(x(hi), y - 0.13, x(hi), y + 0.13, color, 3),
            Dot(point(x(truth('bp')), y), radius=0.105, color=color),
            txt(signed(lo), x(lo), y + 0.30, 21, color, align='center'),
            txt(signed(hi), x(hi), y + 0.30, 21, color, align='center'),
        )
    return layer


def target(view):
    layer = Layers()
    layer.group(
        'target/question',
        txt(
            'Mean 12-week pressure for the same sixteen people',
            0,
            1.94,
            33,
            WHITE,
            12,
            align='center',
            bold=True,
        ),
    )
    for k, (arm, x, color) in enumerate(
        [('Everyone assigned control', -3.25, BLUE), ('Everyone assigned treatment', 3.25, AMBER)]
    ):
        obj = [txt(arm, x, 1.17, 25, color, 5.70, align='center')]
        for i, p in enumerate(cohort('bp')):
            cx = x - 1.82 + (i % 8) * 0.52
            cy = 0.42 - (i // 8) * 0.51
            obj.extend(
                [marker(cx, cy, k, r=0.075), txt(str(p.id), cx, cy - 0.19, 14, MUTED, align='center')]
            )
        layer.group('target/' + arm, *obj)
    if view == 'target_method':
        layer.group(
            'target/terms',
            line(-5.87, -0.60, 5.87, -0.60),
            txt('Estimand', -5.90, -1.17, 27, MINT, bold=True),
            txt('Difference between those two means', -3.00, -1.17, 26, WHITE),
            txt('Estimator', -5.90, -1.87, 27, LILAC, bold=True),
            txt('Rule applied to observed trial data', -3.00, -1.87, 26, WHITE),
        )
    return layer


def standardized(view):
    trial = compare('bp', DEMO, 'rich')
    control, treated = trial.standardize()
    if view == 'std_offsets':
        layer, _ = cohort_plot('bp', 'residual', 'rich')
        c, t = trial.means('residual')
        sidebar(
            layer,
            view,
            'Observed arm offsets',
            [('Control', signed(c) + ' mmHg', BLUE), ('Treatment', signed(t) + ' mmHg', AMBER)],
        )
        return layer
    layer = Layers()
    xs = np.linspace(-5.10, 2.07, 16)
    yp = lambda v: -1.28 + (v - 105) / 70 * 3.12
    obj = [
        txt('Predicted 12-week pressure (mmHg)', -6.22, 2.46, 23, WHITE),
        txt('Same participant in both scenarios', -1.53, -1.99, 21, MUTED, align='center'),
    ]
    for value in (110, 130, 150, 170):
        obj.extend(
            [
                line(-5.44, yp(value), 2.29, yp(value)),
                txt(str(value), -5.57, yp(value), 18, MUTED, align='right'),
            ]
        )
    for i, (x, c, t) in enumerate(zip(xs, control, treated)):
        obj.extend(
            [line(x, yp(c), x, yp(t), MUTED, 2.3), txt(str(i + 1), x, -1.62, 18, MUTED, align='center')]
        )
        for arm, val in [(False, c), (True, t)]:
            layer.participant(
                f'std/{i+1}/{int(arm)}',
                marker(x, yp(val), arm, r=0.067),
                i + 1,
                val,
                arm,
                'standardized prediction',
            )
    layer.group('std/grid', *obj)
    rows = [
        ('Under control', f'{control.mean():.2f}', BLUE),
        ('Under treatment', f'{treated.mean():.2f}', AMBER),
    ]
    if view == 'std_means':
        rows.append(('Difference', signed(treated.mean() - control.mean()) + ' mmHg', MINT))
    sidebar(layer, view, 'Common-cohort means', rows)
    return layer


def odds(view):
    layer = Layers()
    control, treated, conditional, marginal = binary_example()
    obj = [
        txt('Baseline risk', -5.96, 1.97, 24, MUTED),
        txt('Control', -0.95, 1.97, 25, BLUE, align='center'),
        txt('Treatment', 1.73, 1.97, 25, AMBER, align='center'),
        txt('Odds ratio', 4.57, 1.97, 24, MUTED, align='center'),
    ]
    rows = [
        ('Lower-risk half', control[0], treated[0], conditional),
        ('Higher-risk half', control[1], treated[1], conditional),
    ]
    if view != 'or_strata':
        rows.append(('Whole population', control.mean(), treated.mean(), marginal))
    for i, (label, pc, pt, ratio) in enumerate(rows):
        y = 1.15 - i * 1.08
        obj.extend(
            [
                line(-6.0, y + 0.46, 5.95, y + 0.46),
                txt(label, -5.97, y, 26, WHITE),
                txt(f'{pc:.0%}', -0.95, y, 32, BLUE, align='center'),
                txt(f'{pt:.2%}', 1.73, y, 32, AMBER, align='center'),
            ]
        )
        if i != 2 or view == 'or_result':
            obj.append(txt(f'{ratio:.2f}', 4.57, y, 34, MINT, align='center', bold=True))
    if view != 'or_strata':
        obj.append(
            txt('Equal weights for the two strata in both arms', 0, -1.95, 24, MUTED, align='center')
        )
    return layer.group('or/' + view, *obj)


def post_assignment(view):
    layer = Layers()
    stages = [
        ('Baseline', -4.9, 1.02, MUTED),
        ('Assignment', -1.84, 0.10, AMBER),
        ('Adherence', 1.48, 1.02, LILAC),
        ('Outcome', 4.84, 0.10, MINT),
    ]
    for label, x, y, color in stages:
        layer.group('dag/' + label, txt(label, x, y, 28, color, 2.60, align='center', bold=True))

    def arrow(a, b, color):
        return Arrow(
            point(*a),
            point(*b),
            buff=0,
            color=color,
            stroke_width=3,
            max_tip_length_to_length_ratio=0.13,
        )

    layer.group(
        'dag/direct',
        arrow((-0.60, 0.06), (3.70, 0.06), MUTED),
        arrow((-4.00, 1.02), (0.34, 1.02), MUTED),
        arrow((-4.40, 0.74), (3.95, 0.25), GRID),
    )
    if view != 'causal_base':
        layer.group(
            'dag/path',
            arrow((-0.87, 0.33), (0.62, 0.82), LILAC),
            arrow((2.43, 0.80), (3.88, 0.30), LILAC),
            txt(
                'Part of the assignment effect can travel through adherence.',
                0,
                -0.86,
                26,
                LIGHT,
                12,
                align='center',
            ),
        )
    if view == 'causal_report':
        layer.group(
            'dag/target',
            txt(
                'Restricting to adherent people changes who is compared.',
                0,
                -1.72,
                26,
                AMBER,
                12,
                align='center',
            ),
        )
    return layer


def checklist(view):
    layer = Layers()
    rows = [
        ('Target', 'Which population, outcome, and effect?'),
        ('Inputs', 'Were the predictors measured before assignment?'),
        ('Timing', 'Was the analysis specified before comparative unblinding?'),
        ('Method', 'Are the inputs prognostic and the estimator appropriate?'),
        ('Uncertainty', 'Do the standard errors and reporting fit the design?'),
    ]
    n = {'check_target': 2, 'check_method': 4, 'check_uncertainty': 5}[view]
    for i, (label, question) in enumerate(rows[:n]):
        y = 1.86 - 0.82 * i
        layer.group(
            'check/' + label,
            txt(label, -6.03, y, 26, MINT, bold=True),
            txt(question, -3.26, y, 26, WHITE, 9.18),
            line(-6.03, y - 0.42, 6.04, y - 0.42),
        )
    return layer


def exhibit(view):
    if view.startswith('height_exact'):
        return exact_height(view)
    if view.startswith('height_'):
        return height_view(view)
    if view in ('bp_scatter', 'bp_diagonal', 'bp_slope'):
        return scatter(view)
    if view.startswith('bp_hist'):
        return histograms(view)
    if view.startswith('bp_'):
        return bp_view(view)
    if view.startswith('proof_'):
        return proof(view)
    if view in ('planned', 'planned_fit', 'selective'):
        return fitted(view)
    if view.startswith('eff_'):
        return efficiency(view)
    if view.startswith('ci_'):
        return intervals(view)
    if view.startswith('target'):
        return target(view)
    if view.startswith('std_'):
        return standardized(view)
    if view.startswith('or_'):
        return odds(view)
    if view.startswith('causal_'):
        return post_assignment(view)
    if view.startswith('check_'):
        return checklist(view)
    if view == 'closing':
        return Layers().group(
            'closing',
            txt(
                'Same cohort. Same assignment effect.', 0, 1.12, 40, WHITE, 12, align='center', bold=True
            ),
            txt(
                'A good baseline forecast can narrow the spread.', 0, 0.12, 34, MINT, 12, align='center'
            ),
            txt('All examples use synthetic data.', 0, -1.03, 24, MUTED, align='center'),
            txt(
                'Mathematical notes and sources accompany the transcript.',
                0,
                -1.56,
                21,
                MUTED,
                align='center',
            ),
        )
    raise ValueError(f'Unknown teaching view {view}')
