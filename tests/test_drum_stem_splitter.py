#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Automated checks for the drum stem splitter and Logic Pro Scripter map."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Tuple


ROOT = Path(__file__).resolve().parents[1]
SPLITTER_PATH = ROOT / "splitter" / "drum_stem_splitter.py"
MAP_PATH = ROOT / "maps" / "logic_standard.json"
SCRIPTER_PATH = ROOT / "scripter" / "DrumStemFilter.js"

sys.path.insert(0, str(ROOT / "splitter"))
import drum_stem_splitter as splitter  # noqa: E402


PPQ = 480
DRUM_CHANNEL = 9  # MIDI channel 10

# One representative pitch per DKD stem, plus an unmapped note.
STEM_PITCHES = {
    "Kick": 36,
    "Snare": 38,
    "Hi-Hat": 42,
    "Tom": 45,
    "Clap": 39,
    "Crash": 49,
    "Ride": 51,
    "Tambourine": 54,
    "Shaker": 69,
    "Clave": 75,
    "Cowbell": 56,
    "Other": 20,
}

DKD_STEMS = (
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

TEMPO_120 = (500000).to_bytes(3, "big")
TEMPO_90 = (666667).to_bytes(3, "big")
TIME_4_4 = bytes([4, 2, 24, 8])
TIME_3_4 = bytes([3, 2, 24, 8])
KEY_C_MAJOR = bytes([0, 0])


def midi_event(tick: int, order: int, status: int, data: bytes) -> splitter.MidiEvent:
    return splitter.MidiEvent(tick=tick, order=order, kind="midi", status=status, data=data)


def meta_event(tick: int, order: int, meta_type: int, data: bytes) -> splitter.MidiEvent:
    return splitter.MidiEvent(tick=tick, order=order, kind="meta", meta_type=meta_type, data=data)


def note_on(tick: int, order: int, pitch: int, velocity: int, channel: int = DRUM_CHANNEL) -> splitter.MidiEvent:
    return midi_event(tick, order, 0x90 | channel, bytes([pitch, velocity]))


def note_off(tick: int, order: int, pitch: int, channel: int = DRUM_CHANNEL) -> splitter.MidiEvent:
    return midi_event(tick, order, 0x80 | channel, bytes([pitch, 64]))


def cc4(tick: int, order: int, value: int, channel: int = DRUM_CHANNEL) -> splitter.MidiEvent:
    return midi_event(tick, order, 0xB0 | channel, bytes([4, value]))


def conductor_events() -> List[splitter.MidiEvent]:
    return [
        meta_event(0, 0, splitter.META_TRACK_NAME, b"Tempo Map"),
        meta_event(0, 1, splitter.META_TEMPO, TEMPO_120),
        meta_event(0, 2, splitter.META_TIME_SIGNATURE, TIME_4_4),
        meta_event(0, 3, splitter.META_KEY_SIGNATURE, KEY_C_MAJOR),
        meta_event(960, 4, splitter.META_TEMPO, TEMPO_90),
        meta_event(1920, 5, splitter.META_TIME_SIGNATURE, TIME_3_4),
        meta_event(2880, 6, splitter.META_END_OF_TRACK, b""),
    ]


def drum_performance_events(
    include_all_stems: bool = True,
    include_other: bool = True,
    include_cc4: bool = True,
) -> List[splitter.MidiEvent]:
    events: List[splitter.MidiEvent] = [
        meta_event(0, 0, splitter.META_TRACK_NAME, b"Drums"),
    ]
    order = 1
    pitches = dict(STEM_PITCHES)
    if not include_all_stems:
        pitches = {"Kick": 36, "Snare": 38}
    elif not include_other:
        pitches.pop("Other")

    # Two hits per stem so counts are easy to audit. Second hit uses a different velocity.
    start = 0
    for stem, pitch in pitches.items():
        events.append(note_on(start, order, pitch, 100))
        order += 1
        events.append(note_off(start + 120, order, pitch))
        order += 1
        events.append(note_on(start + 240, order, pitch, 80))
        order += 1
        # Velocity-0 Note On must be treated as Note Off.
        events.append(midi_event(start + 360, order, 0x90 | DRUM_CHANNEL, bytes([pitch, 0])))
        order += 1
        start += 0  # keep all stems aligned; overlap is fine across pitches

    # Overlapping kicks: second Note On before the first Note Off.
    events.append(note_on(480, order, 36, 110))
    order += 1
    events.append(note_on(500, order, 36, 70))
    order += 1
    events.append(note_off(560, order, 36))
    order += 1
    events.append(note_off(600, order, 36))
    order += 1

    if include_cc4:
        events.append(cc4(0, order, 0))
        order += 1
        events.append(cc4(240, order, 127))
        order += 1
        events.append(cc4(480, order, 64))
        order += 1
    events.append(meta_event(2880, order, splitter.META_END_OF_TRACK, b""))
    return events


def write_type0(path: Path, include_all_stems: bool = True) -> None:
    # conductor_events already ends with EOT; drop it and append drums, then EOT.
    events = [event for event in conductor_events() if event.meta_type != splitter.META_END_OF_TRACK]
    order = len(events)
    for event in drum_performance_events(include_all_stems=include_all_stems):
        if event.kind == "meta" and event.meta_type == splitter.META_TRACK_NAME:
            continue
        cloned = splitter.MidiEvent(
            tick=event.tick,
            order=order,
            kind=event.kind,
            status=event.status,
            data=event.data,
            meta_type=event.meta_type,
        )
        events.append(cloned)
        order += 1
    midi = splitter.MidiFile(format=0, division=PPQ, tracks=[splitter.MidiTrack(events=events)])
    splitter.write_smf(path, midi)


def write_type1(path: Path, include_all_stems: bool = True, include_cc4: bool = True) -> None:
    midi = splitter.MidiFile(
        format=1,
        division=PPQ,
        tracks=[
            splitter.MidiTrack(events=conductor_events()),
            splitter.MidiTrack(
                events=drum_performance_events(
                    include_all_stems=include_all_stems,
                    include_cc4=include_cc4,
                )
            ),
        ],
    )
    splitter.write_smf(path, midi)


def collect_notes(midi: splitter.MidiFile) -> List[Tuple[int, int, int, int, int]]:
    """Return (pitch, channel, start, end, velocity) using FIFO pairing per track."""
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


def collect_meta(midi: splitter.MidiFile, meta_type: int) -> List[Tuple[int, bytes]]:
    found = []
    for track in midi.tracks:
        for event in track.events:
            if event.kind == "meta" and event.meta_type == meta_type:
                found.append((event.tick, event.data))
    found.sort()
    return found


def collect_cc(midi: splitter.MidiFile, number: int) -> List[Tuple[int, int, int]]:
    found = []
    for track in midi.tracks:
        for event in track.events:
            if event.is_cc(number):
                channel = event.channel if event.channel is not None else 0
                found.append((event.tick, channel, event.data[1]))
    found.sort()
    return found


def json_note_map() -> Dict[int, str]:
    payload = json.loads(MAP_PATH.read_text(encoding="utf-8"))
    mapping: Dict[int, str] = {}
    for stem, info in payload["stems"].items():
        for pitch in info["notes"]:
            mapping[int(pitch)] = stem
    return mapping


def scripter_note_map() -> Dict[int, str]:
    text = SCRIPTER_PATH.read_text(encoding="utf-8")
    match = re.search(
        r"NOTE_MAP_BEGIN logic_standard(.*?)NOTE_MAP_END logic_standard",
        text,
        flags=re.S,
    )
    if not match:
        raise AssertionError("Scripter script is missing the logic_standard note map markers")
    mapping = {}
    for pitch, stem in re.findall(r"(\d+)\s*:\s*\"([^\"]+)\"", match.group(1)):
        mapping[int(pitch)] = stem
    return mapping


class DrumStemSplitterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = Path(tempfile.mkdtemp(prefix="drum-stems-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tempdir, ignore_errors=True)

    def _split_fixture(self, writer, name: str) -> Tuple[Path, splitter.SplitResult, splitter.MidiFile]:
        source = self.tempdir / name
        writer(source)
        original = splitter.read_smf(source)
        result = splitter.split_midi_file(source, output_dir=self.tempdir / (source.stem + "_stems"))
        return source, result, original

    def _assert_split_quality(self, result: splitter.SplitResult, original: splitter.MidiFile) -> None:
        drum_map = splitter.load_drum_map("logic_standard")
        original_notes = collect_notes(original)
        self.assertGreater(len(original_notes), 0)

        expected_by_stem: Dict[str, List[Tuple[int, int, int, int, int]]] = defaultdict(list)
        for note in original_notes:
            expected_by_stem[drum_map.stem_for_note(note[0])].append(note)

        recovered: List[Tuple[int, int, int, int, int]] = []
        for stem, path in result.stem_files.items():
            stem_midi = splitter.read_smf(path)
            self.assertEqual(stem_midi.division, PPQ)
            self.assertEqual(stem_midi.format, 1)
            stem_notes = collect_notes(stem_midi)
            self.assertEqual(
                sorted(stem_notes),
                sorted(expected_by_stem[stem]),
                "Stem %s notes do not match the source timing/velocity" % stem,
            )
            recovered.extend(stem_notes)

            tempos = collect_meta(stem_midi, splitter.META_TEMPO)
            times = collect_meta(stem_midi, splitter.META_TIME_SIGNATURE)
            keys = collect_meta(stem_midi, splitter.META_KEY_SIGNATURE)
            self.assertEqual(tempos, [(0, TEMPO_120), (960, TEMPO_90)])
            self.assertEqual(times, [(0, TIME_4_4), (1920, TIME_3_4)])
            self.assertEqual(keys, [(0, KEY_C_MAJOR)])

            cc_events = collect_cc(stem_midi, 4)
            if stem == "Hi-Hat":
                self.assertEqual(cc_events, [(0, DRUM_CHANNEL, 0), (240, DRUM_CHANNEL, 127), (480, DRUM_CHANNEL, 64)])
            else:
                self.assertEqual(cc_events, [])

        self.assertEqual(sorted(recovered), sorted(original_notes))
        self.assertEqual(sum(result.note_counts.values()), len(original_notes))
        self.assertEqual(result.total_notes, len(original_notes))

        self.assertEqual(tuple(result.stem_order), DKD_STEMS)
        for stem in drum_map.stem_order:
            expected_count = len(expected_by_stem.get(stem, []))
            self.assertEqual(result.note_counts[stem], expected_count)
            stem_path = result.output_dir / drum_map.file_name(stem)
            if expected_count:
                self.assertTrue(stem_path.is_file(), "Missing stem file for %s" % stem)
            elif stem != "Hi-Hat":
                self.assertFalse(stem_path.exists(), "Empty stem %s should be omitted" % stem)

        combined = splitter.read_smf(result.combined_path)
        self.assertEqual(combined.format, 1)
        self.assertEqual(combined.division, PPQ)
        self.assertEqual(combined.tracks[0].name(), "Tempo Map")
        combined_names = [track.name() for track in combined.tracks[1:]]
        self.assertEqual(combined_names, list(result.stem_files.keys()))
        combined_notes = collect_notes(combined)
        self.assertEqual(sorted(combined_notes), sorted(original_notes))
        self.assertEqual(collect_meta(combined, splitter.META_TEMPO), [(0, TEMPO_120), (960, TEMPO_90)])
        self.assertEqual(
            collect_meta(combined, splitter.META_TIME_SIGNATURE),
            [(0, TIME_4_4), (1920, TIME_3_4)],
        )
        self.assertEqual(collect_cc(combined, 4), [(0, DRUM_CHANNEL, 0), (240, DRUM_CHANNEL, 127), (480, DRUM_CHANNEL, 64)])

        if result.note_counts["Other"]:
            self.assertEqual(result.other_pitches, [20])
        else:
            self.assertEqual(result.other_pitches, [])

    def test_type0_split_conserves_notes_and_meta(self) -> None:
        _source, result, original = self._split_fixture(write_type0, "groove_type0.mid")
        self._assert_split_quality(result, original)
        self.assertEqual(result.note_counts["Kick"], 4)  # 2 regular + 2 overlapping
        self.assertEqual(result.note_counts["Other"], 2)

    def test_type1_split_conserves_notes_and_meta(self) -> None:
        _source, result, original = self._split_fixture(write_type1, "groove_type1.mid")
        self._assert_split_quality(result, original)
        for stem in DKD_STEMS:
            self.assertIn(stem, result.stem_files)
        self.assertEqual(result.stem_files["Crash"].name, "06_Crash.mid")
        self.assertEqual(result.stem_files["Ride"].name, "07_Ride.mid")
        self.assertEqual(result.stem_files["Other"].name, "12_Other.mid")

    def test_empty_stems_are_omitted(self) -> None:
        source = self.tempdir / "kick_snare.mid"
        write_type1(source, include_all_stems=False)
        result = splitter.split_midi_file(source, output_dir=self.tempdir / "kick_snare_stems")
        drum_map = splitter.load_drum_map("logic_standard")
        self.assertEqual(set(result.stem_files), {"Kick", "Snare", "Hi-Hat"})  # Hi-Hat kept because CC4 is present
        for stem in DKD_STEMS:
            if stem in ("Kick", "Snare", "Hi-Hat"):
                continue
            self.assertNotIn(stem, result.stem_files)
            missing = result.output_dir / drum_map.file_name(stem)
            self.assertFalse(missing.exists())
        combined = splitter.read_smf(result.combined_path)
        self.assertEqual([track.name() for track in combined.tracks], ["Tempo Map", "Kick", "Snare", "Hi-Hat"])

        notes_only = self.tempdir / "kick_snare_only.mid"
        write_type1(notes_only, include_all_stems=False, include_cc4=False)
        notes_only_result = splitter.split_midi_file(
            notes_only, output_dir=self.tempdir / "kick_snare_only_stems"
        )
        self.assertEqual(set(notes_only_result.stem_files), {"Kick", "Snare"})
        self.assertFalse((notes_only_result.output_dir / "03_Hi-Hat.mid").exists())

    def test_cli_summary_lists_other_notes(self) -> None:
        source = self.tempdir / "cli_groove.mid"
        write_type0(source)
        completed = subprocess.run(
            [sys.executable, str(SPLITTER_PATH), str(source), "--map", "logic_standard", "--output-dir", str(self.tempdir / "cli_out")],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("Other", completed.stdout)
        self.assertIn("MIDI note numbers: 20", completed.stdout)
        self.assertIn("01_Kick.mid", completed.stdout)

    def test_list_maps(self) -> None:
        completed = subprocess.run(
            [sys.executable, str(SPLITTER_PATH), "--list-maps"],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("logic_standard", completed.stdout)

    def test_running_status_type0_roundtrip(self) -> None:
        # Hand-built Type 0 file that uses running status for consecutive Note Ons.
        track = bytearray()
        # delta 0, tempo
        track += b"\x00\xFF\x51\x03" + TEMPO_120
        # Note On ch10 pitch 36 vel 100
        track += b"\x00\x99\x24\x64"
        # running status Note On pitch 38 vel 90
        track += b"\x00\x26\x5A"
        # Note Off pitch 36, then running status Note Off pitch 38
        track += b"\x60\x89\x24\x40"
        track += b"\x00\x26\x40"
        track += b"\x00\xFF\x2F\x00"
        payload = b"MThd" + (6).to_bytes(4, "big") + (0).to_bytes(2, "big") + (1).to_bytes(2, "big") + PPQ.to_bytes(2, "big")
        payload += b"MTrk" + len(track).to_bytes(4, "big") + bytes(track)
        source = self.tempdir / "running.mid"
        source.write_bytes(payload)

        original_notes = collect_notes(splitter.read_smf(source))
        self.assertEqual(
            original_notes,
            [(36, 9, 0, 96, 100), (38, 9, 0, 96, 90)],
        )
        result = splitter.split_midi_file(source, output_dir=self.tempdir / "running_stems")
        recovered = []
        for path in result.stem_files.values():
            recovered.extend(collect_notes(splitter.read_smf(path)))
        self.assertEqual(sorted(recovered), sorted(original_notes))

    def test_logic_dkd_extended_keys_below_c1(self) -> None:
        drum_map = splitter.load_drum_map("logic_standard")
        expected = {
            28: "Crash",  # E0 Crash Left Stop
            29: "Crash",  # F0 Crash Right Stop
            31: "Hi-Hat",     # G0 Hi-Hat Foot Splash
            32: "Snare",     # G#0 Snare Rimshot Edge
            33: "Hi-Hat",     # A0 Hi-Hat Foot Close
            34: "Snare",     # A#0 Snare Edge
            35: "Kick",
            36: "Kick",
            49: "Crash",
            51: "Ride",
            54: "Tambourine",
            55: "Crash",
            56: "Cowbell",
            57: "Crash",
            59: "Ride",
            69: "Shaker",
            70: "Shaker",
            75: "Clave",
        }
        for pitch, stem in expected.items():
            self.assertEqual(drum_map.stem_for_note(pitch), stem, "MIDI %d" % pitch)
        shaker_notes = sorted(
            int(pitch) for pitch in json.loads(MAP_PATH.read_text(encoding="utf-8"))["stems"]["Shaker"]["notes"]
        )
        self.assertEqual(shaker_notes, [69, 70])
        for pitch in (27, 30, 58, 60, 71, 82, 83, 86):
            self.assertEqual(drum_map.stem_for_note(pitch), "Other", "MIDI %d" % pitch)

        source = self.tempdir / "dkd_extended.mid"
        events = [
            meta_event(0, 0, splitter.META_TRACK_NAME, b"Drums"),
            meta_event(0, 1, splitter.META_TEMPO, TEMPO_120),
        ]
        order = 2
        pitches = [28, 29, 31, 32, 33, 34]
        for index, pitch in enumerate(pitches):
            start = index * 120
            events.append(note_on(start, order, pitch, 100))
            order += 1
            events.append(note_off(start + 60, order, pitch))
            order += 1
        events.append(meta_event(960, order, splitter.META_END_OF_TRACK, b""))
        splitter.write_smf(
            source,
            splitter.MidiFile(format=0, division=PPQ, tracks=[splitter.MidiTrack(events=events)]),
        )

        result = splitter.split_midi_file(source, output_dir=self.tempdir / "dkd_extended_stems")
        self.assertEqual(result.note_counts["Hi-Hat"], 2)     # 31, 33
        self.assertEqual(result.note_counts["Snare"], 2)     # 32, 34
        self.assertEqual(result.note_counts["Crash"], 2)  # 28, 29
        self.assertNotIn("Cyms", result.stem_files)
        self.assertNotIn("Percs", result.stem_files)
        self.assertNotIn("Fx", result.stem_files)

        hh_notes = {note[0] for note in collect_notes(splitter.read_smf(result.stem_files["Hi-Hat"]))}
        sd_notes = {note[0] for note in collect_notes(splitter.read_smf(result.stem_files["Snare"]))}
        crash_notes = {note[0] for note in collect_notes(splitter.read_smf(result.stem_files["Crash"]))}
        self.assertEqual(hh_notes, {31, 33})
        self.assertEqual(sd_notes, {32, 34})
        self.assertEqual(crash_notes, {28, 29})

        json_map = json_note_map()
        self.assertEqual(json_map[28], "Crash")
        self.assertEqual(json_map[29], "Crash")
        self.assertNotIn(27, json_map)
        self.assertNotIn(30, json_map)
        self.assertNotIn(82, json_map)

        other_source = self.tempdir / "shaker_other.mid"
        other_events = [
            meta_event(0, 0, splitter.META_TRACK_NAME, b"Drums"),
            note_on(0, 1, 69, 100),
            note_off(60, 2, 69),
            note_on(120, 3, 70, 100),
            note_off(180, 4, 70),
            note_on(240, 5, 82, 100),
            note_off(300, 6, 82),
            note_on(360, 7, 86, 100),
            note_off(420, 8, 86),
            meta_event(480, 9, splitter.META_END_OF_TRACK, b""),
        ]
        splitter.write_smf(
            other_source,
            splitter.MidiFile(format=0, division=PPQ, tracks=[splitter.MidiTrack(events=other_events)]),
        )
        other_result = splitter.split_midi_file(
            other_source, output_dir=self.tempdir / "shaker_other_stems"
        )
        shaker_pitches = {
            note[0] for note in collect_notes(splitter.read_smf(other_result.stem_files["Shaker"]))
        }
        other_pitches = {
            note[0] for note in collect_notes(splitter.read_smf(other_result.stem_files["Other"]))
        }
        self.assertEqual(shaker_pitches, {69, 70})
        self.assertEqual(other_pitches, {82, 86})
        self.assertEqual(other_result.other_pitches, [82, 86])

    def test_scripter_syntax_and_map_alignment(self) -> None:
        self.assertTrue(SCRIPTER_PATH.is_file())
        node = shutil.which("node")
        if node:
            completed = subprocess.run(
                [node, "--check", str(SCRIPTER_PATH)],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)

        json_map = json_note_map()
        js_map = scripter_note_map()
        self.assertEqual(js_map, json_map)
        self.assertEqual(js_map[33], "Hi-Hat")
        self.assertEqual(js_map[31], "Hi-Hat")
        self.assertEqual(js_map[32], "Snare")
        self.assertEqual(js_map[34], "Snare")
        self.assertEqual(js_map[28], "Crash")
        self.assertEqual(js_map[29], "Crash")
        self.assertEqual(js_map[49], "Crash")
        self.assertEqual(js_map[51], "Ride")
        self.assertEqual(js_map[54], "Tambourine")
        self.assertEqual(js_map[56], "Cowbell")
        self.assertEqual(js_map[69], "Shaker")
        self.assertEqual(js_map[70], "Shaker")
        self.assertEqual(js_map[75], "Clave")
        self.assertNotIn(82, js_map)
        self.assertNotIn(86, js_map)
        self.assertNotIn(27, js_map)
        self.assertNotIn(60, js_map)
        self.assertEqual(sorted(pitch for pitch, stem in js_map.items() if stem == "Shaker"), [69, 70])

        script = SCRIPTER_PATH.read_text(encoding="utf-8")
        for label in (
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
            "Logic Drum Kit Designer",
            "Debug Log",
        ):
            self.assertIn(label, script)
        for removed in ('"Cyms"', '"Percs"', '"Fx"'):
            self.assertNotIn(removed, script)
        self.assertIn("function HandleMIDI", script)
        self.assertIn("function Reset", script)
        self.assertIn("PluginParameters", script)
        self.assertIn("NOTE_MAP_BEGIN logic_standard", script)
        self.assertIn("NOTE_MAP_END logic_standard", script)
        self.assertIn("var currentStemIndex = 0", script)
        self.assertIn("var debugLog = false", script)
        self.assertIn("if (currentStemIndex === 0)", script)
        self.assertNotIn("allNotesOff", script)
        handle_midi = script.split("function HandleMIDI", 1)[1].split("function ", 1)[0]
        self.assertNotIn("GetParameter", handle_midi)
        self.assertIn("event.send();", handle_midi)
        reset_fn = script.split("function Reset", 1)[1]
        self.assertIn("sendNoteOff", reset_fn)
        self.assertNotIn("allNotesOff", reset_fn)


if __name__ == "__main__":
    unittest.main()
