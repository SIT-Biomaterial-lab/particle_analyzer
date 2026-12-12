# 粒子解析ツール

## 概要

このツールは、複数ページの TIFF 画像（画像スタック）を複数入力し、画像に含まれる粒子を検出して直径を解析します。バッチ処理により、複数のデータセットを一度に効率的に処理できます。解析結果として、粒子が検出された画像、直径のヒストグラム、直径の生データ（CSV）、およびサマリーデータ（CSV）を出力します。

より詳細な情報は、以下のドキュメントを参照してください。

- [**How_to_use.md**](./How_to_use.md): プログラミングに不慣れな方向けの、丁寧な使い方ガイドです。
- [**How_it_works.md**](./How_it_works.md): このツールがどのような仕組みで粒子を検出しているのか、技術的な詳細を解説しています。


## 機能

- **バッチ処理**: 複数の TIFF 画像スタックを一括で解析します。
- **粒子検出**: Watershed アルゴリズムを用いて、画像スタックの各スライスから粒子をセグメンテーションします。
- **粒子追跡**: スライス間で粒子を追跡し、3 次元的な粒子として認識します。
- **直径計算**: 各粒子の直径を計算します。
- **結果出力**:
  - 検出粒子を色分けして表示した TIFF 画像
  - 粒子のセグメンテーション結果を示す TIFF 画像
  - 粒子直径の分布を示すヒストグラム画像（PNG 形式）
    - バッチ処理された全画像でスケールを統一して出力することも可能です。
  - 各粒子の直径を記録した CSV ファイル
  - 直径の代表値（最大値、最小値、平均値、最頻値など）をまとめたサマリーCSV ファイル

## 使い方

1. **インストール**:

   Python 3.10 以上が必要です。

   ```bash
   pip install -r requirements.txt
   ```

2. **実行**:

   解析したい TIFF 画像、または画像が入ったフォルダのパスを指定して実行します。フォルダを指定すると、その中の `.tif` / `.tiff` をすべて解析します。

   ```bash
   python main.py path/to/image_folder --scale 1024 212.13
   ```

   - `--scale` には、画像の幅のピクセル数と、その幅の実際の長さ（μm）を指定します。**撮影条件と合っていないと粒径がすべてずれる**ので、必ず確認してください。省略すると `modules/config.py` の `DOTS_PER_MICRON` が使われ、実行時に使っている値が表示されます。
   - パスを省略すると、`main.py` の `paths` リストに書いた画像を解析します。
   - そのほかのパラメータは、必要に応じて `modules/config.py` で調整します。

3. **出力**:
   - 解析結果は `dist` ディレクトリ以下に、入力ファイル名に基づいて保存されます。
     - `dist/detected/`: 粒子検出後の色付け画像
     - `dist/segmented/`: セグメンテーション後の画像
     - `dist/histogram/`: 直径のヒストグラム
     - `dist/csv/`: 直径の CSV データ
     - `dist/summary/`: 直径のサマリー CSV データ

## 依存関係

- Python 3.10 以上
- OpenCV
- NumPy
- SciPy
- Matplotlib
- scikit-image
- scikit-learn
- tqdm

これらのライブラリは、[requirements.txt](./requirements.txt) からまとめてインストールできます。

```bash
pip install -r requirements.txt
```

## 開発

テスト、整形、静的チェックには pytest、black、flake8 を使っています。Pull Request では GitHub Actions が同じチェックを実行します。

```bash
pip install -r requirements-dev.txt
pytest
black .
flake8 .
```

不具合や要望は [Issues](https://github.com/SIT-Biomaterial-lab/particle_analyzer/issues) に書いてください。

## 注意事項

- 入力する TIFF 画像は、二値化されたものであることを想定しています。
  - 内部的に[大津の二値化](https://ja.wikipedia.org/wiki/%E5%A4%A7%E6%B4%A5%E3%81%AE%E4%BA%8C%E5%80%A4%E5%8C%96%E6%B3%95 "大津の二値化法 - Wikipedia")をしているため二値化しなくても一応動作はしますが、その場合は解析結果が妥当であるかを`dist/detected`などから確認してください。
- 特定の z スライスだけを解析したい場合は、`main.py` の各出力メソッドに `z` パラメータ（1 始まり）を指定してください。詳しくは [How_to_use.md](./How_to_use.md) の「詳細設定とカスタマイズ」を参照してください。
- CSV は BOM 付き UTF-8 で出力されます。Excel でそのまま開けます。

## ライセンス

[MIT License](./LICENSE)
