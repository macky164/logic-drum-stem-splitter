#!/bin/bash
# SplitDrumMIDI.command
# Finder でダブルクリックするか、Terminal に .mid をドラッグ＆ドロップして使います。
# Double-click in Finder, or drag a .mid file onto this script / into the Terminal window.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "=============================================="
echo "  Drum Stem Splitter / ドラムステム分割"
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

INPUT_PATH="${1:-}"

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

echo
echo "分割しています... / Splitting..."
echo "  ${INPUT_PATH}"
echo

set +e
python3 "${SCRIPT_DIR}/splitter/drum_stem_splitter.py" "${INPUT_PATH}"
STATUS=$?
set -e

echo
if [[ ${STATUS} -eq 0 ]]; then
  STEM_DIR="$(cd "$(dirname "${INPUT_PATH}")" && pwd)/$(basename "${INPUT_PATH%.*}")_stems"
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
