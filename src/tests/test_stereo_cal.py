"""Known camera geometry, projected boards and real checkerboard detection."""

import json

import pytest

pytest.importorskip("cv2", reason="Install the stereo extra")
import cv2
import numpy as np

from wheelchair.live import stereo_cal as cal
from wheelchair.live.depth import SensorError

pytestmark = pytest.mark.safety


@pytest.fixture(autouse=True, scope="module")
def limit_threads():
    previous = cv2.getNumThreads()
    cv2.setNumThreads(2)
    yield
    cv2.setNumThreads(previous)


def scene(size, baseline, tilt=True):
    """Project an independent pair with different lenses and a slight yaw offset."""
    w, h = size
    fn, fw = cal.FOCALS[size]
    kn = np.array([[fn * 1.01, 0, w / 2 + 7], [0, fn * 1.01, h / 2 - 5], [0, 0, 1]])
    kw = np.array([[fw * 0.99, 0, w / 2 - 9], [0, fw * 0.99, h / 2 + 5], [0, 0, 1]])
    dn = np.array([0.03, -0.01, 0, 0, 0])
    dw = np.array([-0.333, 0.15, 0, 0, 0])
    rotation = cv2.Rodrigues(np.array([0.002, -0.013, 0.005]))[0]
    origin = np.array([baseline, 0.6, 0.5])
    grid = np.indices((6, 9))[::-1].reshape(2, -1).T
    board = np.zeros((54, 3), np.float32)
    board[:, :2] = (grid - [4, 2.5]) * 25
    rng = np.random.default_rng(402)
    views = []
    for i in range(cal.MIN_VIEWS):
        r = rng.uniform(-0.5, 0.5, 3) * ([1, 1, 0.25] if tilt else [0, 0, 0.25])
        z = fn * 200 / w / rng.uniform(0.26, 0.40)
        p = np.array([((i % 4) - 1.5) * 0.12 * w / fn, (i // 4 - 1.5) * 0.12 * h / fn, 1]) * z
        a = cv2.projectPoints(board, r, p, kn, dn)[0]
        b = cv2.projectPoints(
            board, rotation @ cv2.Rodrigues(r)[0], rotation @ (p - origin), kw, dw
        )[0]
        pair = np.stack([a, b]).reshape(2, 54, 2)
        pair += rng.normal(0, 0.08, pair.shape)
        assert ((pair > 0) & (pair < size)).all()
        views.append(pair)
    fit = cal.Calibrator(25)
    fit.views, fit.size = views, size
    return fit


@pytest.mark.parametrize("size", list(cal.FOCALS))
@pytest.mark.parametrize("baseline", [38, -45])
def test_solve_and_reload_both_lenses_and_orders(size, baseline, tmp_path):
    fit = scene(size, baseline)
    solved = fit.solve("rig")
    path = tmp_path / "calibration.json"
    solved.save(path)
    with pytest.raises(FileExistsError):
        solved.save(path)
    with pytest.raises(SensorError, match="this unit"):
        cal.Calibration.load(path, "other")
    loaded = cal.Calibration.load(path, "rig")
    assert loaded.size == size
    narrow, wide, fx, distance = loaded.rectification()
    assert distance == pytest.approx(baseline, abs=1.0)
    assert fx == pytest.approx(cal.FOCALS[size][0] * 1.01 * 400 / size[0], rel=0.015)
    for x, y in (narrow, wide):
        assert x.shape == y.shape == (240, 400)
        assert x.dtype == y.dtype == np.float32
        assert x[0, 0] == y[0, 0] == -1
        assert x[120, 200] > 0 and y[120, 200] > 0
    path.write_bytes(path.read_bytes().replace(b"25.0", b"30.0"))
    with pytest.raises(SensorError, match="damaged"):
        cal.Calibration.load(path, "rig")


def test_detect_real_pattern_and_reject_repeat_or_missing_view():
    fit = cal.Calibrator(25)
    checkerboard = ((np.indices((7, 10)).sum(axis=0) % 2) * 220 + 15).astype(np.uint8)

    def render(cell):
        scene = np.full((1208, 1928), 235, np.uint8)
        x, y = 964 - cell * 5, 604 - cell * 7 // 2
        scene[y : y + cell * 7, x : x + cell * 10] = checkerboard.repeat(cell, 0).repeat(cell, 1)
        return scene

    narrow, wide = render(70), render(16)
    assert not fit.add(narrow, np.zeros_like(wide))
    assert fit.add(narrow, wide)
    assert not fit.add(narrow, wide)
    assert fit.count == 1
    with pytest.raises(SensorError, match="distinct"):
        fit.solve("rig")
    for other in [wide[:, :-2], wide.astype(np.float32), wide[:760, :1344]]:
        with pytest.raises(SensorError, match="luma"):
            fit.add(narrow, other)


@pytest.mark.parametrize("square", [float("nan"), float("inf"), 0, 1, 200, "25", True])
def test_require_real_square_scale(square):
    with pytest.raises(SensorError):
        cal.Calibrator(square)


def test_reject_bad_baselines_and_unvaried_tilts():
    for baseline in [0.1, 168]:
        with pytest.raises(SensorError):
            scene((1928, 1208), baseline).solve("rig")
    with pytest.raises(SensorError):
        scene((1928, 1208), 40, tilt=False).solve("rig")


def test_held_out_pair_never_trains_or_hides_bad_alignment():
    fit = scene((1928, 1208), 40)
    fit.views[3][1, :, 1] += 3
    with pytest.raises(SensorError, match="Held-out"):
        fit.solve("rig")


@pytest.mark.parametrize("bad", [b"", b"[]", b"{", b"{}" + 200_001 * b" ", b'{"unit":"rig"}'])
def test_invalid_file(tmp_path, bad):
    path = tmp_path / "rig.json"
    path.write_bytes(bad)
    with pytest.raises(SensorError):
        cal.Calibration.load(path, "rig")


def test_refit_rejects_invalid_measurements_even_with_checksum(tmp_path):
    path = tmp_path / "rig.json"
    payload = dict(version=1, unit="rig", square_mm=25, size=[1928, 1208], views=[])
    payload["sha256"] = cal._checksum(payload)
    path.write_text(json.dumps(payload))
    with pytest.raises(SensorError, match="measurements"):
        cal.Calibration.load(path, "rig")


@pytest.mark.parametrize("size,baseline", [((1928, 1208), -36), ((1344, 760), 45)])
def test_rendered_boards_to_metric_depth(size, baseline):
    """Exercise both real OpenCV detectors, the fit, remaps and stereo matcher."""
    from wheelchair.live.stereo_depth import StereoDepth

    w, h = size
    fn, fw = cal.FOCALS[size]
    rng = np.random.default_rng(402)

    def render(texture, mm_per_pixel, rotation, center):
        rows, cols = texture.shape
        plane = np.array(
            [
                [mm_per_pixel, 0, (1 - cols) * mm_per_pixel / 2],
                [0, mm_per_pixel, (1 - rows) * mm_per_pixel / 2],
                [0, 0, 1],
            ]
        )
        for focal, position in [(fn, 0), (fw, baseline)]:
            k = np.array([[focal, 0, w / 2], [0, focal, h / 2], [0, 0, 1]])
            pose = np.column_stack((rotation[:, :2], center - [position, 0, 0]))
            image = cv2.warpPerspective(texture, k @ pose @ plane, size, borderValue=230)
            yield cv2.GaussianBlur(image, (3, 3), 0.75)

    board = ((np.indices((7, 10)).sum(axis=0) % 2) * 220 + 15).astype(np.uint8)
    board = board.repeat(80, 0).repeat(80, 1)
    fit = cal.Calibrator(25)
    for i in range(cal.MIN_VIEWS):
        r = rng.uniform(-0.5, 0.5, 3) * [1.0, 1.0, 0.25]
        z = fn * 200 / w / rng.uniform(0.26, 0.38)
        p = np.array([(i % 4 - 1.5) * 0.11 * w / fn, (i // 4 - 1.5) * 0.105 * h / fn, 1]) * z
        assert fit.add(*render(board, 25 / 80, cv2.Rodrigues(r)[0], p))
    matcher = StereoDepth(fit.solve("simulated"))
    texture = rng.integers(0, 255, size=(480, 800), dtype=np.uint8)
    for depth in [300, 600, 950, 1400]:
        target = render(texture, depth * 1.5 / 800, np.eye(3), np.array([0, 0, depth]))
        estimate = matcher.observe(*target)
        assert estimate.depth_mm == pytest.approx(depth, rel=0.07)
