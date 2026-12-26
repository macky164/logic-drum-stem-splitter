#!/bin/bash
# SplitDrumMIDI_Multi.command
# Logic / Addictive Drums 2 / Superior Drummer 3 のマップを選んで分割します。
# Double-click in Finder, choose a drum map, then drag a .mid file into Terminal.
# The original Logic-only helper remains SplitDrumMIDI.command.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "=============================================="
echo "  Drum Stem Splitter Multi / ドラムステム分割"
echo "=============================================="
echo

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 が見つかりません。"
  echo "macOS では「xcode-select --install」を実行するか、python.org から Python 3 を入れてください。"
  echo
  echo "終了するには何かキーを押してください..."
  read -r -n 1 _
  exit 1
fi

MAP_ID=""
INPUT_PATH=""
OUTPUT_DIR=""

normalize_map_id() {
  local raw="$1"
  case "${raw}" in
    ""|"1"|"logic"|"logic_standard"|"dkd"|"Logic Drum Kit Designer")
      echo "logic_standard"
      ;;
    "2"|"ad2"|"addictive"|"addictive_drums"|"addictive_drums_2"|"Addictive Drums 2")
      echo "addictive_drums_2"
      ;;
    "3"|"sd3"|"superior"|"superior_drummer"|"superior_drummer_3"|"Superior Drummer 3")
      echo "superior_drummer_3"
      ;;
    *)
      echo "${raw}"
      ;;
  esac
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --map)
      if [[ $# -lt 2 ]]; then
        echo "--map の値がありません。 / Missing value for --map."
        echo "終了するには何かキーを押してください..."
        read -r -n 1 _
        exit 1
      fi
      MAP_ID="$(normalize_map_id "$2")"
      shift 2
      ;;
    --output-dir)
      if [[ $# -lt 2 ]]; then
        echo "--output-dir の値がありません。 / Missing value for --output-dir."
        echo "終了するには何かキーを押してください..."
        read -r -n 1 _
        exit 1
      fi
      OUTPUT_DIR="$2"
      shift 2
      ;;
    --help|-h)
      echo "使い方 / Usage:"
      echo "  SplitDrumMIDI_Multi.command [MIDIファイル] [--map MAP] [--output-dir DIR]"
      echo
      echo "MAP:"
      echo "  1 または logic_standard       Logic Drum Kit Designer（既定）"
      echo "  2 または addictive_drums_2    Addictive Drums 2"
      echo "  3 または superior_drummer_3   Superior Drummer 3"
      echo
      echo "Logic 標準マップだけを使う場合は SplitDrumMIDI.command も使えます。"
      echo "終了するには何かキーを押してください..."
      read -r -n 1 _
      exit 0
      ;;
    --)
      shift
      break
      ;;
    -*)
      echo "不明なオプションです / Unknown option: $1"
      echo "終了するには何かキーを押してください..."
      read -r -n 1 _
      exit 1
      ;;
    *)
      if [[ -z "${INPUT_PATH}" ]]; then
        INPUT_PATH="$1"
      else
        echo "MIDIファイルは1つだけ指定してください。 / Please provide only one MIDI file."
        echo "終了するには何かキーを押してください..."
        read -r -n 1 _
        exit 1
      fi
      shift
      ;;
  esac
done

if [[ -z "${INPUT_PATH}" ]]; then
  echo "ドラムの MIDI ファイル（.mid）をこのウィンドウにドラッグ＆ドロップして、"
  echo "Enter キーを押してください。"
  echo "Drag a drum .mid file into this window, then press Enter."
  echo
  printf "> "
  IFS= read -r INPUT_PATH
fi

# Finder / Terminal drag-and-drop may wrap the path in quotes or escape spaces.
INPUT_PATH="${INPUT_PATH#"${INPUT_PATH%%[![:space:]]*}"}"
INPUT_PATH="${INPUT_PATH%"${INPUT_PATH##*[![:space:]]}"}"
if [[ "${INPUT_PATH}" == \'*\' ]]; then
  INPUT_PATH="${INPUT_PATH:1:${#INPUT_PATH}-2}"
elif [[ "${INPUT_PATH}" == \"*\" ]]; then
  INPUT_PATH="${INPUT_PATH:1:${#INPUT_PATH}-2}"
fi
INPUT_PATH="${INPUT_PATH//\\ / }"

if [[ -z "${INPUT_PATH}" ]]; then
  echo "ファイルが指定されていません。 / No file was given."
  echo "終了するには何かキーを押してください..."
  read -r -n 1 _
  exit 1
fi

if [[ ! -f "${INPUT_PATH}" ]]; then
  echo "ファイルが見つかりません / File not found:"
  echo "  ${INPUT_PATH}"
  echo
  echo "終了するには何かキーを押してください..."
  read -r -n 1 _
  exit 1
fi

if [[ -z "${MAP_ID}" ]]; then
  echo
  echo "ドラムマップを選んでください。Enter だけなら 1（Logic Drum Kit Designer）です。"
  echo "Choose a drum map. Press Enter for 1 (Logic Drum Kit Designer)."
  echo "  1) Logic Drum Kit Designer  （Logic 標準 / 既定）"
  echo "  2) Addictive Drums 2        （AD2 Standard）"
  echo "  3) Superior Drummer 3       （SD3 既定マップ）"
  echo
  printf "> "
  IFS= read -r MAP_CHOICE
  MAP_CHOICE="${MAP_CHOICE#"${MAP_CHOICE%%[![:space:]]*}"}"
  MAP_CHOICE="${MAP_CHOICE%"${MAP_CHOICE##*[![:space:]]}"}"
  if [[ -z "${MAP_CHOICE}" ]]; then
    MAP_CHOICE="1"
  fi
  MAP_ID="$(normalize_map_id "${MAP_CHOICE}")"
fi

echo
echo "分割しています... / Splitting..."
echo "  ${INPUT_PATH}"
echo "  map: ${MAP_ID}"
echo

SPLITTER_ARGS=("${INPUT_PATH}" --map "${MAP_ID}")
if [[ -n "${OUTPUT_DIR}" ]]; then
  SPLITTER_ARGS+=(--output-dir "${OUTPUT_DIR}")
fi

set +e
python3 "${SCRIPT_DIR}/splitter/drum_stem_splitter.py" "${SPLITTER_ARGS[@]}"
STATUS=$?
set -e

echo
if [[ ${STATUS} -eq 0 ]]; then
  if [[ -n "${OUTPUT_DIR}" ]]; then
    STEM_DIR="${OUTPUT_DIR}"
  else
    STEM_DIR="$(cd "$(dirname "${INPUT_PATH}")" && pwd)/$(basename "${INPUT_PATH%.*}")_stems"
  fi
  echo "完了しました。ステムフォルダ:"
  echo "  ${STEM_DIR}"
  echo "Logic Pro に「*_all_stems.mid」をドラッグすると、名前付きトラックが並びます。"
  if command -v open >/dev/null 2>&1 && [[ -d "${STEM_DIR}" ]]; then
    open "${STEM_DIR}"
  fi
else
  echo "分割に失敗しました。上のエラーを確認してください。"
  echo "Split failed. Check the error message above."
fi

echo
echo "終了するには何かキーを押してください... / Press any key to close."
read -r -n 1 _
exit ${STATUS}
