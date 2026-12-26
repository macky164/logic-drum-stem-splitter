# Drum maps

Each `*.json` file in this folder is a drum map. The splitter loads maps by filename stem:

```bash
python3 splitter/drum_stem_splitter.py drums.mid --map logic_standard
python3 splitter/drum_stem_splitter.py drums.mid --map addictive_drums_2
python3 splitter/drum_stem_splitter.py drums.mid --map superior_drummer_3
python3 splitter/drum_stem_splitter.py --list-maps
```

Included maps:

- `logic_standard.json` … Logic Drum Kit Designer
- `addictive_drums_2.json` … Addictive Drums 2 (AD2 Standard)
- `superior_drummer_3.json` … Superior Drummer 3 default map

## Adding a map

1. Copy `logic_standard.json` to a new file, for example `addictive_drums.json`, `superior_drummer.json`, or `avenger.json`.
2. Change `id`, `name`, `name_ja`, and the note assignments.
3. Set `stem_order` to the stem names for that kit. The default DKD map uses `Kick`, `Snare`, `Hi-Hat`, `Tom`, `Clap`, `Crash`, `Ride`, `Tambourine`, `Shaker`, `Clave`, `Cowbell`. The splitter always appends `Other`.
4. Route continuous controllers with `cc_routes` (CC4 / hi-hat pedal should stay on `Hi-Hat` when that stem exists).
5. Any MIDI note that is not listed is sent to `Other`, so notes are never dropped.

The splitter reads stem names and order from the JSON file, so a future map can define its own stems without Python changes.

No Python changes are required. `--list-maps` picks up new JSON files automatically.

If you also use the Logic Pro Scripter script, add the same note table to `scripter/DrumStemFilter.js` for the original Logic-only script, or to `scripter/DrumStemFilter_Multi.js` for map switching. The unit tests check that each JSON map stays aligned with the matching Scripter table.

---

# ドラムマップ

このフォルダの `*.json` がドラムマップです。ファイル名（拡張子なし）が `--map` の値になります。同梱マップは `logic_standard`（Logic Drum Kit Designer）、`addictive_drums_2`（Addictive Drums 2）、`superior_drummer_3`（Superior Drummer 3）です。新しいキット用マップは JSON を追加するだけで使え、Python コードの変更は不要です。マップに無いノートは必ず `Other` に入り、ノートが失われることはありません。
