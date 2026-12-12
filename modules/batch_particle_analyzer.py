from tqdm import tqdm
import csv
import os

from modules.stats import Stats
from modules.particle_analyzer import ParticleAnalyzer, Config
from modules.utils import histogram_bins


class BatchParticleAnalyzer:
    """複数の粒子解析を一括で実行するクラス

    複数のParticleAnalyzerインスタンスを保持し、それぞれの解析や結果出力を一括で実行する。
    また、複数の解析結果をまとめて、正規化されたヒストグラムやサマリーを作成する機能も提供する。
    """

    def __init__(self, particle_analyzers: list[ParticleAnalyzer], config: Config):
        """
        Parameters
        ----------
        particle_analyzers : list[ParticleAnalyzer]
            実行対象のParticleAnalyzerインスタンスのリスト
        config : Config
            解析に使用する設定オブジェクト
        """
        self.particle_analyzers = particle_analyzers
        self.config = config

    def run_analysis(self, strict_tracking: bool = True):
        """登録されているすべてのParticleAnalyzerで解析を実行する"""
        with tqdm(
            total=len(self.particle_analyzers),
            desc="Analyzing",
            leave=True,
            bar_format="{l_bar}{bar} | {n_fmt}/{total_fmt}",
        ) as pbar:
            for analyzer in self.particle_analyzers:
                pbar.set_description(
                    f"Analyzing '{analyzer.image_interface.parent_dir}{analyzer.image_interface.filename}.tif'"
                )
                analyzer.run_analysis(strict_tracking=strict_tracking)
                pbar.update(1)
            pbar.set_description("Completed")
            pbar.close()

    def output_summary_csv(self, ranges: list[tuple[int | None, int | None]] = None, title: str = "batch_summary"):
        """全画像の統計情報をまとめて1つのCSVファイルとして出力する

        各画像の統計情報（平均値、中央値、標準偏差など）と、
        指定された範囲内の粒子の個数や割合をまとめたCSVファイルを出力する。

        Parameters
        ----------
        ranges : list[tuple[int | None, int | None]]
            集計対象とする直径の範囲を指定するタプルのリスト
            例: [(None, 10), (10, 20), (20, None)]
        filename : str = "batch_summary"
            出力するCSVファイルの名前（拡張子なし）
        """
        # 出力する統計情報の列名を準備
        stats_columns = [item.value for item in Stats.get_stats_items()]

        # 範囲指定がある場合の列名を準備
        range_columns = []
        if ranges:
            for min_val, max_val in ranges:
                range_name = (
                    f"{min_val if min_val is not None else '0'}" f"-{max_val if max_val is not None else 'inf'}" f"_μm"
                )
                range_columns.extend([f"Count_{range_name}", f"Percentage_{range_name}"])

        # ヘッダー行を作成
        headers = ["Filename"] + stats_columns + range_columns

        # 各画像の統計情報を収集
        rows = []
        for analyzer in self.particle_analyzers:
            filename = analyzer.image_interface.filename
            diameters, _ = analyzer._get_diameters()

            # 基本統計量を取得
            stats = Stats.summary_statistics(diameters)
            stats_values = [stats[item] for item in Stats.get_stats_items()]

            # 範囲指定がある場合の統計を取得
            range_values = []
            if ranges:
                for min_val, max_val in ranges:
                    count = Stats.frequency_within_range(diameters, min_val, max_val)
                    percentage = Stats.frequency_percentage_within_range(diameters, min_val, max_val)
                    range_values.extend([count, percentage])

            # 1行分のデータを作成
            row = [filename] + stats_values + range_values
            rows.append(row)

        output_dir = self.config.OUTPUT_DIR_SUMMARY
        os.makedirs(output_dir, exist_ok=True)
        output_path = os.path.join(output_dir, f"{title}.csv")

        with open(output_path, "w", newline="", encoding=self.config.CSV_ENCODING) as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            writer.writerows(rows)

        print(f"Batch summary CSV saved to: {output_path}")

    def output_particle_image(self):
        """登録されているすべてのParticleAnalyzerで粒子検出画像を出力する"""
        for analyzer in self.particle_analyzers:
            analyzer.output_particle_image()

    def get_max_diameter(self, single_z: bool = False, z: int | None = None) -> float:
        """全解析結果の中から最大の粒子直径を取得する

        Parameters
        ----------
        single_z : bool = False
            Trueの場合、単一スライスに存在する粒子を対象とする
        z : int | None = None
            直径を取得するzスライスを指定

        Returns
        -------
        float
            最大の粒子直径 (μm)
        """
        return max((analyzer.get_max_diameter(single_z, z) for analyzer in self.particle_analyzers), default=0.0)

    def plot_diameter_histogram(
        self,
        add_title: bool = True,
        single_z: bool = False,
        z: int | None = None,
        density: bool = True,
        xlim: tuple[float, float] | None = None,
        ylim: tuple[float, float] | None = None,
        bin_width: float | None = None,
        upper_limit: float | None = None,
    ):
        """全解析結果の直径ヒストグラムを、スケールを統一してプロットする

        y軸の表示範囲を全画像で統一し、比較しやすくしたヒストグラムを出力する。

        Parameters
        ----------
        add_title : bool = True
            グラフにタイトルを追加するかどうか
        single_z : bool = False
            Trueの場合、単一スライスに存在する粒子を対象とする
        z : int | None = None
            直径を取得するzスライスを指定
        density : bool = True
            Trueの場合、ヒストグラムの縦軸を相対度数とする
        xlim : tuple[float, float] | None = None
            グラフの横軸の表示範囲
        ylim : tuple[float, float] | None = None
            グラフの縦軸の表示範囲
        bin_width : float | None = None
            ヒストグラムのビン幅 (μm)
        upper_limit : float | None = None
            指定した値以上の直径を最後のビンにまとめて表示する
        """
        step = self.config.DEFAULT_HISTOGRAM_BIN_WIDTH if not bin_width else bin_width

        # 全画像で同じビンになるように、横軸の範囲をここで1度だけ決めて各画像に渡す
        if xlim:
            x_range = xlim
        else:
            _, x_range = histogram_bins(step, self.get_max_diameter(single_z, z), None, upper_limit)

        # ylimを各画像の最大値に合わせる場合、全画像の最大値を取得
        if ylim is None:
            y_limit = max(
                (
                    analyzer.calc_mode_bin(step, density, single_z, z, upper_limit, x_range)[1]
                    for analyzer in self.particle_analyzers
                ),
                default=0.0,
            )
            # 粒子が1つも検出されなかったときは縦軸を固定しない
            y_range = (0, y_limit * 1.1) if y_limit > 0 else None
        else:
            y_range = ylim

        for analyzer in self.particle_analyzers:
            title = analyzer.image_interface.filename if add_title else ""
            analyzer.plot_diameter_histogram(title, single_z, z, density, x_range, y_range, bin_width, upper_limit)

    def output_diameter_csv(self, single_z: bool = False, z: int | None = None, header: bool = True):
        """登録されているすべてのParticleAnalyzerで直径の生データCSVを出力する

        Parameters
        ----------
        single_z : bool = False
            Trueの場合、単一スライスに存在する粒子を対象とする
        z : int | None = None
            直径を取得するzスライスを指定
        header : bool = True
            CSVにヘッダーを付けるかどうか
        """
        for analyzer in self.particle_analyzers:
            analyzer.output_diameter_csv(single_z, z, header)
