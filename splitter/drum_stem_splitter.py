#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Drum Stem Splitter — split a single drum MIDI file into Logic-friendly stems.

ドラムMIDIをマップで定義したステム（既定は Logic Drum Kit Designer）に分割します。
マップに無いノートは Other に入り、ノートが失われることはありません。
Python 3 標準ライブラリのみで動作します（pip 不要）。

Usage:
  python3 splitter/drum_stem_splitter.py song_drums.mid
  python3 splitter/drum_stem_splitter.py song_drums.mid --map logic_standard --output-dir ./out
  python3 splitter/drum_stem_splitter.py --list-maps
"""

from __future__ import annotations

import argparse
import json
import os
import struct
import sys
from collections import OrderedDict, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple


OTHER_STEM = "Other"

META_SEQUENCE = 0x00
META_TEXT = 0x01
META_COPYRIGHT = 0x02
META_TRACK_NAME = 0x03
META_INSTRUMENT = 0x04
META_LYRIC = 0x05
META_MARKER = 0x06
META_CUE = 0x07
META_CHANNEL_PREFIX = 0x20
META_END_OF_TRACK = 0x2F
META_TEMPO = 0x51
META_SMPTE = 0x54
META_TIME_SIGNATURE = 0x58
META_KEY_SIGNATURE = 0x59
META_SEQUENCER = 0x7F

# Meta events that belong on every stem / the conductor track.
GLOBAL_META_TYPES = {
    META_SEQUENCE,
    META_TEXT,
    META_COPYRIGHT,
    META_MARKER,
    META_CUE,
    META_TEMPO,
    META_SMPTE,
    META_TIME_SIGNATURE,
    META_KEY_SIGNATURE,
    META_SEQUENCER,
}

DEFAULT_MAP_ID = "logic_standard"


class MidiError(Exception):
    """Raised when a Standard MIDI File cannot be parsed or written."""


@dataclass
class MidiEvent:
    tick: int
    order: int
    kind: str  # "midi" | "meta" | "sysex"
    status: int = 0
    data: bytes = b""
    meta_type: int = 0

    @property
    def channel(self) -> Optional[int]:
        if self.kind != "midi":
            return None
        if self.status < 0x80 or self.status >= 0xF0:
            return None
        return self.status & 0x0F

    @property
    def message_type(self) -> Optional[int]:
        if self.kind != "midi":
            return None
        if self.status < 0x80 or self.status >= 0xF0:
            return None
        return self.status & 0xF0

    def is_note_on(self) -> bool:
        return (
            self.kind == "midi"
            and self.message_type == 0x90
            and len(self.data) >= 2
            and self.data[1] > 0
        )

    def is_note_off(self) -> bool:
        if self.kind != "midi" or len(self.data) < 2:
            return False
        if self.message_type == 0x80:
            return True
        return self.message_type == 0x90 and self.data[1] == 0

    def is_cc(self, number: Optional[int] = None) -> bool:
        if self.kind != "midi" or self.message_type != 0xB0 or not self.data:
            return False
        if number is None:
            return True
        return self.data[0] == number

    @property
    def pitch(self) -> Optional[int]:
        if self.kind == "midi" and self.message_type in (0x80, 0x90, 0xA0) and self.data:
            return self.data[0]
        return None


@dataclass
class MidiTrack:
    events: List[MidiEvent] = field(default_factory=list)

    def name(self) -> str:
        for event in self.events:
            if event.kind == "meta" and event.meta_type == META_TRACK_NAME:
                try:
                    return event.data.decode("utf-8")
                except UnicodeDecodeError:
                    return event.data.decode("latin-1", errors="replace")
        return ""


@dataclass
class MidiFile:
    format: int
    division: int
    tracks: List[MidiTrack] = field(default_factory=list)

    @property
    def ppq(self) -> int:
        if self.division & 0x8000:
            raise MidiError(
                "SMPTE time division is not supported; use a PPQ/ticks-per-beat MIDI file. "
                "/ SMPTE 形式の MIDI には対応していません。"
            )
        return self.division


@dataclass
class DrumMap:
    map_id: str
    name: str
    name_ja: str
    stem_order: Tuple[str, ...]
    note_to_stem: Dict[int, str]
    cc_routes: Dict[int, str]
    path: Path

    def stem_for_note(self, pitch: int) -> str:
        return self.note_to_stem.get(pitch, OTHER_STEM)

    def stem_for_cc(self, number: int) -> Optional[str]:
        return self.cc_routes.get(number)

    def file_prefix(self, stem: str) -> str:
        try:
            index = self.stem_order.index(stem) + 1
        except ValueError:
            index = len(self.stem_order) + 1
        return "%02d_%s" % (index, stem)

    def file_name(self, stem: str) -> str:
        return "%s.mid" % self.file_prefix(stem)


@dataclass
class NoteInstance:
    pitch: int
    channel: int
    start: int
    end: int
    velocity: int
    off_velocity: int
    stem: str
    track_index: int


@dataclass
class SplitResult:
    input_path: Path
    output_dir: Path
    map_id: str
    map_name: str
    note_counts: "OrderedDict[str, int]"
    other_pitches: List[int]
    stem_files: "OrderedDict[str, Path]"
    combined_path: Path
    total_notes: int
    cc4_count: int
    stem_order: Tuple[str, ...]


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def maps_dir() -> Path:
    return repo_root() / "maps"


def list_map_ids() -> List[str]:
    directory = maps_dir()
    if not directory.is_dir():
        return []
    return sorted(path.stem for path in directory.glob("*.json") if path.is_file())


def load_drum_map(map_id: str) -> DrumMap:
    map_id = map_id[:-5] if map_id.endswith(".json") else map_id
    path = maps_dir() / ("%s.json" % map_id)
    if not path.is_file():
        available = ", ".join(list_map_ids()) or "(none)"
        raise MidiError(
            "Drum map not found: %s\nAvailable maps / 利用可能なマップ: %s" % (map_id, available)
        )
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise MidiError("Invalid JSON drum map %s: %s" % (path, exc)) from exc

    stems = payload.get("stems") or {}
    stem_order_list: List[str] = []
    for stem_name in payload.get("stem_order") or list(stems.keys()):
        name = str(stem_name)
        if name and name not in stem_order_list and name != OTHER_STEM:
            stem_order_list.append(name)
    for stem_name in stems:
        name = str(stem_name)
        if name and name not in stem_order_list and name != OTHER_STEM:
            stem_order_list.append(name)
    stem_order_list.append(OTHER_STEM)
    stem_order = tuple(stem_order_list)

    note_to_stem: Dict[int, str] = {}
    for stem_name, stem_info in stems.items():
        notes = (stem_info or {}).get("notes") or {}
        for pitch_key in notes:
            try:
                pitch = int(pitch_key)
            except (TypeError, ValueError) as exc:
                raise MidiError("Invalid note number %r in map %s" % (pitch_key, path)) from exc
            if pitch < 0 or pitch > 127:
                raise MidiError("Note number out of range in map %s: %s" % (path, pitch))
            if pitch in note_to_stem and note_to_stem[pitch] != stem_name:
                raise MidiError(
                    "Note %d is assigned to both %s and %s in %s"
                    % (pitch, note_to_stem[pitch], stem_name, path)
                )
            if stem_name == OTHER_STEM:
                raise MidiError("Map %s must not assign notes to Other; leave them unlisted" % path)
            note_to_stem[pitch] = str(stem_name)

    cc_routes: Dict[int, str] = {}
    for cc_key, stem_name in (payload.get("cc_routes") or {}).items():
        routed = str(stem_name)
        if routed not in stem_order:
            raise MidiError("CC %s routes to unknown stem %s in %s" % (cc_key, routed, path))
        cc_routes[int(cc_key)] = routed

    return DrumMap(
        map_id=str(payload.get("id") or map_id),
        name=str(payload.get("name") or map_id),
        name_ja=str(payload.get("name_ja") or payload.get("name") or map_id),
        stem_order=stem_order,
        note_to_stem=note_to_stem,
        cc_routes=cc_routes,
        path=path,
    )


def read_vlq(data: bytes, pos: int) -> Tuple[int, int]:
    value = 0
    for _ in range(4):
        if pos >= len(data):
            raise MidiError("Truncated variable-length quantity")
        byte = data[pos]
        pos += 1
        value = (value << 7) | (byte & 0x7F)
        if byte & 0x80 == 0:
            return value, pos
    raise MidiError("Variable-length quantity exceeds 4 bytes")


def write_vlq(value: int) -> bytes:
    if value < 0:
        raise MidiError("Negative delta time")
    buffer = [value & 0x7F]
    value >>= 7
    while value:
        buffer.append((value & 0x7F) | 0x80)
        value >>= 7
    buffer.reverse()
    return bytes(buffer)


def _channel_data_length(status: int) -> int:
    message_type = status & 0xF0
    if message_type in (0xC0, 0xD0):
        return 1
    if 0x80 <= status <= 0xEF:
        return 2
    raise MidiError("Unsupported MIDI status: 0x%02X" % status)


def parse_track(data: bytes, track_index: int) -> MidiTrack:
    events: List[MidiEvent] = []
    pos = 0
    tick = 0
    order = 0
    running_status: Optional[int] = None

    while pos < len(data):
        delta, pos = read_vlq(data, pos)
        tick += delta
        if pos >= len(data):
            raise MidiError("Track %d ended without an event" % track_index)

        lead = data[pos]
        if lead == 0xFF:
            running_status = None
            pos += 1
            if pos >= len(data):
                raise MidiError("Truncated meta event")
            meta_type = data[pos]
            pos += 1
            length, pos = read_vlq(data, pos)
            if pos + length > len(data):
                raise MidiError("Truncated meta event payload")
            payload = data[pos : pos + length]
            pos += length
            events.append(
                MidiEvent(
                    tick=tick,
                    order=order,
                    kind="meta",
                    meta_type=meta_type,
                    data=payload,
                )
            )
            order += 1
            if meta_type == META_END_OF_TRACK:
                break
            continue

        if lead in (0xF0, 0xF7):
            running_status = None
            status = lead
            pos += 1
            length, pos = read_vlq(data, pos)
            if pos + length > len(data):
                raise MidiError("Truncated SysEx payload")
            payload = data[pos : pos + length]
            pos += length
            events.append(
                MidiEvent(
                    tick=tick,
                    order=order,
                    kind="sysex",
                    status=status,
                    data=payload,
                )
            )
            order += 1
            continue

        if lead & 0x80:
            status = lead
            pos += 1
            if status >= 0xF0:
                raise MidiError("Unsupported system status 0x%02X in track data" % status)
            running_status = status
        else:
            if running_status is None:
                raise MidiError("Running status used before a status byte")
            status = running_status

        length = _channel_data_length(status)
        if pos + length > len(data):
            raise MidiError("Truncated MIDI channel event")
        payload = data[pos : pos + length]
        pos += length
        events.append(
            MidiEvent(
                tick=tick,
                order=order,
                kind="midi",
                status=status,
                data=payload,
            )
        )
        order += 1

    return MidiTrack(events=events)


def read_smf(path: os.PathLike) -> MidiFile:
    raw = Path(path).read_bytes()
    if len(raw) < 14:
        raise MidiError("File is too small to be a Standard MIDI File")
    if raw[0:4] != b"MThd":
        raise MidiError("Not a Standard MIDI File (missing MThd header)")
    header_len = struct.unpack(">I", raw[4:8])[0]
    if header_len < 6 or 8 + header_len > len(raw):
        raise MidiError("Invalid MIDI header length")
    fmt, ntrks, division = struct.unpack(">HHH", raw[8:14])
    if fmt not in (0, 1):
        raise MidiError(
            "Only SMF Type 0 and Type 1 are supported (got Type %d). "
            "/ Type 0 と Type 1 のみ対応しています。" % fmt
        )

    pos = 8 + header_len
    tracks: List[MidiTrack] = []
    for track_index in range(ntrks):
        if pos + 8 > len(raw):
            raise MidiError("Truncated track header")
        chunk_type = raw[pos : pos + 4]
        chunk_len = struct.unpack(">I", raw[pos + 4 : pos + 8])[0]
        pos += 8
        if pos + chunk_len > len(raw):
            raise MidiError("Truncated track chunk")
        chunk_data = raw[pos : pos + chunk_len]
        pos += chunk_len
        if chunk_type != b"MTrk":
            # Skip unknown chunks as the SMF spec recommends.
            continue
        tracks.append(parse_track(chunk_data, track_index))

    if not tracks:
        raise MidiError("MIDI file contains no MTrk chunks")
    return MidiFile(format=fmt, division=division, tracks=tracks)


def encode_event_body(event: MidiEvent) -> bytes:
    if event.kind == "meta":
        return bytes([0xFF, event.meta_type]) + write_vlq(len(event.data)) + event.data
    if event.kind == "sysex":
        status = event.status if event.status in (0xF0, 0xF7) else 0xF0
        return bytes([status]) + write_vlq(len(event.data)) + event.data
    if event.kind == "midi":
        return bytes([event.status]) + event.data
    raise MidiError("Unknown event kind: %s" % event.kind)


def encode_track(events: Sequence[MidiEvent]) -> bytes:
    body = bytearray()
    last_event_tick = 0
    saw_eot = False
    ordered = sorted(events, key=lambda item: (item.tick, item.order))
    for event in ordered:
        delta = event.tick - last_event_tick
        if delta < 0:
            raise MidiError("Events are not in time order")
        body.extend(write_vlq(delta))
        body.extend(encode_event_body(event))
        last_event_tick = event.tick
        if event.kind == "meta" and event.meta_type == META_END_OF_TRACK:
            saw_eot = True
    if not saw_eot:
        body.extend(write_vlq(0))
        body.extend(b"\xFF\x2F\x00")
    return b"MTrk" + struct.pack(">I", len(body)) + bytes(body)


def write_smf(path: os.PathLike, midi: MidiFile) -> None:
    if midi.format not in (0, 1):
        raise MidiError("Can only write SMF Type 0 or Type 1")
    header = b"MThd" + struct.pack(">IHHH", 6, midi.format, len(midi.tracks), midi.division)
    chunks = [encode_track(track.events) for track in midi.tracks]
    Path(path).write_bytes(header + b"".join(chunks))


def _clone_event(event: MidiEvent, order: int) -> MidiEvent:
    return MidiEvent(
        tick=event.tick,
        order=order,
        kind=event.kind,
        status=event.status,
        data=event.data,
        meta_type=event.meta_type,
    )


def collect_global_events(midi: MidiFile) -> List[MidiEvent]:
    collected: List[MidiEvent] = []
    order = 0
    for track in midi.tracks:
        for event in track.events:
            if event.kind == "sysex":
                collected.append(_clone_event(event, order))
                order += 1
            elif event.kind == "meta" and event.meta_type in GLOBAL_META_TYPES:
                collected.append(_clone_event(event, order))
                order += 1
    collected.sort(key=lambda item: (item.tick, item.order))
    for index, event in enumerate(collected):
        event.order = index
    return collected


def last_tick(midi: MidiFile) -> int:
    maximum = 0
    for track in midi.tracks:
        for event in track.events:
            if event.tick > maximum:
                maximum = event.tick
    return maximum


def make_meta_event(tick: int, order: int, meta_type: int, data: bytes) -> MidiEvent:
    return MidiEvent(tick=tick, order=order, kind="meta", meta_type=meta_type, data=data)


def track_name_event(name: str, tick: int = 0, order: int = 0) -> MidiEvent:
    return make_meta_event(tick, order, META_TRACK_NAME, name.encode("utf-8"))


def end_of_track_event(tick: int, order: int = 10**9) -> MidiEvent:
    return make_meta_event(tick, order, META_END_OF_TRACK, b"")


def iter_channel_events(midi: MidiFile) -> Iterable[Tuple[int, MidiEvent]]:
    for track_index, track in enumerate(midi.tracks):
        for event in track.events:
            if event.kind == "midi":
                yield track_index, event


def extract_notes(midi: MidiFile, drum_map: Optional[DrumMap] = None) -> List[NoteInstance]:
    """Pair Note On / Note Off events into note instances, preserving timing."""
    pending: Dict[Tuple[int, int, int], List[Tuple[int, int, int]]] = defaultdict(list)
    notes: List[NoteInstance] = []
    song_end = last_tick(midi)

    for track_index, event in iter_channel_events(midi):
        channel = event.channel if event.channel is not None else 0
        if event.is_note_on():
            pitch = event.data[0]
            velocity = event.data[1]
            pending[(track_index, channel, pitch)].append((event.tick, velocity, event.order))
        elif event.is_note_off():
            pitch = event.data[0]
            off_velocity = event.data[1] if event.message_type == 0x80 else 0
            key = (track_index, channel, pitch)
            if pending[key]:
                start, velocity, _order = pending[key].pop(0)
                stem = drum_map.stem_for_note(pitch) if drum_map else OTHER_STEM
                notes.append(
                    NoteInstance(
                        pitch=pitch,
                        channel=channel,
                        start=start,
                        end=event.tick,
                        velocity=velocity,
                        off_velocity=off_velocity,
                        stem=stem,
                        track_index=track_index,
                    )
                )

    for (track_index, channel, pitch), starts in pending.items():
        for start, velocity, _order in starts:
            stem = drum_map.stem_for_note(pitch) if drum_map else OTHER_STEM
            notes.append(
                NoteInstance(
                    pitch=pitch,
                    channel=channel,
                    start=start,
                    end=max(song_end, start),
                    velocity=velocity,
                    off_velocity=0,
                    stem=stem,
                    track_index=track_index,
                )
            )

    notes.sort(key=lambda item: (item.start, item.pitch, item.channel, item.track_index))
    return notes


def classify_events(
    midi: MidiFile, drum_map: DrumMap
) -> Tuple[Dict[str, List[MidiEvent]], Dict[str, int], List[int], int]:
    stem_events: Dict[str, List[MidiEvent]] = {stem: [] for stem in drum_map.stem_order}
    note_counts: Dict[str, int] = {stem: 0 for stem in drum_map.stem_order}
    other_pitches = set()
    cc4_count = 0
    order = 0

    def bucket(stem: str) -> str:
        if stem in stem_events:
            return stem
        return OTHER_STEM

    for _track_index, event in iter_channel_events(midi):
        cloned = _clone_event(event, order)
        order += 1
        if event.is_note_on() or event.is_note_off() or (
            event.kind == "midi" and event.message_type == 0xA0
        ):
            pitch = event.pitch if event.pitch is not None else 0
            stem = bucket(drum_map.stem_for_note(pitch))
            stem_events[stem].append(cloned)
            if event.is_note_on():
                note_counts[stem] += 1
                if stem == OTHER_STEM:
                    other_pitches.add(pitch)
            continue

        if event.is_cc():
            cc_number = event.data[0]
            routed = drum_map.stem_for_cc(cc_number)
            if cc_number == 4:
                cc4_count += 1
            if routed:
                stem_events[bucket(routed)].append(cloned)
            else:
                # Keep unmapped controllers so performance data is never dropped.
                stem_events[OTHER_STEM].append(cloned)
            continue

        # Program change, channel pressure, pitch bend, and other channel messages.
        stem_events[OTHER_STEM].append(cloned)

    return stem_events, note_counts, sorted(other_pitches), cc4_count


def stem_has_notes(events: Sequence[MidiEvent]) -> bool:
    return any(event.is_note_on() for event in events)


def stem_has_content(stem: str, events: Sequence[MidiEvent]) -> bool:
    if stem_has_notes(events):
        return True
    # Keep the hi-hat stem if it only carries CC4 pedal data.
    if stem == "Hi-Hat" and any(event.is_cc(4) for event in events):
        return True
    # Keep Other if it holds leftover channel messages even without notes.
    if stem == OTHER_STEM and events:
        return True
    # Keep a stem that received routed controller data even without notes.
    if any(event.is_cc() for event in events):
        return True
    return False


def build_conductor_track(global_events: Sequence[MidiEvent], song_end: int, name: str) -> MidiTrack:
    events = [track_name_event(name, 0, -2)]
    for event in global_events:
        events.append(_clone_event(event, event.order))
    events.append(end_of_track_event(song_end))
    return MidiTrack(events=events)


def build_stem_track(stem: str, events: Sequence[MidiEvent], song_end: int) -> MidiTrack:
    track_events = [track_name_event(stem, 0, -1)]
    for index, event in enumerate(sorted(events, key=lambda item: (item.tick, item.order))):
        track_events.append(_clone_event(event, index))
    track_events.append(end_of_track_event(song_end))
    return MidiTrack(events=track_events)


def write_individual_stem(
    path: Path,
    midi: MidiFile,
    stem: str,
    events: Sequence[MidiEvent],
    global_events: Sequence[MidiEvent],
    song_end: int,
) -> None:
    output = MidiFile(
        format=1,
        division=midi.division,
        tracks=[
            build_conductor_track(global_events, song_end, "Tempo Map"),
            build_stem_track(stem, events, song_end),
        ],
    )
    write_smf(path, output)


def write_combined_file(
    path: Path,
    midi: MidiFile,
    active_stems: Sequence[str],
    stem_events: Dict[str, List[MidiEvent]],
    global_events: Sequence[MidiEvent],
    song_end: int,
) -> None:
    tracks = [build_conductor_track(global_events, song_end, "Tempo Map")]
    for stem in active_stems:
        tracks.append(build_stem_track(stem, stem_events[stem], song_end))
    write_smf(path, MidiFile(format=1, division=midi.division, tracks=tracks))


def default_output_dir(input_path: Path) -> Path:
    return input_path.parent / ("%s_stems" % input_path.stem)


def split_midi_file(
    input_path: os.PathLike,
    map_id: str = DEFAULT_MAP_ID,
    output_dir: Optional[os.PathLike] = None,
) -> SplitResult:
    source = Path(input_path).expanduser().resolve()
    if not source.is_file():
        raise MidiError("MIDI file not found / MIDIファイルが見つかりません: %s" % source)

    drum_map = load_drum_map(map_id)
    midi = read_smf(source)
    midi.ppq  # Validate PPQ division.

    destination = Path(output_dir).expanduser().resolve() if output_dir else default_output_dir(source)
    destination.mkdir(parents=True, exist_ok=True)

    global_events = collect_global_events(midi)
    song_end = last_tick(midi)
    stem_events, note_counts, other_pitches, cc4_count = classify_events(midi, drum_map)

    active_stems = [stem for stem in drum_map.stem_order if stem_has_content(stem, stem_events[stem])]
    stem_files: "OrderedDict[str, Path]" = OrderedDict()
    for stem in active_stems:
        filename = drum_map.file_name(stem)
        path = destination / filename
        write_individual_stem(path, midi, stem, stem_events[stem], global_events, song_end)
        stem_files[stem] = path

    combined_path = destination / ("%s_all_stems.mid" % source.stem)
    write_combined_file(combined_path, midi, active_stems, stem_events, global_events, song_end)

    ordered_counts: "OrderedDict[str, int]" = OrderedDict(
        (stem, note_counts[stem]) for stem in drum_map.stem_order
    )
    total_notes = sum(note_counts.values())
    return SplitResult(
        input_path=source,
        output_dir=destination,
        map_id=drum_map.map_id,
        map_name=drum_map.name,
        note_counts=ordered_counts,
        other_pitches=other_pitches,
        stem_files=stem_files,
        combined_path=combined_path,
        total_notes=total_notes,
        cc4_count=cc4_count,
        stem_order=drum_map.stem_order,
    )


def format_summary(result: SplitResult) -> str:
    lines = [
        "=== Drum Stem Splitter / ドラムステム分割 ===",
        "入力 / Input : %s" % result.input_path,
        "マップ / Map  : %s (%s)" % (result.map_id, result.map_name),
        "出力 / Output: %s" % result.output_dir,
        "",
    ]
    width = max((len(stem) for stem in result.stem_order), default=6)
    for stem in result.stem_order:
        count = result.note_counts[stem]
        if stem in result.stem_files:
            lines.append(
                "  %-*s : %4d notes  -> %s" % (width, stem, count, result.stem_files[stem].name)
            )
        else:
            lines.append("  %-*s : %4d notes  (skipped / 空のため省略)" % (width, stem, count))
    lines.append("")
    if result.note_counts.get(OTHER_STEM):
        pitches = ", ".join(str(pitch) for pitch in result.other_pitches)
        lines.append(
            "注意 / Notice: Other に未マップのノートがあります。MIDI note numbers: %s" % pitches
        )
        lines.append(
            "マップを確認するか、Other トラックのノート番号を見てキットに合わせてください。"
        )
    else:
        lines.append("Other: 未マップのノートはありません / no unmapped notes")
    if result.cc4_count:
        lines.append("CC4 (Hi-Hat pedal) events routed to Hi-Hat: %d" % result.cc4_count)
    lines.append("合計 / Total notes: %d" % result.total_notes)
    lines.append("結合ファイル / Combined: %s" % result.combined_path.name)
    lines.append("Logic Pro では結合ファイルをドラッグすると、ステム名のトラックが並びます。")
    return "\n".join(lines)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Split a drum MIDI file into map-defined stems for Logic Pro. "
            "/ ドラムMIDIをステム（パラデータ）に分割します。"
        )
    )
    parser.add_argument("midi_file", nargs="?", help="Input .mid / .midi file")
    parser.add_argument(
        "--map",
        default=DEFAULT_MAP_ID,
        help="Drum map id in maps/ (default: %s)" % DEFAULT_MAP_ID,
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Output folder (default: <input_stem>_stems next to the MIDI file)",
    )
    parser.add_argument(
        "--list-maps",
        action="store_true",
        help="List available drum maps and exit",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.list_maps:
        ids = list_map_ids()
        if not ids:
            print("No drum maps found in %s" % maps_dir())
            return 1
        print("Available drum maps / 利用可能なドラムマップ:")
        for map_id in ids:
            try:
                drum_map = load_drum_map(map_id)
                print("  %s  —  %s / %s" % (map_id, drum_map.name, drum_map.name_ja))
            except MidiError:
                print("  %s" % map_id)
        return 0

    if not args.midi_file:
        parser.print_help()
        print("\nMIDIファイルを指定してください / Please provide a MIDI file.", file=sys.stderr)
        return 2

    try:
        result = split_midi_file(args.midi_file, map_id=args.map, output_dir=args.output_dir)
    except MidiError as exc:
        print("Error / エラー: %s" % exc, file=sys.stderr)
        return 1
    except OSError as exc:
        print("Error / エラー: %s" % exc, file=sys.stderr)
        return 1

    print(format_summary(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
