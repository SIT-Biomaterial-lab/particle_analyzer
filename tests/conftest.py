import os
import sys

# 画面のない環境でもヒストグラムを保存できるようにする
os.environ.setdefault("MPLBACKEND", "Agg")

# リポジトリのルートから modules と main を import できるようにする
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2  # noqa: E402
import numpy as np  # noqa: E402
import pytest  # noqa: E402


def make_stack(circles: list[tuple[int, int, int]], slices: int = 3, size: int = 512):
    """指定した円（x, y, 半径[px]）を全スライスに描いた二値画像スタックを作る"""
    stack = []
    for _ in range(slices):
        img = np.zeros((size, size), np.uint8)
        for x, y, r in circles:
            cv2.circle(img, (x, y), r, 255, cv2.FILLED)
        stack.append(img)
    return stack


# 互いに重ならない円。半径は 10, 15, 20, 25, 30 px
CIRCLES = [(60, 60, 10), (160, 80, 15), (300, 100, 20), (120, 250, 25), (350, 350, 30)]


@pytest.fixture
def write_stack(tmp_path):
    """tmp_path以下にTIFFスタックを書き出す関数を返す"""

    def _write(relative_path: str, circles=CIRCLES, slices: int = 3):
        path = tmp_path / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        # cv2.imwritemulti は拡張子で形式を決めるため、いったん .tif で書いてから目的の名前にする
        tmp_file = tmp_path / "_tmp.tif"
        assert cv2.imwritemulti(str(tmp_file), make_stack(circles, slices))
        tmp_file.replace(path)
        return str(path)

    return _write


@pytest.fixture
def in_tmp_dir(tmp_path, monkeypatch):
    """出力先の dist がテスト用ディレクトリに作られるように、作業ディレクトリを移す"""
    monkeypatch.chdir(tmp_path)
    return tmp_path
