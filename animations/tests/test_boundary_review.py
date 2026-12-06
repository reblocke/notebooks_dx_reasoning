"""Decode small H.264 movies with good, blank, early, late and missing cuts."""
import json

import av
from PIL import Image, ImageDraw
import pytest

from core.boundary_review import inspect_cuts
from scripts.finalize_film import require_cut_review


TIMING = {'grid_fps': 15, 'cues': [
    {'beat_id': 'prior', 'start_frame': 0, 'end_frame': 6},
    {'beat_id': 'result', 'start_frame': 6, 'end_frame': 12},
]}


def render_movie(path, fps, *, shift=0, frozen_title=False, blank_frame=None,
                 blank_color='black', chrome=False, moving_body=False):
    boundary = 6 * fps // 15
    with av.open(str(path), 'w') as container:
        stream = container.add_stream('libx264', rate=fps)
        stream.width, stream.height = 320, 180
        stream.pix_fmt = 'yuv420p'
        for i in range(2 * boundary):
            after = i >= boundary + shift and not frozen_title
            image = Image.new('RGB', (320, 180), '#111827')
            draw = ImageDraw.Draw(image)
            draw.text((75, 11), 'SECOND RESULT' if after else 'PRETEST ODDS', fill='white')
            draw.text((90, 159), 'Explanatory caption', fill='white')
            x = 20 + (i * 4 if moving_body else 0)
            draw.rectangle((x, 70, x + 65, 98), fill='#56B4E9')
            if i == blank_frame:
                if chrome:
                    draw.rectangle((0, 30, 319, 151), fill=blank_color)
                else:
                    image.paste(blank_color, (0, 0, 320, 180))
            container.mux(stream.encode(av.VideoFrame.from_image(image)))
        container.mux(stream.encode())


@pytest.mark.parametrize('fps', [15, 30])
def test_exact_cut_with_stationary_body_round_trips(tmp_path, fps):
    movie, receipt = tmp_path / 'film.mp4', tmp_path / 'cuts.json'
    render_movie(movie, fps)
    result = inspect_cuts(movie, TIMING, fps, tmp_path, receipt)
    before, after = result['cuts'][0]['frames']
    assert [before, after] == [6 * fps // 15 - 1, 6 * fps // 15]
    assert (tmp_path / f'cut_frame_{after}.png').is_file()
    assert (tmp_path / 'slide_boundaries.jpg').is_file()
    assert result == json.loads(receipt.read_text())
    require_cut_review(result, TIMING, fps, result['video_sha256'])
    for change in ({'version': 1}, {'video_sha256': 'another movie'}, {'status': 'failed'},
                   {'cuts': []}, {'fps': 24}, {'cuts': [{'beat_id': 'result', 'frames': [0, 1]}]}):
        with pytest.raises(ValueError, match='cut review'):
            require_cut_review(result | change, TIMING, fps, result['video_sha256'])


@pytest.mark.parametrize('blank_frame', [5, 6])
@pytest.mark.parametrize('color,chrome', [('black', False), ('white', False),
                                         ('#121925', True), ('black', True)])
def test_blank_teaching_area_on_either_side(tmp_path, blank_frame, color, chrome):
    movie, receipt = tmp_path / 'film.mp4', tmp_path / 'cuts.json'
    receipt.write_text('{"status": "passed"}')
    render_movie(movie, 15, blank_frame=blank_frame, blank_color=color, chrome=chrome)
    with pytest.raises(ValueError, match='Empty teaching area'):
        inspect_cuts(movie, TIMING, 15, tmp_path, receipt)
    assert not receipt.exists()


@pytest.mark.parametrize('fps', [15, 30])
@pytest.mark.parametrize('shift,frozen,motion', [(-1, False, True), (1, False, True),
                                               (0, True, False), (0, True, True)])
def test_slide_title_must_change_on_the_scheduled_frame(tmp_path, fps, shift, frozen, motion):
    movie = tmp_path / 'film.mp4'
    render_movie(movie, fps, shift=shift, frozen_title=frozen, moving_body=motion)
    with pytest.raises(ValueError, match='Title does not switch'):
        inspect_cuts(movie, TIMING, fps, tmp_path, tmp_path / 'cuts.json')
