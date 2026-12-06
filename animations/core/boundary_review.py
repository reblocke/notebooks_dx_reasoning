"""Inspect decoded frames on both sides of every hard cut in a spoken film."""
import hashlib
import json

import av
import numpy as np
from PIL import Image, ImageDraw


def inspect_cuts(movie, timing, fps, directory, receipt):
    stride = fps // timing['grid_fps']
    frames = {}
    pairs = []
    for cue in timing['cues'][1:]:
        index = cue['start_frame'] * stride
        pairs.append((cue['beat_id'],index-1,index))
    needed = {i for _, a, b in pairs for i in (a,b)}
    with av.open(str(movie)) as container:
        for i, frame in enumerate(container.decode(video=0)):
            if i in needed:
                img = frame.to_image().convert('RGB')
                frames[i] = img
                img.save(directory / f'cut_frame_{i}.png')
            if len(frames) == len(needed):
                break
    if frames.keys() != needed:
        raise ValueError('A decoded slide boundary is missing')
    records = []
    sheet = Image.new('RGB', (640,208*len(pairs)), '#111827')
    draw = ImageDraw.Draw(sheet)
    for r,(name,a,b) in enumerate(pairs):
        masks = []
        for col, i in enumerate((a,b)):
            im = frames[i].resize((320,180))
            sheet.paste(im,(col*320,r*208+22))
            # Ignore constant title, footer and caption. Inspect the teaching content.
            crop = np.asarray(im,dtype=np.int16)[30:151,10:310]
            background = np.array([17,24,39])
            masks.append(float((np.max(abs(crop-background),axis=2)>35).mean()))
        if min(masks) < .001:
            raise ValueError(f'Empty content area at cut to {name}')
        draw.text((6,r*208+4), f'{name}    frames {a} / {b}', fill='white')
        records.append(dict(beat_id=name,frames=[a,b],content_fraction=masks))
    sheet.save(directory/'slide_boundaries.jpg',quality=94)
    result = dict(status='passed',video_sha256=hashlib.sha256(movie.read_bytes()).hexdigest(),cuts=records)
    receipt.write_text(json.dumps(result,indent=2)+'\n')
    return result
