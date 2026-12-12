import argparse
import sys

from modules import Config, ParticleAnalyzer, ImageInterface, BatchParticleAnalyzer, decode_paths

"""
メインプロセスの記述する箇所
微調整するときはここか modules/config.py を編集する。

解析する画像とスケールは、ファイルを書き換えずにコマンドからも指定できる。

    python main.py 画像やフォルダのパス ... --scale 画像の幅[px] 実際の幅[μm]
"""


# コマンドでパスを指定しなかったときに解析する画像
paths = [
    "path/to/binary_image_stack_01.tif",
    "path/to/binary_image_stack_02.tif",
    "path/to/binary_image_stack_03.tif",
]


def parse_args(argv: list[str] | None = None):
    """コマンドライン引数を解釈する"""
    parser = argparse.ArgumentParser(description="マルチページTIFF画像から粒子の粒径分布を解析します。")
    parser.add_argument(
        "paths",
        nargs="*",
        help="解析するTIFF画像、または画像が入ったフォルダのパス。省略すると main.py の paths を使います。",
    )
    parser.add_argument(
        "--scale",
        nargs=2,
        type=float,
        metavar=("PX", "UM"),
        help="画像のスケール。画像の幅のピクセル数と、その幅の実際の長さ(μm)を指定します。例: --scale 1024 212.13",
    )
    args = parser.parse_args(argv)
    if args.scale is not None and (args.scale[0] <= 0 or args.scale[1] <= 0):
        parser.error("--scale には0より大きい値を指定してください。")
    return args


def main(argv: list[str] | None = None):
    """メイン処理"""
    args = parse_args(argv)

    config = Config()
    if args.scale is not None:
        config.DOTS_PER_MICRON = args.scale[0] / args.scale[1]

    # スケールが撮影条件と違うと粒径がすべてずれるため、使う値を毎回表示する
    print(
        f"スケール: {config.DOTS_PER_MICRON:.4f} px/μm（1 px = {1 / config.DOTS_PER_MICRON:.4f} μm）\n"
        "撮影条件と合っていない場合は --scale で指定するか、"
        "modules/config.py の DOTS_PER_MICRON を変更してください。"
    )

    target_paths = args.paths if args.paths else paths
    try:
        analyzers = [
            ParticleAnalyzer(config, ImageInterface(config, path, parent))
            for path, parent in decode_paths(target_paths)
        ]
    except (FileNotFoundError, ValueError) as e:
        # パスの間違いや読み込めない画像は、原因だけを表示して終了する
        sys.exit(f"エラー: {e}")
    batch_analyzer = BatchParticleAnalyzer(analyzers, config)

    batch_analyzer.run_analysis()
    batch_analyzer.output_particle_image()
    batch_analyzer.plot_diameter_histogram()
    batch_analyzer.output_diameter_csv()
    batch_analyzer.output_summary_csv()


if __name__ == "__main__":
    main()
