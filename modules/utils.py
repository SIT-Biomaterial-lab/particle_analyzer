import math
import os

TIFF_EXTENSIONS = (".tif", ".tiff")


def is_tiff(path: str) -> bool:
    """拡張子が .tif / .tiff（大文字小文字は区別しない）であるかを返す"""
    return path.lower().endswith(TIFF_EXTENSIONS)


def decode_paths(paths: list[str]):
    """パスのリストを受け取り、ディレクトリ内のすべてのTIFFファイルのパスに展開する

    存在しないパスやTIFFではないファイル、TIFFが1枚もないディレクトリが含まれる場合は、
    黙って無視せずにエラーとする。

    Returns
    -------
    decoded_paths: list[tuple[str, str | None]]
        (画像ファイルのパス, 親ディレクトリ名) のリスト。ファイルを直接指定した場合の親ディレクトリ名はNone
    """
    if not paths:
        raise ValueError("解析する画像が指定されていません。画像ファイルかフォルダのパスを指定してください。")

    decoded_paths = []
    for path in paths:
        if os.path.isdir(path):
            parent_dir = os.path.basename(os.path.normpath(path))
            files = [os.path.join(path, name) for name in os.listdir(path) if is_tiff(name)]
            files = [f for f in files if os.path.isfile(f)]
            if not files:
                raise FileNotFoundError(f"フォルダの中にTIFF画像（.tif / .tiff）がありません: {path}")
            decoded_paths.extend([(f, parent_dir) for f in files])
        elif os.path.isfile(path):
            if not is_tiff(path):
                raise ValueError(f"TIFF画像（.tif / .tiff）ではありません: {path}")
            decoded_paths.append((path, None))
        else:
            raise FileNotFoundError(f"指定されたパスが見つかりません: {path}")
    return sorted(decoded_paths, key=lambda x: x[0])


def histogram_bins(
    step: float,
    max_value: float = 0.0,
    xlim: tuple[float, float] | None = None,
    upper_limit: float | None = None,
) -> tuple[int, tuple[float, float]]:
    """ヒストグラムのビン数と範囲を求める

    ビンの幅が必ず step になるように、範囲の上端を step の整数倍に切り上げる。
    ヒストグラムの描画と、縦軸をそろえるための最頻値の計算の両方でこの関数を使うことで、
    ビンの切り方が食い違わないようにしている。

    Parameters
    ----------
    step: float
        ビン幅
    max_value: float = 0.0
        データの最大値。xlimとupper_limitのどちらも指定しないときに使う
    xlim: tuple[float, float] | None = None
        横軸の範囲。指定したときは下端からstep刻みでビンを切る
    upper_limit: float | None = None
        上限値。指定したときは、上限値以上をまとめる最後のビンを1つ追加する。
        xlimも指定したときは、下端はxlimに従い、上端は上限値で決まる

    Returns
    -------
    bins: int
        ビン数
    range_: tuple[float, float]
        ヒストグラムの範囲
    """
    if step <= 0:
        raise ValueError("ビン幅は0より大きい値を指定してください。")

    def count(width: float) -> int:
        # 10 / 0.2 のような割り算の丸め誤差でビンが1つ増減しないように丸めてから切り上げる
        return max(1, math.ceil(round(width / step, 9)))

    if upper_limit is not None:
        low = xlim[0] if xlim is not None else 0.0
        bins = count(upper_limit - low) + 1
        return bins, (low, low + step * bins)
    if xlim is not None:
        bins = count(xlim[1] - xlim[0])
        return bins, (xlim[0], xlim[0] + step * bins)
    bins = count(max_value) + 1
    return bins, (0.0, step * bins)


def clip_to_overflow_bin(
    values: list[float], upper_limit: float, range_: tuple[float, float], step: float
) -> list[float]:
    """上限値以上の値を、ヒストグラムの最後のビン（上限値以上をまとめるビン）に入る値へ置き換える

    上限値がビン幅の整数倍でないときに上限値そのものへ丸めると、最後のビンの1つ手前に入ってしまう。
    そのため、histogram_binsが返した範囲の最後のビンの中央に置き換える。
    """
    overflow_value = range_[1] - step / 2
    return [overflow_value if v >= upper_limit else v for v in values]
