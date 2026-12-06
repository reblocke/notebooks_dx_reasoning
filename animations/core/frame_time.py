"""Recognize a frame boundary even when its JSON seconds have a repeating decimal."""
from fractions import Fraction


def frame_count(duration, fps):
    count = Fraction(str(duration)) * fps
    nearest = round(count)
    if nearest <= 0 or abs(count-nearest) > Fraction(1, 10**9):
        raise ValueError('Duration is not a positive integral frame count')
    return nearest
