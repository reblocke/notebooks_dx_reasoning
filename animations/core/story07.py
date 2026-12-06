"""Finite-population calculations for the covariate adjustment film (no Manim)."""

from dataclasses import dataclass
from functools import cache
from itertools import combinations
from pathlib import Path
import csv
import hashlib
import json
import math

import numpy as np


DATA = Path(__file__).resolve().parents[1] / 'data' / 'covariate_adjustment'
DEMO = (2, 4, 6, 8, 9, 11, 13, 16)
COUNTER = tuple(range(1, 17, 2))
HEIGHT_DEMO = (2, 4, 6, 8)
METHODS = ('raw', 'single', 'rich', 'reverse')


@dataclass(frozen=True)
class Person:
    id: int
    x: float
    z: float
    y0: float
    y1: float


def validate_fixtures(folder=DATA):
    for name, expected in json.loads((folder / 'files.json').read_text()).items():
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f'Covariate adjustment input has changed: {name}')


@cache
def cohort(example):
    if example not in ('height', 'bp'):
        raise ValueError(f'Unknown cohort {example}')
    with (DATA / f'{example}_participants.csv').open(newline='') as source:
        return tuple(
            Person(int(r['id']), float(r['x']), float(r.get('z', 0)), float(r['y0']), float(r['y1']))
            for r in csv.DictReader(source)
        )


def forecast(example, x, z, method):
    """The score has access only to baseline information."""
    if method == 'raw':
        return 0.0
    if method not in METHODS:
        raise ValueError(f'Unknown forecast {method}')
    if example == 'height':
        return 0.0 if method == 'reverse' else x
    if example != 'bp':
        raise ValueError(f'Unknown cohort {example}')
    single = 145 + 0.6 * (x - 145)
    if method == 'reverse':
        return 145 - 0.6 * (x - 145)
    return single + math.sqrt(112) * z if method == 'rich' else single


def arm_means(values, assigned):
    return (float(np.mean(values[~assigned])), float(np.mean(values[assigned])))


@dataclass
class Comparison:
    ids: tuple
    assigned: np.ndarray
    observed: np.ndarray
    score: np.ndarray
    residual: np.ndarray

    def means(self, field):
        return arm_means(getattr(self, field), self.assigned)

    def difference(self, field):
        control, treated = self.means(field)
        return treated - control

    def standardize(self):
        c, t = self.means('residual')
        return self.score + c, self.score + t


def compare(example, treated, method='raw'):
    people = cohort(example)
    ids = tuple(p.id for p in people)
    assigned = np.isin(ids, treated)
    if len(treated) != len(ids) // 2 or assigned.sum() != len(treated):
        raise ValueError('Expected a distinct balanced set of treatment IDs')
    observed = np.array([p.y1 if arm else p.y0 for p, arm in zip(people, assigned)])
    scores = np.array([forecast(example, p.x, p.z, method) for p in people])
    return Comparison(ids, assigned, observed, scores, observed - scores)


def allocation_estimates(people, scores):
    """One row per balanced assignment, in lexicographic order of treatment IDs."""
    n = len(people)
    half = n // 2
    if n % 2 or len(scores) != n:
        raise ValueError('Balanced allocation requires even N and one score per person')
    # The treated sum comes from Y(1), the complementary control sum from Y(0).
    treated = np.asarray(list(combinations(range(n), half)))
    r0 = np.array([p.y0 for p in people]) - scores
    r1 = np.array([p.y1 for p in people]) - scores
    return (r1[treated].sum(axis=1) - (r0.sum() - r0[treated].sum(axis=1))) / half


@cache
def distribution(example, method):
    people = cohort(example)
    scores = np.array([forecast(example, p.x, p.z, method) for p in people])
    values = allocation_estimates(people, scores)
    values.setflags(write=False)
    return values


def untreated_sd(example, method):
    return float(np.std([p.y0 - forecast(example, p.x, p.z, method) for p in cohort(example)], ddof=1))


def truth(example):
    return float(np.mean([p.y1 - p.y0 for p in cohort(example)]))


def interval(method, per_arm=100):
    se = untreated_sd('bp', method) * math.sqrt(2 / per_arm)
    center = truth('bp')
    return se, (center - 1.96 * se, center + 1.96 * se)


def binary_example():
    control = np.array([0.10, 0.60])
    common_or = 0.5
    treated = common_or * control / (1 - control + common_or * control)
    pc, pt = control.mean(), treated.mean()
    marginal_or = (pt / (1 - pt)) / (pc / (1 - pc))
    return control, treated, common_or, marginal_or


def signed(value, decimals=2):
    return (
        f'{value:+.{decimals}f}'.replace('-', '−')
        if abs(value) >= 0.5 * 10**-decimals
        else f'{0:.{decimals}f}'
    )
