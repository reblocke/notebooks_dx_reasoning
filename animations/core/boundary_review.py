"""Check the teaching area and slide titles at the exact decoded cut frames."""
from itertools import pairwise
import hashlib
import json

import av
import numpy as np
from PIL import Image, ImageDraw


# SpokenScene keeps the title, teaching area and caption in separate bands.
# Use the same thumbnail coordinates for both production resolutions.
THUMBNAIL = (320, 180)
MAX_TITLE_DISTANCE = 0.12  # tolerate changed edge pixels after H.264 compression
CUT_REVIEW_VERSION = 2


def foreground(region, threshold):
    background = np.median(region, axis=(0, 1))
    return np.max(np.abs(region - background), axis=2) > threshold


def title_distance(first, second):
    """Fraction of the combined title ink that appears in just one frame."""
    union = np.count_nonzero(first | second)
    return np.count_nonzero(first ^ second) / max(1, union)


def inspect_cuts(movie, timing, fps, directory, receipt):
    receipt.unlink(missing_ok=True)
    grid = timing['grid_fps']
    if fps < grid or fps % grid:
        raise ValueError('Frame rate must be an integer multiple of the slide grid')
    stride = fps // grid
    cues = timing['cues']
    starts = [cue['start_frame'] * stride for cue in cues]
    references = [(start + cue['end_frame'] * stride) // 2
                  for start, cue in zip(starts, cues, strict=True)]
    boundaries = {i for start in starts[1:] for i in (start - 1, start)}
    needed = boundaries.union(references)
    titles = {}
    thumbnails = {}
    occupancy = {}
    with av.open(str(movie)) as container:
        for i, frame in enumerate(container.decode(video=0)):
            if i not in needed:
                continue
            image = frame.to_image().convert('RGB')
            small = image.resize(THUMBNAIL)
            pixels = np.asarray(small)
            titles[i] = foreground(pixels[10:29, 8:312], 65)
            if i in boundaries:
                image.save(directory / f'cut_frame_{i}.png')
                thumbnails[i] = small
                occupancy[i] = float(foreground(pixels[30:151, 10:310], 35).mean())
            if len(titles) == len(needed):
                break
    if titles.keys() != needed:
        raise ValueError('A decoded slide boundary or reference frame is missing')

    records = []
    sheet = Image.new('RGB', (640, 208 * max(1, len(cues) - 1)), '#111827')
    draw = ImageDraw.Draw(sheet)
    for row, (outgoing, incoming) in enumerate(pairwise(references)):
        name = cues[row + 1]['beat_id']
        after = starts[row + 1]
        before = after - 1
        content = [occupancy[before], occupancy[after]]
        if min(content) < .001:
            raise ValueError(f'Empty teaching area at cut to {name} (frames {before}, {after})')

        # Match each side to the stationary title inside its own slide. Motion
        # in the teaching area alone must never count as the scheduled cut.
        sides = ((before, outgoing, incoming), (after, incoming, outgoing))
        distances = []
        for actual, expected, other in sides:
            distance = title_distance(titles[actual], titles[expected])
            other_distance = title_distance(titles[actual], titles[other])
            if (not titles[actual].any() or distance > MAX_TITLE_DISTANCE
                    or other_distance - distance <= MAX_TITLE_DISTANCE):
                raise ValueError(f'Title does not switch at cut to {name} (frame {actual})')
            distances.append(distance)
        for column, index in enumerate((before, after)):
            sheet.paste(thumbnails[index], (column * 320, row * 208 + 22))
        draw.text((6, row * 208 + 4), f'{name}    frames {before} / {after}', fill='white')
        records.append(dict(beat_id=name, frames=[before, after], content_fraction=content,
                            reference_frames=[outgoing, incoming], title_distance=distances))

    sheet.save(directory / 'slide_boundaries.jpg', quality=94)
    result = dict(version=CUT_REVIEW_VERSION, status='passed', fps=fps,
                  video_sha256=hashlib.sha256(movie.read_bytes()).hexdigest(), cuts=records)
    temporary = receipt.with_suffix('.tmp')
    temporary.write_text(json.dumps(result, indent=2) + '\n')
    temporary.replace(receipt)
    return result
