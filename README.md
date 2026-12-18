# ウルティマ・ラティオ・レグム 日本語化パッチ

無料のローグライク「Ultima Ratio Regum」（Windows 版 0.10.4d）を日本語で遊べるようにする、非公式のファンメイド日本語化パッチです。
作者とは関係ありません。

- サイト（紹介・入れ方）: https://higesho.github.io/urr-ja/
- ダウンロード: [リリース](https://github.com/higesho/urr-ja/releases/latest) の `UltimaRatioRegum_JP.zip`
- 日本語化プロジェクトの一覧: https://higesho.github.io/ja/

## 入れ方

1. `UltimaRatioRegum_JP.zip` の中の `version.dll` を、ゲームのフォルダ（`URR0104d.exe` があるフォルダ）に置きます。
2. いつもどおり `URR0104d.exe` を起動します。

外すときは、`version.dll` を消せば英語版に戻ります。
ゲームのファイルは書き換えません。配布物には原作のプログラムは入っていません。

## ソース

`src/` は日本語化 DLL（`version.dll`）のソースです。C の部分と、DLL に埋め込んでゲームの中で動かす Python の部分があります。
`build.bat` は Visual Studio 2022 で組み立てます。字形と訳の表はこのリポジトリに含まれません。
フックには MinHook（`src/minhook/`、BSD ライセンス）を使っています。

## ご意見・誤訳の報告

誤訳や不自然な訳に気づいたら、Issues で教えてください。

## クレジット・権利

- パッチのプログラムは MIT ライセンスです（`LICENSE`）。
- 「Ultima Ratio Regum」は Mark R Johnson 氏の作品です。ゲームの画像・文章の権利は作者にあります。
- 12x12 の日本語の文字は東雲フォント 12 ドット（古川泰之 / efont、パブリックドメイン）、8x8・10x10 は美咲フォント（Copyright(C) 2002-2021 Num Kadoma）を使っています。
