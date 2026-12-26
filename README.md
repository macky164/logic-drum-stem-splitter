# Drum Stem Toolkit

Logic Pro 向けの、ドラム MIDI パラデータ作成キットです。  
既定マップは **Drum Kit Designer (DKD)** 向けで、1本のドラム MIDI を次のステムに分けます。

`Kick` / `Snare` / `Hi-Hat` / `Tom` / `Clap` / `Crash` / `Ride` / `Tambourine` / `Shaker` / `Clave` / `Cowbell`

マップに無いノートは `Other` に残します。ノートが消えることはありません。

このリポジトリには次の2つが入っています。

1. **MIDI Auto-Splitter** … `.mid` をステムごとの MIDI ファイルに書き出します（Python 3 標準ライブラリのみ）。
2. **Logic Pro Scripter** … 再生中に特定のパラだけを通す MIDI FX スクリプトです。

Web アプリではありません。macOS と Logic Pro で使うための CLI / スクリプト集です。

### ファイルの使い分け

Logic Drum Kit Designer だけを使う場合は、従来のファイルをそのまま使えます。

| 用途 | Logic 標準のみ（従来） | Logic / AD2 / SD3 切り替え |
| --- | --- | --- |
| 分割コマンド | `SplitDrumMIDI.command` | `SplitDrumMIDI_Multi.command` |
| Scripter | `scripter/DrumStemFilter.js` | `scripter/DrumStemFilter_Multi.js` |
| マップ | `maps/logic_standard.json` | 上記に加え `maps/addictive_drums_2.json` と `maps/superior_drummer_3.json` |

`_Multi` 付きのファイルが、音源マップ切り替え用の新しい版です。従来ファイルの動作は変えていません。

---

## 必要なもの

- macOS
- Python 3（追加の `pip install` は不要）
- Logic Pro（Scripter を使う場合）

ターミナルで確認:

```bash
python3 --version
```

---

## 1. MIDI Auto-Splitter でパラデータを書き出す

### いちばん簡単な方法（ダブルクリック）

1. `SplitDrumMIDI.command` を Finder でダブルクリックします。初回は「開発元を確認できない」と出ることがあります。その場合は右クリック → 開く、を選んでください。
2. Terminal が開いたら、ドラムの `.mid` ファイルをウィンドウへドラッグ＆ドロップし、Enter を押します。
3. 入力ファイルと同じ場所に `<ファイル名>_stems/` フォルダができます。

例: `verse_drums.mid` を分割すると `verse_drums_stems/` ができます。

### 音源マップを切り替える（Multi）

Addictive Drums 2 や Superior Drummer 3 の MIDI を分けるときは `SplitDrumMIDI_Multi.command` を使います。

1. `SplitDrumMIDI_Multi.command` を Finder でダブルクリックします。
2. `.mid` ファイルをウィンドウへドラッグ＆ドロップし、Enter を押します。
3. ドラムマップを番号で選びます。Enter だけなら **1 = Logic Drum Kit Designer** です。
   - `1` … Logic Drum Kit Designer（Logic 標準）
   - `2` … Addictive Drums 2（AD2 Standard）
   - `3` … Superior Drummer 3（SD3 既定マップ）

ターミナルからマップを直接指定することもできます。

```bash
# ダブルクリックと同じく、実行後にマップを選べます
./SplitDrumMIDI_Multi.command /path/to/verse_drums.mid

# マップを指定して実行する
./SplitDrumMIDI_Multi.command verse_drums.mid --map addictive_drums_2
./SplitDrumMIDI_Multi.command verse_drums.mid --map superior_drummer_3
```

### ターミナルから実行する

リポジトリのフォルダで:

```bash
python3 splitter/drum_stem_splitter.py /path/to/verse_drums.mid
```

オプション:

```bash
# 使えるドラムマップを一覧する
python3 splitter/drum_stem_splitter.py --list-maps

# マップを指定する（省略時は logic_standard = Drum Kit Designer）
python3 splitter/drum_stem_splitter.py verse_drums.mid --map logic_standard
python3 splitter/drum_stem_splitter.py verse_drums.mid --map addictive_drums_2
python3 splitter/drum_stem_splitter.py verse_drums.mid --map superior_drummer_3

# 出力先を指定する
python3 splitter/drum_stem_splitter.py verse_drums.mid --output-dir ./out_stems
```

### 出力フォルダの中身

空のステムはファイルを作りません。番号はマップの `stem_order` に従うので、Finder でも Logic でも並びが安定します。

| ファイル | 内容 |
| --- | --- |
| `01_Kick.mid` | キック（B0 / C1） |
| `02_Snare.mid` | スネア、サイドスティック、リム、エッジ |
| `03_Hi-Hat.mid` | ハイハット。CC4（フットペダル）もここへ入ります |
| `04_Tom.mid` | タム |
| `05_Clap.mid` | ハンドクラップ |
| `06_Crash.mid` | クラッシュ、スプラッシュ、クラッシュストップ |
| `07_Ride.mid` | ライド |
| `08_Tambourine.mid` | タンバリン |
| `09_Shaker.mid` | カバサ、マラカス、シェイカー |
| `10_Clave.mid` | クラベス |
| `11_Cowbell.mid` | カウベル |
| `12_Other.mid` | マップに無いノート。番号を見て確認してください |
| `verse_drums_all_stems.mid` | テンポトラック + ステム名付きトラックの Type 1 ファイル |

各ファイルには PPQ、テンポ変更、拍子、調号が残るので、Logic Pro に置いても位置がずれません。

### Logic Pro への読み込み

**まとめて並べたいとき**

1. Logic Pro でプロジェクトを開きます。
2. `*_all_stems.mid` をトラック領域へドラッグします。
3. `Kick`、`Snare`、`Hi-Hat`、`Crash`、`Ride` などの名前が付いたトラックが一度にできます。
4. 各トラックに Drum Kit Designer を挿します。

**1パラだけ欲しいとき**

- `01_Kick.mid` などを、対応する音源トラックへドラッグします。

分割後のターミナル表示には、ステムごとのノート数が出ます。`Other` にノートがある場合は MIDI ノート番号も表示されるので、キット独自の割り当てがないか確認できます。

---

## 2. Logic Pro Scripter でパラだけを通す

書き出した MIDI を使わず、元のドラムトラックのまま特定パラだけ聴きたいときに使います。

1. ドラム音源のトラックを選択します。
2. チャンネルストリップの **MIDI FX** をクリックし、**Scripter** を挿入します。
3. Scripter のウインドウを開き、スクリプトエディタに次のどちらかをすべて貼り付けます。
   - Logic Drum Kit Designer だけ使う … `scripter/DrumStemFilter.js`（従来どおり）
   - Logic / Addictive Drums 2 / Superior Drummer 3 を切り替える … `scripter/DrumStemFilter_Multi.js`
4. **Run Script** を押します。
5. パラメータの意味:
   - **Drum Map**（`DrumStemFilter_Multi.js` のみ）
     - `Logic Drum Kit Designer` … 既定。従来の Logic 標準マップ
     - `Addictive Drums 2` … AD2 Standard マップ
     - `Superior Drummer 3` … SD3 既定マップ
   - **Stem**
     - `All (Passthrough)` … 元の MIDI をそのまま通します
     - `Kick` / `Snare` / `Hi-Hat` / `Tom` / `Clap` / `Crash` / `Ride` / `Tambourine` / `Shaker` / `Clave` / `Cowbell` … そのパラだけ通します
     - `Other (Unmapped)` … マップに無いノートだけ通します
   - **Debug Log**
     - `Off` / `On` … On にすると Note On を Trace します

再生中に Stem を切り替えても、鳴っているノートには Note Off が送られるので、音が残りません。  
CC4（ハイハットペダル）は `All (Passthrough)` または `Hi-Hat` のときだけ通ります。

パラデータをオーディオや MIDI として残したい場合は、Stem を選んだ状態でそのトラックをバウンスするか、リージョンを書き出してください。

---

## ドラムマップ

標準マップは `maps/logic_standard.json` です。Logic のピアノロール表記では C3 = MIDI 60、C1 = MIDI 36、C0 = MIDI 24 です。切り替え用の Multi 版でも、この Logic 標準マップのノート割り当ては従来と同じです。

### Logic Drum Kit Designer（`logic_standard`）

- Kick: 35（B0）, 36（C1）
- Snare: 32（Snare Rimshot Edge）, 34（Snare Edge）, 37（Sidestick）, 38（Center）, 40（Rimshot）
- Hi-Hat: 31（Foot Splash）, 33（Foot Close / A0）, 42（Closed）, 44（Foot Close）, 46（Open）と CC4
- Tom: 41, 43, 45, 47, 48, 50
- Clap: 39
- Crash: 28（Crash Left Stop）, 29（Crash Right Stop）, 49（Crash Left）, 55（Splash）, 57（Crash Right）
- Ride: 51（Ride Out）, 52（Ride Edge）, 53（Ride Bell）, 59（Ride In）
- Tambourine: 54
- Shaker: 69（Cabasa）, 70（Maracas / Shaker）
- Clave: 75
- Cowbell: 56
- 上記以外: `Other`（例: 82 / B♭4、86 / D5）

### Addictive Drums 2（`addictive_drums_2`）

AD2 Standard マップです。Logic 標準とはノート番号が大きく違うので、必ずマップを切り替えてください。

- Kick: 36
- Snare: 37（Rimshot）, 38（Open Hit）, 39（Rimshot dbl）, 40（Open Hit dbl）, 41（Shallow Rimshot）, 42（Sidestick）, 43（Shallow Hit）, 44（Rimclick）, 75（Sticks）。ブラシ奏法の 26 / 28–35 と、ポジション用の 5 / 6 も含みます
- Hi-Hat: 48（Pedal Closed）, 49–53（Closed）, 54–58（Open）, 59（Pedal Open）。CC 連動ヒットの 7 / 8 / 9 と CC4 も含みます
- Tom: 65–72（Open Hit と Rimshot）
- Crash: Cymbal 1–6 のヒットとチョーク（46, 77–82, 89–94）
- Ride: Ride 1 / Ride 2 の Tip, Bell, Shaft, Choke（3, 4, 45, 60–63, 84–87）
- Flexi 1 / 2 / 3 はキットごとに割り当てが変わるため `Other` に入ります
- Clap / Tambourine / Shaker / Clave / Cowbell 専用ノートは AD2 Standard には無いので、該当ステムは空になります

### Superior Drummer 3（`superior_drummer_3`）

SD3 の既定マップです。GM に近い番号もありますが、ハイハットやシンバルは SD3 固有のノートを使います。

- Kick: 34, 35, 36
- Snare: 37（Sidestick）, 38, 39（Ruff）, 40（Rimshot）。追加アーティキュレーション 6, 33, 66–71, 76, 125–127 も含みます
- Hi-Hat: GM 互換の 42 / 44 / 46 に加え、低オクターブの CC / Closed / Open / Pedal（7–26）、61 付近、ベル 119–124
- Tom: 41, 43, 45, 47, 48 とリム / リムショット 72–75, 77–82
- Crash: Crash 1–4 と China（27–29, 31, 32, 49, 50, 52, 54–58, 83–112）
- Ride: 30, 51, 53, 59, 113–118
- 汎用 Percussion の 65 は特定パラに当てはまらないため `Other` です
- Clap / Tambourine / Shaker / Clave / Cowbell は SD3 既定キットに無いので、該当ステムは空になります

将来 `avenger.json` などを足す場合は、`maps/` に JSON を置くだけで Splitter から使えます。ステム名と並びは JSON の `stem_order` から読むので、キットごとに違うステムを定義できます。手順は `maps/README.md` を見てください。Scripter で使う場合は、従来版なら `DrumStemFilter.js`、切り替え版なら `DrumStemFilter_Multi.js` に同じノート表を追加してください。

ノート番号はチャンネルではなくピッチで判定します。元の MIDI チャンネルはそのまま残します。

---

## テスト

```bash
python3 -m unittest discover -s tests -v
```

テストでは Type 0 / Type 1 の合成ドラム MIDI（テンポ変更、拍子変更、CC4、全ステム + 未マップノート）を作り、次を確認します。

- ノート数が完全に保存される
- 各ノートが正しいステムへ、同じ開始・終了 tick とベロシティで入る
- 空のステムは出力されない
- テンポ / 拍子メタイベントが残る
- Scripter スクリプトの文法と、`logic_standard.json` とのマップ一致
- Logic / Addictive Drums 2 / Superior Drummer 3 の代表ノート、キット固有アーティキュレーション、未マップノートの `Other` 送り
- `DrumStemFilter_Multi.js` の3マップが各 JSON と一致すること

---

## English summary

Drum Stem Toolkit splits a single drum MIDI file into Logic Pro Drum Kit Designer stems: `Kick`, `Snare`, `Hi-Hat`, `Tom`, `Clap`, `Crash`, `Ride`, `Tambourine`, `Shaker`, `Clave`, `Cowbell`, and `Other` for unmapped notes. Nothing is dropped.

The original Logic-only files are unchanged: `SplitDrumMIDI.command` and `scripter/DrumStemFilter.js`. To switch among Logic Drum Kit Designer, Addictive Drums 2, and Superior Drummer 3, use the `_Multi` files.

**Splitter (no pip packages):**

```bash
python3 splitter/drum_stem_splitter.py drums.mid
python3 splitter/drum_stem_splitter.py --list-maps
python3 splitter/drum_stem_splitter.py drums.mid --map addictive_drums_2
python3 splitter/drum_stem_splitter.py drums.mid --map superior_drummer_3
```

On macOS you can also double-click `SplitDrumMIDI.command`, drag a `.mid` file into Terminal, and press Enter. For map switching, double-click `SplitDrumMIDI_Multi.command`, choose `1` / `2` / `3` (Enter defaults to Logic Drum Kit Designer), or pass `--map`. Output goes to `<name>_stems/`, including per-stem `.mid` files and a Type 1 `<name>_all_stems.mid` with a tempo track plus one named track per active stem. Tempo, time signature, key signature, PPQ, velocities, and channels are preserved. CC4 (hi-hat pedal) is routed to `Hi-Hat`. Empty stems are omitted. Stem names and order come from the JSON map, so another kit can define its own stems without code changes.

**Logic Pro Scripter:** paste `scripter/DrumStemFilter.js` into a MIDI FX Scripter slot, click Run Script, and choose a Stem. For map switching, paste `scripter/DrumStemFilter_Multi.js` and choose Drum Map first (`Logic Drum Kit Designer` is the default). Switching stems during playback sends Note Off for sounding notes so nothing hangs.

**Maps:** `maps/logic_standard.json`, `maps/addictive_drums_2.json`, and `maps/superior_drummer_3.json`. Add another JSON file under `maps/` to support another kit. No splitter code changes are required.

**Tests:** `python3 -m unittest discover -s tests -v`

---

## 免責事項

本ツールのご利用は自己責任でお願いいたします。使用前に元の MIDI ファイルや Logic Pro プロジェクトのバックアップを取ることをおすすめします。本ツールの使用によって生じたいかなる損害・トラブルについても、制作者は責任を負いかねます。

## Disclaimer

Use this tool at your own risk. Please back up your MIDI files and Logic Pro projects before use. The author is not responsible for any issues or data loss resulting from its use.
