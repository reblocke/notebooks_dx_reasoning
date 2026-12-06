"""Chart coordinates and persistent participant layers for the covariate film."""

from dataclasses import dataclass, field, replace
from functools import lru_cache

import numpy as np
from manim import Circle, DashedLine, Dot, Line, Polygon, Text, VGroup

from .components import BG, FONT, WHITE
from .story07 import (
    COUNTER,
    DEMO,
    HEIGHT_DEMO,
    cohort,
    compare,
    distribution,
    forecast,
    signed,
    truth,
    untreated_sd,
)

BLUE = '#6BCBEE'
AMBER = '#F4BA72'
MINT = '#A2E1CD'
LILAC = '#C5B4F2'
LIGHT = '#D7E1ED'
MUTED = '#AFBDCE'
GRID = '#35455A'


def point(x, y):
    return np.array([x, y, 0.0])


@lru_cache(maxsize=1024)
def _text(value, size, color, bold):
    return Text(
        str(value),
        font=FONT,
        font_size=size,
        color=color,
        weight='BOLD' if bold else 'NORMAL',
        disable_ligatures=True,
    )


def txt(value, x, y, size=24, color=LIGHT, width=None, *, align='left', bold=False):
    obj = _text(str(value), size, color, bold).copy()
    if width is not None and obj.width > width:
        obj.scale_to_fit_width(width)
    offset = {'left': obj.width / 2, 'right': -obj.width / 2, 'center': 0}[align]
    return obj.move_to(point(x + offset, y))


def line(x1, y1, x2, y2, color=GRID, width=2, dashed=False):
    cls = DashedLine if dashed else Line
    return cls(point(x1, y1), point(x2, y2), color=color, stroke_width=width)


def marker(x, y, arm=None, *, hollow=False, r=0.09):
    color = MUTED if arm is None else (AMBER if arm else BLUE)
    if hollow:
        obj = Circle(radius=r * 1.45, color=LIGHT, stroke_width=2.1, fill_opacity=0)
    elif arm:
        # Match Circle's rightmost start and counterclockwise winding during arm swaps.
        obj = Polygon(
            point(r * 1.18, 0),
            point(0, r * 1.18),
            point(-r * 1.18, 0),
            point(0, -r * 1.18),
            stroke_width=1,
            color=color,
            fill_opacity=1,
        )
    else:
        obj = Dot(radius=r, color=color)
    return obj.move_to(point(x, y))


@dataclass
class Layers:
    fixed: dict = field(default_factory=dict)
    moving: dict = field(default_factory=dict)
    # Positions are recorded from the actual rendered participant mobjects.
    participants: list = field(default_factory=list)
    measures: dict = field(default_factory=dict)

    def group(self, key, *objects):
        self.fixed[key] = VGroup(*objects)
        return self

    def participant(self, key, obj, ident, value, arm, kind):
        self.moving[key] = obj
        self.participants.append(
            dict(
                id=ident,
                value=float(value),
                arm=None if arm is None else int(arm),
                kind=kind,
                point=obj.get_center()[:2].tolist(),
            )
        )


def sidebar(layer, key, heading, rows):
    objects = [line(2.60, -1.60, 2.60, 1.96), txt(heading, 2.87, 1.80, 23, MUTED, 3.65)]
    for i, (label, value, color) in enumerate(rows):
        top = 1.17 - i * 1.02
        objects.extend(
            [
                txt(label, 2.88, top, 23, LIGHT, 3.70),
                txt(value, 2.88, top - 0.46, 38, color, 3.70, bold=True),
            ]
        )
    layer.group('sidebar/' + key, *objects)


def legend(layer, items):
    objects = []
    x = -5.98
    for name, arm, hollow in items:
        objects.append(marker(x, 2.05, arm, hollow=hollow, r=0.075))
        label = txt(name, x + 0.18, 2.05, 21, LIGHT)
        objects.append(label)
        x += label.width + 0.70
    layer.group('legend/' + str(items), *objects)


@dataclass(frozen=True)
class CohortScale:
    low: float
    high: float
    ticks: tuple
    caption: str

    def y(self, value):
        return -1.25 + 2.90 * (value - self.low) / (self.high - self.low)


def cohort_scale(example, residual):
    if example == 'height':
        return (
            CohortScale(-16, 24, (-15, -5, 0, 5, 15), 'Change in height (cm)')
            if residual
            else CohortScale(152, 192, (155, 165, 175, 185), 'Height (cm)')
        )
    return (
        CohortScale(-55, 55, (-50, -25, 0, 25, 50), 'Observed − forecast (mmHg)')
        if residual
        else CohortScale(90, 200, (100, 125, 150, 175, 200), 'Systolic pressure (mmHg)')
    )


def cohort_plot(example, mode, method='raw', treated=None, neutral=False):
    """Draw one lane per ID. Rings and filled marks have separate persistent keys."""
    layer = Layers()
    people = cohort(example)
    default_arm = HEIGHT_DEMO if example == 'height' else DEMO
    v = compare(example, default_arm if treated is None else treated, method)
    residual = mode == 'residual'
    scale = cohort_scale(example, residual)
    if mode == 'scores':
        scale = replace(scale, caption='Fixed baseline forecast (mmHg)')
    xs = np.linspace(-5.30, 2.07, len(people))
    objects = [txt(scale.caption, -6.35, 2.46, 24, WHITE)]
    for tick in scale.ticks:
        y = scale.y(tick)
        objects += [
            line(-5.61, y, 2.28, y, MUTED if tick == 0 else GRID, 1.6),
            txt(str(tick).replace('-', '−'), -5.78, y, 19, MUTED, align='right'),
        ]
    layer.group('cohort/axis/' + example + '/' + scale.caption, *objects)
    id_labels = [txt(str(p.id), x, -1.60, 18, MUTED, align='center') for x, p in zip(xs, people)]
    id_labels.append(txt('Participant', -1.60, -1.96, 20, MUTED, align='center'))
    layer.group('cohort/participants/' + example, *id_labels)
    arms = [('Control', False, False), ('Treatment', True, False)]
    entries = [('Participant', None, False)] if neutral else arms
    if mode in ('paired', 'residual', 'stable'):
        entries = entries + [('Baseline' if example == 'height' else 'Forecast', None, True)]
    legend(layer, entries)

    for i, (p, x) in enumerate(zip(people, xs)):
        arm = None if neutral else bool(v.assigned[i])
        if mode in ('baseline', 'stable'):
            value = p.x
        elif mode == 'scores':
            value = v.score[i]
        elif residual:
            value = v.residual[i]
        else:
            value = v.observed[i]
        y = scale.y(value)
        key = f'{example}/{p.id}'
        if mode in ('paired', 'residual', 'stable'):
            ref = 0.0 if residual else (p.x if example == 'height' else v.score[i])
            yr = scale.y(ref)
            layer.participant(
                key + '/reference', marker(x, yr, hollow=True), p.id, ref, arm, 'reference'
            )
            # Use a true zero-length segment when the two positions coincide.
            layer.moving[key + '/gap'] = line(x, yr, x, y, MUTED, 1.6).set_z_index(-1)
        layer.participant(key, marker(x, y, arm), p.id, value, arm, mode)
    layer.measures.update(
        assignment=list(np.array(v.ids)[v.assigned].astype(int).tolist()),
        unit='cm' if example == 'height' else 'mmHg',
        scale=[scale.low, scale.high],
        shown=mode,
        method=method,
        forecast=v.score.tolist(),
        observed=v.observed.tolist(),
        residual=v.residual.tolist(),
    )
    return layer, v


def height_view(view):
    modes = dict(
        height_base='baseline',
        height_stable='stable',
        height_effect='stable',
        height_assign='baseline',
        height_basemeans='baseline',
        height_follow='observed',
        height_pair='paired',
        height_res='residual',
        height_adjusted='residual',
        height_other='observed',
    )
    other = (1, 3, 5, 7)
    layer, trial = cohort_plot(
        'height',
        modes[view],
        'single',
        other if view == 'height_other' else HEIGHT_DEMO,
        neutral=view in ('height_base', 'height_stable', 'height_effect'),
    )
    c, t = trial.means(
        'score' if modes[view] == 'baseline' else 'residual' if modes[view] == 'residual' else 'observed'
    )
    if view in ('height_base', 'height_stable', 'height_effect'):
        effect = truth('height')
        sidebar(
            layer,
            view,
            'Thought experiment',
            [('Untreated change', '0 cm', BLUE), ('Treatment adds', signed(effect, 0) + ' cm', AMBER)],
        )
        if view == 'height_effect':
            scale = cohort_scale('height', False)
            x, lo, hi = 1.80, scale.y(157), scale.y(157 + effect)
            layer.group(
                'two_cm',
                line(x, lo, x, hi, AMBER, 4),
                line(x - 0.09, hi, x + 0.09, hi, AMBER, 3),
                line(x - 0.09, lo, x + 0.09, lo, AMBER, 3),
                txt('+2 cm', x - 0.17, hi + 0.05, 19, AMBER, align='right'),
            )
    elif view == 'height_assign':
        sidebar(
            layer,
            view,
            'Balanced assignment',
            [('Usual care', '4 people', BLUE), ('Intervention', '4 people', AMBER)],
        )
    else:
        sidebar(
            layer,
            view,
            'Arm averages',
            [
                ('Control', f'{c:g} cm', BLUE),
                ('Treatment', f'{t:g} cm', AMBER),
                ('Treated − control', signed(t - c, 0) + ' cm', MINT),
            ],
        )
    return layer


def bp_view(view):
    # mode, forecast, assignment, neutral state
    states = {
        'bp_base': ('baseline', 'raw', DEMO, True),
        'bp_observed': ('observed', 'raw', DEMO, False),
        'bp_raw': ('observed', 'raw', DEMO, False),
        'bp_single_pairs': ('paired', 'single', DEMO, False),
        'bp_single_res': ('residual', 'single', DEMO, False),
        'bp_single_est': ('residual', 'single', DEMO, False),
        'bp_rich_pairs': ('paired', 'rich', DEMO, False),
        'bp_rich_spread': ('paired', 'rich', DEMO, False),
        'bp_rich_res': ('residual', 'rich', DEMO, False),
        'bp_estimates': ('residual', 'rich', DEMO, False),
        'bp_neutral_scores': ('scores', 'rich', DEMO, True),
        'bp_assign_scores': ('scores', 'rich', DEMO, False),
        'bp_swap_scores': ('scores', 'rich', tuple(i for i in range(1, 17) if i not in DEMO), False),
        'bp_reverse_pairs': ('paired', 'reverse', DEMO, False),
        'bp_reverse_res': ('residual', 'reverse', DEMO, False),
        'bp_reverse_summary': ('residual', 'reverse', DEMO, False),
        'bp_drop_demo': ('observed', 'raw', DEMO, False),
        'bp_drop_counter': ('observed', 'raw', COUNTER, False),
    }
    mode, method, ids, neutral = states[view]
    layer, v = cohort_plot('bp', mode, method, ids, neutral)
    if view in ('bp_drop_demo', 'bp_drop_counter'):
        x0, x1 = 2.92, 6.30

        def xp(value):
            return x0 + (value + 40) / 70 * (x1 - x0)

        objects = [
            line(2.60, -1.65, 2.60, 1.98),
            txt('Estimate from this allocation', x0, 1.80, 21, LIGHT, x1 - x0),
            line(xp(truth('bp')), -1.20, xp(truth('bp')), 1.28, MUTED, 1.5, True),
        ]
        for i, (name, m, color) in enumerate(
            [('Raw', 'raw', LIGHT), ('Single', 'single', LILAC), ('Rich', 'rich', MINT)]
        ):
            y = 0.96 - i * 0.89
            val = compare('bp', ids, m).difference('residual')
            objects.extend(
                [
                    txt(name, x0, y + 0.29, 22, color),
                    txt(signed(val), x1, y + 0.29, 24, color, align='right'),
                    line(x0, y, x1, y, GRID),
                ]
            )
            layer.moving['estimate/' + m] = Dot(point(xp(val), y), radius=0.082, color=color)
        for tick in (-35, -5, 25):
            objects.append(txt(str(tick).replace('-', '−'), xp(tick), -1.36, 17, MUTED, align='center'))
        objects.append(txt('Effect (mmHg)', (x0 + x1) / 2, -1.78, 20, MUTED, align='center'))
        return layer.group('drop/' + view, *objects)
    if view == 'bp_base':
        rows = [
            ('Cohort', '16 adults', LIGHT),
            ('Synthetic effect', signed(truth('bp'), 0) + ' mmHg', MINT),
        ]
    elif view == 'bp_neutral_scores':
        rows = [('Fixed forecast mean', f'{v.score.mean():.0f} mmHg', LIGHT)]
    elif view in ('bp_assign_scores', 'bp_swap_scores'):
        c, t = v.means('score')
        rows = [
            ('Control forecast', f'{c:.2f}', BLUE),
            ('Treated forecast', f'{t:.2f}', AMBER),
            ('Forecast gap', signed(t - c) + ' mmHg', MINT),
        ]
    elif view == 'bp_estimates':
        rows = [
            (label, signed(compare('bp', ids, m).difference('residual')) + ' mmHg', color)
            for label, m, color in [
                ('Raw', 'raw', LIGHT),
                ('Single forecast', 'single', LILAC),
                ('Rich forecast', 'rich', MINT),
            ]
        ]
    elif view == 'bp_rich_spread':
        rows = [
            (label, f'{untreated_sd("bp",m):g} mmHg', color)
            for label, m, color in [
                ('Single forecast', 'single', LILAC),
                ('Rich forecast', 'rich', MINT),
            ]
        ]
    elif view == 'bp_reverse_summary':
        rows = [
            (label, f'{distribution("bp",m).std():.2f} mmHg', color)
            for label, m, color in [('Raw', 'raw', LIGHT), ('Reverse forecast', 'reverse', LILAC)]
        ]
    else:
        field = 'residual' if mode == 'residual' else 'observed'
        c, t = v.means(field)
        rows = [
            ('Control mean', f'{c:.2f}', BLUE),
            ('Treatment mean', f'{t:.2f}', AMBER),
            ('Treated − control', signed(t - c) + ' mmHg', MINT),
        ]
    heading = {
        'bp_rich_spread': 'Untreated residual SD',
        'bp_reverse_summary': 'Randomization SE',
        'bp_neutral_scores': 'Before assignment',
        'bp_estimates': 'Same assignment',
        'bp_drop_demo': 'Estimate by method',
        'bp_drop_counter': 'Estimate by method',
        'bp_assign_scores': 'Before outcomes',
        'bp_swap_scores': 'After swapping arms',
    }.get(view, '12-week trial')
    sidebar(layer, view, heading, rows)
    return layer


def scatter(view):
    layer = Layers()
    people = cohort('bp')
    xp = lambda x: -5.64 + (x - 100) / 90 * 7.56
    yp = lambda y: -1.28 + (y - 100) / 90 * 3.02
    objs = [
        txt('Untreated follow-up (mmHg)', -6.22, 2.27, 23, WHITE),
        txt('Baseline pressure (mmHg)', -1.80, -2.01, 22, MUTED, align='center'),
    ]
    for n in (100, 120, 140, 160, 180):
        objs.extend(
            [
                line(xp(100), yp(n), xp(190), yp(n)),
                txt(str(n), xp(100) - 0.16, yp(n), 18, MUTED, align='right'),
                txt(str(n), xp(n), -1.57, 18, MUTED, align='center'),
            ]
        )
    layer.group('scatter/axes', *objs)
    for p in people:
        layer.participant(
            f'bp/{p.id}', marker(xp(p.x), yp(p.y0), r=0.075), p.id, p.y0, None, 'synthetic y0'
        )
    if view != 'bp_scatter':
        layer.group(
            'scatter/diagonal', line(xp(100), yp(100), xp(190), yp(190), MUTED, 2.3, dashed=True)
        )
    if view == 'bp_slope':
        s = lambda x: forecast('bp', x, 0, 'single')
        layer.group(
            'scatter/forecast',
            line(xp(100), yp(s(100)), xp(190), yp(s(190)), MINT, 4),
            *[Dot(point(xp(x), yp(s(x))), radius=0.08, color=MINT) for x in (115, 175)],
        )
        sidebar(
            layer,
            view,
            'Baseline → forecast',
            [(f'{x} mmHg', f'{s(x):.0f} mmHg', MINT) for x in (115, 175)],
        )
    else:
        sidebar(
            layer,
            view,
            'Simulation view',
            (
                [('Untreated outcomes', '16 people', LIGHT), ('Baseline weight', '1 for change', MUTED)]
                if view == 'bp_diagonal'
                else [('Untreated outcomes', '16 people', LIGHT)]
            ),
        )
    return layer
