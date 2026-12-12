import pytest

from modules.utils import clip_to_overflow_bin, decode_paths, histogram_bins


def test_decode_paths_directory_accepts_tif_and_tiff_in_any_case(write_stack, tmp_path):
    write_stack("data/a.tif")
    write_stack("data/b.tiff")
    write_stack("data/c.TIF")
    (tmp_path / "data" / "memo.txt").write_text("not an image")

    decoded = decode_paths([str(tmp_path / "data")])

    assert [(p.split("/")[-1], parent) for p, parent in decoded] == [
        ("a.tif", "data"),
        ("b.tiff", "data"),
        ("c.TIF", "data"),
    ]


def test_decode_paths_single_file(write_stack):
    path = write_stack("a.tiff")
    assert decode_paths([path]) == [(path, None)]


def test_decode_paths_missing_path_is_an_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="見つかりません"):
        decode_paths([str(tmp_path / "typo.tif")])


def test_decode_paths_directory_without_tiff_is_an_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="TIFF画像"):
        decode_paths([str(tmp_path)])


def test_decode_paths_non_tiff_file_is_an_error(tmp_path):
    path = tmp_path / "a.png"
    path.write_bytes(b"")
    with pytest.raises(ValueError, match="TIFF画像"):
        decode_paths([str(path)])


def test_decode_paths_empty_list_is_an_error():
    with pytest.raises(ValueError, match="指定されていません"):
        decode_paths([])


@pytest.mark.parametrize(
    "step, max_value",
    [(0.5, 16.36), (0.3, 16.36), (0.2, 10.0), (0.1, 0.7), (0.1, 1.1), (0.5, 0.0)],
)
def test_histogram_bins_width_equals_step(step, max_value):
    bins, (low, high) = histogram_bins(step, max_value)
    assert low == 0.0
    assert (high - low) / bins == pytest.approx(step)
    assert high >= max_value


def test_histogram_bins_with_xlim_is_aligned_to_step():
    assert histogram_bins(0.2, 99.0, xlim=(0, 10)) == (50, (0, pytest.approx(10.0)))
    bins, (low, high) = histogram_bins(0.3, 99.0, xlim=(0, 10))
    assert (bins, low, high) == (34, 0, pytest.approx(10.2))


def test_histogram_bins_with_upper_limit_adds_one_overflow_bin():
    assert histogram_bins(0.5, 99.0, upper_limit=3) == (7, (0.0, 3.5))


def test_histogram_bins_reuses_range_consistently():
    """バッチ側で決めた範囲を個別の画像に渡しても、同じビンになる"""
    bins, x_range = histogram_bins(0.5, 16.36)
    assert histogram_bins(0.5, 3.0, xlim=x_range) == (bins, x_range)


def test_histogram_bins_rejects_non_positive_step():
    with pytest.raises(ValueError):
        histogram_bins(0, 10)


def test_histogram_bins_with_xlim_and_upper_limit_keeps_the_lower_bound():
    bins, (low, high) = histogram_bins(0.5, 99.0, xlim=(5, 10), upper_limit=8)
    assert (bins, low, high) == (7, 5, pytest.approx(8.5))


@pytest.mark.parametrize("step, upper_limit", [(0.5, 8), (0.3, 8), (0.5, 3), (0.1, 0.5)])
def test_overflow_values_fall_in_the_last_bin(step, upper_limit):
    import numpy as np

    values = [upper_limit - step * 1.5, upper_limit, upper_limit * 3]
    bins, range_ = histogram_bins(step, max(values), upper_limit=upper_limit)

    hist, edges = np.histogram(clip_to_overflow_bin(values, upper_limit, range_, step), bins=bins, range=range_)

    assert hist[-1] == 2
    assert hist.sum() == 3
    # 上限値未満の値が最後のビンに混ざらない
    assert edges[-2] >= upper_limit - 1e-9
