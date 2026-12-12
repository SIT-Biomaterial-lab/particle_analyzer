import csv
import os

import matplotlib.pyplot as plt
import numpy as np
import pytest

import main as main_module
from modules import BatchParticleAnalyzer, Config, ImageInterface, ParticleAnalyzer
from modules.stats import Stats
from tests.conftest import CIRCLES


def build_batch(paths: list[str], config: Config | None = None):
    config = config or Config()
    analyzers = [ParticleAnalyzer(config, ImageInterface(config, path)) for path in paths]
    batch = BatchParticleAnalyzer(analyzers, config)
    batch.run_analysis()
    return batch


@pytest.fixture
def captured_hist(monkeypatch):
    """plt.hist に渡されたビンと、描かれた棒の高さを記録する"""
    calls = []
    original = plt.hist

    def spy(x, **kwargs):
        result = original(x, **kwargs)
        edges = result[1]
        calls.append({"widths": np.diff(edges), "heights": result[0], "range": kwargs["range"]})
        return result

    monkeypatch.setattr(plt, "hist", spy)
    return calls


def read_csv(path: str):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.reader(f))


def test_diameters_match_the_drawn_circles(write_stack, in_tmp_dir):
    batch = build_batch([write_stack("a.tif")])
    analyzer = batch.particle_analyzers[0]

    diameters, target_z = analyzer._get_diameters()

    expected = sorted(2 * r / Config.DOTS_PER_MICRON for _, _, r in CIRCLES)
    assert target_z is None
    assert len(diameters) == len(expected)
    # 現在のセグメンテーションは粒子の縁を境界線として削るため、直径は描いた円より3px弱小さく出る。
    # この性質が意図せず変わったときに気づけるように、ずれの幅を固定している。
    for measured, drawn in zip(sorted(diameters), expected):
        shrink_px = (drawn - measured) * Config.DOTS_PER_MICRON
        assert 0 <= shrink_px <= 3.5


def test_scale_changes_the_diameters(write_stack, in_tmp_dir):
    path = write_stack("a.tif")
    config = Config()
    config.DOTS_PER_MICRON = Config.DOTS_PER_MICRON * 2

    default = build_batch([path]).particle_analyzers[0]._get_diameters()[0]
    doubled = build_batch([path], config).particle_analyzers[0]._get_diameters()[0]

    assert sorted(doubled) == pytest.approx([d / 2 for d in sorted(default)])


@pytest.mark.parametrize(
    "kwargs, step",
    [({}, 0.5), ({"bin_width": 0.3}, 0.3), ({"xlim": (0, 10), "bin_width": 0.2}, 0.2), ({"upper_limit": 8}, 0.5)],
)
def test_histogram_bin_width_is_the_requested_one(write_stack, in_tmp_dir, captured_hist, kwargs, step):
    batch = build_batch([write_stack("a.tif"), write_stack("b.tif", circles=CIRCLES[:2])])

    batch.plot_diameter_histogram(**kwargs)

    assert len(captured_hist) == 2
    for call in captured_hist:
        assert call["widths"] == pytest.approx(step)
    # 全画像で同じ範囲のヒストグラムになっている
    assert captured_hist[0]["range"] == captured_hist[1]["range"]


def test_histogram_y_axis_is_based_on_the_same_bins_as_the_plot(write_stack, in_tmp_dir, captured_hist):
    batch = build_batch([write_stack("a.tif")])
    analyzer = batch.particle_analyzers[0]

    batch.plot_diameter_histogram(bin_width=0.3)

    _, quantity = analyzer.calc_mode_bin(0.3, True, xlim=captured_hist[0]["range"])
    assert quantity == pytest.approx(max(captured_hist[0]["heights"]))


@pytest.mark.parametrize("upper_limit", [3, 0.5, 8])
def test_histogram_with_small_upper_limit_does_not_crash(write_stack, in_tmp_dir, upper_limit):
    batch = build_batch([write_stack("a.tif")])
    batch.plot_diameter_histogram(upper_limit=upper_limit)
    assert os.path.exists("dist/histogram/a-full.png")


def test_image_without_particles_does_not_stop_the_batch(write_stack, in_tmp_dir, capsys):
    batch = build_batch([write_stack("a.tif"), write_stack("empty.tif", circles=[])])

    batch.output_particle_image()
    batch.plot_diameter_histogram()
    batch.output_diameter_csv()
    batch.output_summary_csv()
    for analyzer in batch.particle_analyzers:
        analyzer.output_summary_csv()
        analyzer.print_summary()

    assert os.path.exists("dist/histogram/a-full.png")
    assert not os.path.exists("dist/histogram/empty-full.png")
    assert read_csv("dist/csv/empty-full.csv") == [["No.", "diameter[um]"]]
    rows = read_csv("dist/summary/batch_summary.csv")
    assert [row[0] for row in rows] == ["Filename", "a", "empty"]
    assert rows[1][1] == str(len(CIRCLES))
    assert rows[2][1] == "0"


def test_batch_with_only_empty_images_does_not_crash(write_stack, in_tmp_dir):
    batch = build_batch([write_stack("empty.tif", circles=[])])
    batch.plot_diameter_histogram()
    batch.output_summary_csv()
    assert os.path.exists("dist/summary/batch_summary.csv")


def test_z_is_one_based_and_validated(write_stack, in_tmp_dir):
    analyzer = build_batch([write_stack("a.tif", slices=3)]).particle_analyzers[0]

    assert analyzer._get_diameters(z=1)[1] == 1
    assert analyzer._get_diameters(z=3)[1] == 3
    for invalid in (0, 4, -1):
        with pytest.raises(ValueError, match="1 から 3"):
            analyzer._get_diameters(z=invalid)


def test_diameter_csv_has_no_blank_lines(write_stack, in_tmp_dir):
    batch = build_batch([write_stack("a.tif")])
    batch.output_diameter_csv()

    with open("dist/csv/a-full.csv", "rb") as f:
        raw = f.read()
    assert raw.startswith(b"\xef\xbb\xbf")
    assert b"\r\r\n" not in raw
    assert len(read_csv("dist/csv/a-full.csv")) == len(CIRCLES) + 1


def test_print_summary_reports_the_interquartile_range(write_stack, in_tmp_dir, capsys):
    analyzer = build_batch([write_stack("a.tif")]).particle_analyzers[0]
    diameters, _ = analyzer._get_diameters()
    capsys.readouterr()

    analyzer.print_summary()

    expected = np.percentile(diameters, 75) - np.percentile(diameters, 25)
    assert expected > 0
    assert f"四分位範囲:  {expected}" in capsys.readouterr().out


def test_stats_of_empty_data_are_zero():
    stats = Stats.summary_statistics([])
    assert all(value == 0 for value in stats.values())


def test_unreadable_image_is_a_clear_error(tmp_path):
    path = tmp_path / "broken.tif"
    path.write_bytes(b"this is not a tiff")
    config = Config()
    with pytest.raises(ValueError, match="読み込めませんでした"):
        ParticleAnalyzer(config, ImageInterface(config, str(path)))


def test_main_with_paths_and_scale_from_command_line(write_stack, in_tmp_dir, capsys):
    write_stack("data/a.tif")
    write_stack("data/b.tiff")

    main_module.main(["data", "--scale", "1024", "212.13"])

    assert "スケール: 4.8272 px/μm" in capsys.readouterr().out
    assert sorted(os.listdir("dist/histogram/data")) == ["a-full.png", "b-full.png"]
    assert [row[0] for row in read_csv("dist/summary/batch_summary.csv")] == ["Filename", "a", "b"]


def test_main_with_placeholder_paths_explains_the_problem(in_tmp_dir):
    with pytest.raises(SystemExit, match="path/to/binary_image_stack_01.tif"):
        main_module.main([])


@pytest.mark.parametrize("bin_width, upper_limit", [(0.5, 8), (0.3, 8), (0.5, 4)])
def test_overflow_particles_are_drawn_in_the_last_bin(write_stack, in_tmp_dir, captured_hist, bin_width, upper_limit):
    batch = build_batch([write_stack("a.tif")])
    diameters, _ = batch.particle_analyzers[0]._get_diameters()
    overflow = sum(d >= upper_limit for d in diameters)
    assert 0 < overflow < len(diameters)

    batch.plot_diameter_histogram(bin_width=bin_width, upper_limit=upper_limit, density=False)

    assert captured_hist[0]["heights"][-1] == overflow
    assert sum(captured_hist[0]["heights"]) == len(diameters)


def test_xlim_lower_bound_is_kept_with_upper_limit(write_stack, in_tmp_dir, captured_hist):
    batch = build_batch([write_stack("a.tif")])

    batch.plot_diameter_histogram(xlim=(5, 10), upper_limit=8)

    assert captured_hist[0]["range"] == (5, pytest.approx(8.5))
    assert captured_hist[0]["widths"] == pytest.approx(0.5)
