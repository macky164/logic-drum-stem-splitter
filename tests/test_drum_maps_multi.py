#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Checks for Logic / Addictive Drums 2 / Superior Drummer 3 map switching."""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Tuple


ROOT = Path(__file__).resolve().parents[1]
SPLITTER_PATH = ROOT / "splitter" / "drum_stem_splitter.py"
MAPS_DIR = ROOT / "maps"
ORIGINAL_SCRIPTER_PATH = ROOT / "scripter" / "DrumStemFilter.js"
MULTI_SCRIPTER_PATH = ROOT / "scripter" / "DrumStemFilter_Multi.js"
ORIGINAL_COMMAND_PATH = ROOT / "SplitDrumMIDI.command"
MULTI_COMMAND_PATH = ROOT / "SplitDrumMIDI_Multi.command"

sys.path.insert(0, str(ROOT / "splitter"))
import drum_stem_splitter as splitter  # noqa: E402


PPQ = 480
DRUM_CHANNEL = 9
MAP_IDS = ("logic_standard", "addictive_drums_2", "superior_drummer_3")
STEM_ORDER = (
    "Kick",
    "Snare",
    "Hi-Hat",
    "Tom",
    "Clap",
    "Crash",
    "Ride",
    "Tambourine",
    "Shaker",
    "Clave",
    "Cowbell",
    "Other",
)

LOGIC_NOTES = {
    35: "Kick",
    36: "Kick",
    38: "Snare",
    42: "Hi-Hat",
    39: "Clap",
    49: "Crash",
    51: "Ride",
    54: "Tambourine",
    56: "Cowbell",
    69: "Shaker",
    75: "Clave",
}

AD2_NOTES = {
    36: "Kick",
    37: "Snare",  # rimshot
    38: "Snare",  # open hit
    40: "Snare",  # open hit double
    41: "Snare",  # shallow rimshot
    42: "Snare",  # sidestick
    43: "Snare",  # shallow hit
    44: "Snare",  # rimclick
    26: "Snare",  # brush sweep
    35: "Snare",  # brush tap
    75: "Snare",  # sticks
    7: "Hi-Hat",  # CC shaft
    8: "Hi-Hat",  # CC tip
    9: "Hi-Hat",  # CC bell
    48: "Hi-Hat",  # pedal closed
    49: "Hi-Hat",  # closed 1 tip
    50: "Hi-Hat",  # closed 1 shaft
    53: "Hi-Hat",  # closed bell
    54: "Hi-Hat",  # open A
    58: "Hi-Hat",  # open bell
    59: "Hi-Hat",  # pedal open
    65: "Tom",
    71: "Tom",
    72: "Tom",  # rimshot
    46: "Crash",  # cymbal 1 double
    77: "Crash",
    82: "Crash",  # cymbal 3 choke
    94: "Crash",  # cymbal 6 choke
    3: "Ride",  # ride 2 CCpos
    45: "Ride",
    60: "Ride",
    61: "Ride",  # bell
    84: "Ride",
    87: "Ride",  # ride 2 choke
}

AD2_OTHER = (0, 20, 27, 47, 64, 73, 76, 83, 88, 95, 96, 100, 104)

SD3_NOTES = {
    34: "Kick",
    35: "Kick",
    36: "Kick",
    37: "Snare",
    38: "Snare",
    39: "Snare",  # ruff, not GM clap
    40: "Snare",
    6: "Snare",
    33: "Snare",
    69: "Snare",  # flam
    76: "Snare",  # sidestick
    7: "Hi-Hat",  # CC edge
    8: "Hi-Hat",
    9: "Hi-Hat",
    10: "Hi-Hat",  # pedal
    21: "Hi-Hat",
    23: "Hi-Hat",  # pedal splash
    25: "Hi-Hat",  # open 2 edge
    42: "Hi-Hat",
    44: "Hi-Hat",
    46: "Hi-Hat",
    61: "Hi-Hat",
    119: "Hi-Hat",  # closed bell
    41: "Tom",
    48: "Tom",
    72: "Tom",
    82: "Tom",
    49: "Crash",
    52: "Crash",  # china
    54: "Crash",  # china mute, not tambourine
    55: "Crash",
    57: "Crash",
    27: "Crash",  # crash 4
    86: "Crash",
    110: "Crash",  # china
    30: "Ride",
    51: "Ride",
    53: "Ride",
    59: "Ride",
    118: "Ride",
}

SD3_UNMAPPED = (0, 1, 2, 3, 4, 5, 65)


def midi_event(tick: int, order: int, status: int, data: bytes) -> splitter.MidiEvent:
    return splitter.MidiEvent(tick=tick, order=order, kind="midi", status=status, data=data)


def meta_event(tick: int, order: int, meta_type: int, data: bytes) -> splitter.MidiEvent:
    return splitter.MidiEvent(tick=tick, order=order, kind="meta", meta_type=meta_type, data=data)


def note_on(tick: int, order: int, pitch: int, velocity: int = 100) -> splitter.MidiEvent:
    return midi_event(tick, order, 0x90 | DRUM_CHANNEL, bytes([pitch, velocity]))


def note_off(tick: int, order: int, pitch: int) -> splitter.MidiEvent:
    return midi_event(tick, order, 0x80 | DRUM_CHANNEL, bytes([pitch, 64]))


def cc4(tick: int, order: int, value: int) -> splitter.MidiEvent:
    return midi_event(tick, order, 0xB0 | DRUM_CHANNEL, bytes([4, value]))


def write_pitches(path: Path, pitches: List[int], include_cc4: bool = True) -> None:
    events = [
        meta_event(0, 0, splitter.META_TRACK_NAME, b"Drums"),
        meta_event(0, 1, splitter.META_TEMPO, (500000).to_bytes(3, "big")),
    ]
    order = 2
    for index, pitch in enumerate(pitches):
        start = index * 120
        events.append(note_on(start, order, pitch, 100))
        order += 1
        events.append(note_off(start + 60, order, pitch))
        order += 1
    if include_cc4:
        events.append(cc4(0, order, 64))
        order += 1
    events.append(meta_event(max(960, len(pitches) * 120), order, splitter.META_END_OF_TRACK, b""))
    splitter.write_smf(
        path,
        splitter.MidiFile(format=0, division=PPQ, tracks=[splitter.MidiTrack(events=events)]),
    )


def collect_notes(midi: splitter.MidiFile) -> List[Tuple[int, int, int, int, int]]:
    notes: List[Tuple[int, int, int, int, int]] = []
    for track in midi.tracks:
        pending: Dict[Tuple[int, int], List[Tuple[int, int]]] = defaultdict(list)
        for event in track.events:
            if event.is_note_on():
                channel = event.channel if event.channel is not None else 0
                pending[(channel, event.data[0])].append((event.tick, event.data[1]))
            elif event.is_note_off():
                channel = event.channel if event.channel is not None else 0
                key = (channel, event.data[0])
                if pending[key]:
                    start, velocity = pending[key].pop(0)
                    notes.append((event.data[0], channel, start, event.tick, velocity))
        for (channel, pitch), starts in pending.items():
            for start, velocity in starts:
                notes.append((pitch, channel, start, start, velocity))
    notes.sort()
    return notes


def json_note_map(map_id: str) -> Dict[int, str]:
    payload = json.loads((MAPS_DIR / ("%s.json" % map_id)).read_text(encoding="utf-8"))
    mapping: Dict[int, str] = {}
    for stem, info in payload["stems"].items():
        for pitch in info["notes"]:
            mapping[int(pitch)] = stem
    return mapping


def scripter_note_map(path: Path, map_id: str) -> Dict[int, str]:
    text = path.read_text(encoding="utf-8")
    match = re.search(
        r"NOTE_MAP_BEGIN %s(.*?)NOTE_MAP_END %s" % (re.escape(map_id), re.escape(map_id)),
        text,
        flags=re.S,
    )
    if not match:
        raise AssertionError("%s is missing the %s note map markers" % (path.name, map_id))
    mapping = {}
    for pitch, stem in re.findall(r"(\d+)\s*:\s*\"([^\"]+)\"", match.group(1)):
        mapping[int(pitch)] = stem
    return mapping


class DrumMapMultiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = Path(tempfile.mkdtemp(prefix="drum-maps-multi-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tempdir, ignore_errors=True)

    def test_original_logic_files_are_unchanged_defaults(self) -> None:
        original = ORIGINAL_SCRIPTER_PATH.read_text(encoding="utf-8")
        self.assertIn("Drum Map: Logic Drum Kit Designer", original)
        self.assertNotIn("Addictive Drums 2", original)
        self.assertNotIn("Superior Drummer 3", original)
        self.assertNotIn('name: "Drum Map"', original)
        command = ORIGINAL_COMMAND_PATH.read_text(encoding="utf-8")
        self.assertNotIn("--map", command)
        self.assertIn("logic_standard.json", (MAPS_DIR / "logic_standard.json").name)
        drum_map = splitter.load_drum_map("logic_standard")
        for pitch, stem in LOGIC_NOTES.items():
            self.assertEqual(drum_map.stem_for_note(pitch), stem, "MIDI %d" % pitch)
        self.assertEqual(drum_map.stem_for_note(20), "Other")
        self.assertEqual(drum_map.stem_for_cc(4), "Hi-Hat")

    def test_list_maps_includes_three_kits(self) -> None:
        completed = subprocess.run(
            [sys.executable, str(SPLITTER_PATH), "--list-maps"],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        for map_id in MAP_IDS:
            self.assertIn(map_id, completed.stdout)
        self.assertIn("Addictive Drums 2", completed.stdout)
        self.assertIn("Superior Drummer 3", completed.stdout)

    def test_logic_map_still_matches_original_scripter(self) -> None:
        self.assertEqual(
            scripter_note_map(ORIGINAL_SCRIPTER_PATH, "logic_standard"),
            json_note_map("logic_standard"),
        )
        self.assertEqual(
            scripter_note_map(MULTI_SCRIPTER_PATH, "logic_standard"),
            json_note_map("logic_standard"),
        )

    def test_ad2_representative_and_articulation_notes(self) -> None:
        drum_map = splitter.load_drum_map("addictive_drums_2")
        self.assertEqual(tuple(drum_map.stem_order), STEM_ORDER)
        for pitch, stem in AD2_NOTES.items():
            self.assertEqual(drum_map.stem_for_note(pitch), stem, "AD2 MIDI %d" % pitch)
        for pitch in AD2_OTHER:
            self.assertEqual(drum_map.stem_for_note(pitch), "Other", "AD2 MIDI %d" % pitch)
        self.assertEqual(drum_map.stem_for_cc(4), "Hi-Hat")
        # GM/Logic clap, tambourine, cowbell, shaker numbers are AD2 articulations.
        self.assertEqual(drum_map.stem_for_note(39), "Snare")
        self.assertEqual(drum_map.stem_for_note(54), "Hi-Hat")
        self.assertEqual(drum_map.stem_for_note(56), "Hi-Hat")
        self.assertEqual(drum_map.stem_for_note(69), "Tom")

    def test_sd3_representative_and_articulation_notes(self) -> None:
        drum_map = splitter.load_drum_map("superior_drummer_3")
        self.assertEqual(tuple(drum_map.stem_order), STEM_ORDER)
        for pitch, stem in SD3_NOTES.items():
            self.assertEqual(drum_map.stem_for_note(pitch), stem, "SD3 MIDI %d" % pitch)
        for pitch in SD3_UNMAPPED:
            self.assertEqual(drum_map.stem_for_note(pitch), "Other", "SD3 MIDI %d" % pitch)
        self.assertEqual(drum_map.stem_for_cc(4), "Hi-Hat")
        self.assertEqual(drum_map.stem_for_note(39), "Snare")
        self.assertEqual(drum_map.stem_for_note(54), "Crash")
        self.assertEqual(drum_map.stem_for_note(56), "Crash")
        self.assertEqual(drum_map.stem_for_note(65), "Other")

    def _assert_split(self, map_id: str, expected: Dict[int, str], extra_other: List[int]) -> None:
        pitches = sorted(set(expected) | set(extra_other))
        source = self.tempdir / ("%s.mid" % map_id)
        write_pitches(source, pitches)
        original_notes = collect_notes(splitter.read_smf(source))
        result = splitter.split_midi_file(
            source,
            map_id=map_id,
            output_dir=self.tempdir / ("%s_stems" % map_id),
        )
        recovered = []
        expected_by_stem: Dict[str, List[int]] = defaultdict(list)
        for pitch in pitches:
            expected_by_stem[expected.get(pitch, "Other")].append(pitch)
        for stem, path in result.stem_files.items():
            stem_notes = collect_notes(splitter.read_smf(path))
            recovered.extend(stem_notes)
            got = sorted({note[0] for note in stem_notes})
            self.assertEqual(got, sorted(expected_by_stem.get(stem, [])), "%s %s" % (map_id, stem))
        self.assertEqual(sorted(note[0] for note in recovered), sorted(note[0] for note in original_notes))
        self.assertEqual(result.total_notes, len(original_notes))
        self.assertEqual(sum(result.note_counts.values()), len(original_notes))
        if extra_other:
            self.assertEqual(result.other_pitches, sorted(extra_other))
            self.assertIn("Other", result.stem_files)
        self.assertIn("Hi-Hat", result.stem_files)
        self.assertNotIn("Cyms", result.stem_files)

    def test_split_logic_ad2_sd3_conserves_notes(self) -> None:
        self._assert_split("logic_standard", LOGIC_NOTES, [20, 82])
        self._assert_split("addictive_drums_2", AD2_NOTES, [20, 47, 96])
        self._assert_split("superior_drummer_3", SD3_NOTES, [0, 65])

    def test_cli_map_flag_for_ad2_and_sd3(self) -> None:
        source = self.tempdir / "cli_maps.mid"
        write_pitches(source, [36, 42, 54, 0])
        for map_id, hat_or_snare in (
            ("logic_standard", "Hi-Hat"),
            ("addictive_drums_2", "Snare"),
            ("superior_drummer_3", "Hi-Hat"),
        ):
            out = self.tempdir / ("cli_%s" % map_id)
            completed = subprocess.run(
                [
                    sys.executable,
                    str(SPLITTER_PATH),
                    str(source),
                    "--map",
                    map_id,
                    "--output-dir",
                    str(out),
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertIn(map_id, completed.stdout)
            drum_map = splitter.load_drum_map(map_id)
            self.assertEqual(drum_map.stem_for_note(42), hat_or_snare)
            other = out / drum_map.file_name("Other")
            self.assertTrue(other.is_file())
            other_pitches = {note[0] for note in collect_notes(splitter.read_smf(other))}
            self.assertEqual(other_pitches, {0})

    def test_multi_scripter_syntax_maps_and_dropdown(self) -> None:
        self.assertTrue(MULTI_SCRIPTER_PATH.is_file())
        node = shutil.which("node")
        if node:
            completed = subprocess.run(
                [node, "--check", str(MULTI_SCRIPTER_PATH)],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)

        script = MULTI_SCRIPTER_PATH.read_text(encoding="utf-8")
        for map_id in MAP_IDS:
            self.assertEqual(scripter_note_map(MULTI_SCRIPTER_PATH, map_id), json_note_map(map_id))
        for label in (
            "Drum Map",
            "Logic Drum Kit Designer",
            "Addictive Drums 2",
            "Superior Drummer 3",
            "All (Passthrough)",
            "Kick",
            "Snare",
            "Hi-Hat",
            "Tom",
            "Clap",
            "Crash",
            "Ride",
            "Tambourine",
            "Shaker",
            "Clave",
            "Cowbell",
            "Other (Unmapped)",
            "Debug Log",
        ):
            self.assertIn(label, script)
        self.assertIn('name: "Drum Map"', script)
        self.assertIn("defaultValue: 0", script)
        self.assertIn("function HandleMIDI", script)
        self.assertIn("function Reset", script)
        self.assertIn("PluginParameters", script)
        self.assertIn("var currentMapIndex = 0", script)
        self.assertIn("var currentStemIndex = 0", script)
        handle_midi = script.split("function HandleMIDI", 1)[1].split("function ", 1)[0]
        self.assertNotIn("GetParameter", handle_midi)
        self.assertIn("if (currentStemIndex === 0)", script)
        for removed in ('"Cyms"', '"Percs"', '"Fx"'):
            self.assertNotIn(removed, script)

    def test_multi_command_prompt_and_cli_flag(self) -> None:
        self.assertTrue(MULTI_COMMAND_PATH.is_file())
        mode = MULTI_COMMAND_PATH.stat().st_mode
        self.assertTrue(mode & stat.S_IXUSR)
        text = MULTI_COMMAND_PATH.read_text(encoding="utf-8")
        self.assertIn("Addictive Drums 2", text)
        self.assertIn("Superior Drummer 3", text)
        self.assertIn("Logic Drum Kit Designer", text)
        self.assertIn("--map", text)

        source = self.tempdir / "command_groove.mid"
        write_pitches(source, [36, 38, 42, 0], include_cc4=False)
        out = self.tempdir / "command_out"
        env = os.environ.copy()
        completed = subprocess.run(
            [
                "bash",
                str(MULTI_COMMAND_PATH),
                str(source),
                "--map",
                "addictive_drums_2",
                "--output-dir",
                str(out),
            ],
            check=False,
            capture_output=True,
            text=True,
            input="\n",
            env=env,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        self.assertIn("addictive_drums_2", completed.stdout)
        snare = collect_notes(splitter.read_smf(out / "02_Snare.mid"))
        other = collect_notes(splitter.read_smf(out / "12_Other.mid"))
        self.assertEqual({note[0] for note in snare}, {38, 42})
        self.assertFalse((out / "03_Hi-Hat.mid").exists())
        self.assertEqual({note[0] for note in other}, {0})

        prompt_out = self.tempdir / "prompt_out"
        prompted = subprocess.run(
            ["bash", str(MULTI_COMMAND_PATH), str(source), "--output-dir", str(prompt_out)],
            check=False,
            capture_output=True,
            text=True,
            input="3\n\n",
        )
        self.assertEqual(prompted.returncode, 0, prompted.stderr + prompted.stdout)
        self.assertIn("superior_drummer_3", prompted.stdout)
        sd3_hat = collect_notes(splitter.read_smf(prompt_out / "03_Hi-Hat.mid"))
        self.assertEqual({note[0] for note in sd3_hat}, {42})


if __name__ == "__main__":
    unittest.main()
