/*
  DrumStemFilter_Multi.js  —  Logic Pro MIDI FX Scripter
  =====================================================

  日本語:
    複数のドラム音源マップ（Logic Drum Kit Designer / Addictive Drums 2 /
    Superior Drummer 3）を切り替えられる Scripter スクリプトです。
    Logic 標準マップだけを使う場合は、従来どおり DrumStemFilter.js を使えます。

    1. ドラムのソフトウェア音源トラックを選択します。
    2. MIDI FX スロットをクリックし、「Scripter」を挿入します。
    3. Scripter の編集画面にこのファイルの内容をすべて貼り付け、「Run Script」を押します。
    4. 「Drum Map」で音源を選びます。既定は Logic Drum Kit Designer です。
    5. 「Stem」メニューで聴きたいパラ（Kick / Snare / Hi-Hat など）を選びます。
       「All (Passthrough)」は元のドラムMIDIをそのまま通します。
    6. 再生中に Drum Map や Stem を切り替えても、このスクリプトが通したノートは
       Note Off されるので音が残りません。
    7. CC4（フットコントローラー / ハイハットペダル）は Stem が All または Hi-Hat のときだけ通ります。
    8. 「Debug Log」を On にすると、Note On を Trace します。

  English:
    Paste this entire file into Logic Pro's MIDI FX Scripter, then click Run Script.
    Choose a Drum Map (Logic Drum Kit Designer / Addictive Drums 2 /
    Superior Drummer 3), then choose a Stem to monitor or print one drum part.
    All (Passthrough) sends every event unchanged and does not track notes.
    Switching Drum Map or Stem during playback sends Note Off for notes this
    script passed through. CC4 (hi-hat pedal) passes for All or Hi-Hat.
    Turn Debug Log On to Trace Note On events.

    The original Logic-only script remains in DrumStemFilter.js.

  Drum Maps:
    Logic Drum Kit Designer  — maps/logic_standard.json
    Addictive Drums 2        — maps/addictive_drums_2.json
    Superior Drummer 3       — maps/superior_drummer_3.json
*/

// NOTE_MAP_BEGIN logic_standard
var LOGIC_STANDARD_NOTE_TO_STEM = {
    28: "Crash",
    29: "Crash",
    31: "Hi-Hat",
    32: "Snare",
    33: "Hi-Hat",
    34: "Snare",
    35: "Kick",
    36: "Kick",
    37: "Snare",
    38: "Snare",
    39: "Clap",
    40: "Snare",
    41: "Tom",
    42: "Hi-Hat",
    43: "Tom",
    44: "Hi-Hat",
    45: "Tom",
    46: "Hi-Hat",
    47: "Tom",
    48: "Tom",
    49: "Crash",
    50: "Tom",
    51: "Ride",
    52: "Ride",
    53: "Ride",
    54: "Tambourine",
    55: "Crash",
    56: "Cowbell",
    57: "Crash",
    59: "Ride",
    69: "Shaker",
    70: "Shaker",
    75: "Clave"
};
// NOTE_MAP_END logic_standard

// NOTE_MAP_BEGIN addictive_drums_2
var ADDICTIVE_DRUMS_2_NOTE_TO_STEM = {
    3: "Ride",
    4: "Ride",
    5: "Snare",
    6: "Snare",
    7: "Hi-Hat",
    8: "Hi-Hat",
    9: "Hi-Hat",
    26: "Snare",
    28: "Snare",
    29: "Snare",
    30: "Snare",
    31: "Snare",
    32: "Snare",
    33: "Snare",
    34: "Snare",
    35: "Snare",
    36: "Kick",
    37: "Snare",
    38: "Snare",
    39: "Snare",
    40: "Snare",
    41: "Snare",
    42: "Snare",
    43: "Snare",
    44: "Snare",
    45: "Ride",
    46: "Crash",
    48: "Hi-Hat",
    49: "Hi-Hat",
    50: "Hi-Hat",
    51: "Hi-Hat",
    52: "Hi-Hat",
    53: "Hi-Hat",
    54: "Hi-Hat",
    55: "Hi-Hat",
    56: "Hi-Hat",
    57: "Hi-Hat",
    58: "Hi-Hat",
    59: "Hi-Hat",
    60: "Ride",
    61: "Ride",
    62: "Ride",
    63: "Ride",
    65: "Tom",
    66: "Tom",
    67: "Tom",
    68: "Tom",
    69: "Tom",
    70: "Tom",
    71: "Tom",
    72: "Tom",
    75: "Snare",
    77: "Crash",
    78: "Crash",
    79: "Crash",
    80: "Crash",
    81: "Crash",
    82: "Crash",
    84: "Ride",
    85: "Ride",
    86: "Ride",
    87: "Ride",
    89: "Crash",
    90: "Crash",
    91: "Crash",
    92: "Crash",
    93: "Crash",
    94: "Crash"
};
// NOTE_MAP_END addictive_drums_2

// NOTE_MAP_BEGIN superior_drummer_3
var SUPERIOR_DRUMMER_3_NOTE_TO_STEM = {
    6: "Snare",
    7: "Hi-Hat",
    8: "Hi-Hat",
    9: "Hi-Hat",
    10: "Hi-Hat",
    11: "Hi-Hat",
    12: "Hi-Hat",
    13: "Hi-Hat",
    14: "Hi-Hat",
    15: "Hi-Hat",
    16: "Hi-Hat",
    17: "Hi-Hat",
    18: "Hi-Hat",
    19: "Hi-Hat",
    20: "Hi-Hat",
    21: "Hi-Hat",
    22: "Hi-Hat",
    23: "Hi-Hat",
    24: "Hi-Hat",
    25: "Hi-Hat",
    26: "Hi-Hat",
    27: "Crash",
    28: "Crash",
    29: "Crash",
    30: "Ride",
    31: "Crash",
    32: "Crash",
    33: "Snare",
    34: "Kick",
    35: "Kick",
    36: "Kick",
    37: "Snare",
    38: "Snare",
    39: "Snare",
    40: "Snare",
    41: "Tom",
    42: "Hi-Hat",
    43: "Tom",
    44: "Hi-Hat",
    45: "Tom",
    46: "Hi-Hat",
    47: "Tom",
    48: "Tom",
    49: "Crash",
    50: "Crash",
    51: "Ride",
    52: "Crash",
    53: "Ride",
    54: "Crash",
    55: "Crash",
    56: "Crash",
    57: "Crash",
    58: "Crash",
    59: "Ride",
    60: "Hi-Hat",
    61: "Hi-Hat",
    62: "Hi-Hat",
    63: "Hi-Hat",
    64: "Hi-Hat",
    66: "Snare",
    67: "Snare",
    68: "Snare",
    69: "Snare",
    70: "Snare",
    71: "Snare",
    72: "Tom",
    73: "Tom",
    74: "Tom",
    75: "Tom",
    76: "Snare",
    77: "Tom",
    78: "Tom",
    79: "Tom",
    80: "Tom",
    81: "Tom",
    82: "Tom",
    83: "Crash",
    84: "Crash",
    85: "Crash",
    86: "Crash",
    87: "Crash",
    88: "Crash",
    89: "Crash",
    90: "Crash",
    91: "Crash",
    92: "Crash",
    93: "Crash",
    94: "Crash",
    95: "Crash",
    96: "Crash",
    97: "Crash",
    98: "Crash",
    99: "Crash",
    100: "Crash",
    101: "Crash",
    102: "Crash",
    103: "Crash",
    104: "Crash",
    105: "Crash",
    106: "Crash",
    107: "Crash",
    108: "Crash",
    109: "Crash",
    110: "Crash",
    111: "Crash",
    112: "Crash",
    113: "Ride",
    114: "Ride",
    115: "Ride",
    116: "Ride",
    117: "Ride",
    118: "Ride",
    119: "Hi-Hat",
    120: "Hi-Hat",
    121: "Hi-Hat",
    122: "Hi-Hat",
    123: "Hi-Hat",
    124: "Hi-Hat",
    125: "Snare",
    126: "Snare",
    127: "Snare"
};
// NOTE_MAP_END superior_drummer_3

var DRUM_MAP_MENU = [
    "Logic Drum Kit Designer",
    "Addictive Drums 2",
    "Superior Drummer 3"
];

var DRUM_MAP_TABLES = [
    LOGIC_STANDARD_NOTE_TO_STEM,
    ADDICTIVE_DRUMS_2_NOTE_TO_STEM,
    SUPERIOR_DRUMMER_3_NOTE_TO_STEM
];

var STEM_MENU = [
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
    "Other (Unmapped)"
];

var DEBUG_MENU = [
    "Off",
    "On"
];

var PluginParameters = [
    {
        name: "Drum Map",
        type: "menu",
        valueStrings: DRUM_MAP_MENU,
        defaultValue: 0
    },
    {
        name: "Stem",
        type: "menu",
        valueStrings: STEM_MENU,
        defaultValue: 0
    },
    {
        name: "Debug Log",
        type: "menu",
        valueStrings: DEBUG_MENU,
        defaultValue: 0
    }
];

// Cached from ParameterChanged. HandleMIDI must not call GetParameter().
var currentMapIndex = 0;
var currentStemIndex = 0;
var debugLog = false;

// Active notes keyed by "channel_pitch". sent=true means a Note On was passed through.
var activeNotes = {};

function menuIndex(value, labels) {
    if (typeof value === "string") {
        var found = labels.indexOf(value);
        return found < 0 ? 0 : found;
    }
    var index = value | 0;
    if (index < 0 || index >= labels.length) {
        return 0;
    }
    return index;
}

function selectedStemName() {
    var label = STEM_MENU[currentStemIndex] || STEM_MENU[0];
    if (label === "Other (Unmapped)") {
        return "Other";
    }
    return label;
}

function currentNoteMap() {
    return DRUM_MAP_TABLES[currentMapIndex] || LOGIC_STANDARD_NOTE_TO_STEM;
}

function stemForPitch(pitch) {
    var stem = currentNoteMap()[pitch];
    if (stem) {
        return stem;
    }
    return "Other";
}

function shouldPassPitch(pitch) {
    return stemForPitch(pitch) === selectedStemName();
}

function shouldPassCC4() {
    return selectedStemName() === "Hi-Hat";
}

function noteKey(channel, pitch) {
    return String(channel) + "_" + String(pitch);
}

function sendNoteOff(channel, pitch) {
    var off = new NoteOff();
    off.channel = channel;
    off.pitch = pitch;
    off.velocity = 0;
    off.send();
}

function handleNoteOff(event) {
    var key = noteKey(event.channel, event.pitch);
    var state = activeNotes[key];
    if (state) {
        delete activeNotes[key];
        if (state.sent) {
            event.send();
        }
        return;
    }
    // No tracked Note On: pass the Note Off only if this pitch belongs to the
    // selected stem, so a late Note Off can still silence a voice.
    if (shouldPassPitch(event.pitch)) {
        event.send();
    }
}

function HandleMIDI(event) {
    if (debugLog && event instanceof NoteOn) {
        event.trace();
    }

    // All (Passthrough): send every event unchanged, with no note tracking.
    if (currentStemIndex === 0) {
        event.send();
        return;
    }

    if (event instanceof NoteOn) {
        if (event.velocity === 0) {
            handleNoteOff(event);
            return;
        }
        var pass = shouldPassPitch(event.pitch);
        activeNotes[noteKey(event.channel, event.pitch)] = {
            channel: event.channel,
            pitch: event.pitch,
            sent: pass
        };
        if (pass) {
            event.send();
        }
        return;
    }

    if (event instanceof NoteOff) {
        handleNoteOff(event);
        return;
    }

    if (event instanceof ControlChange && event.number === 4) {
        if (shouldPassCC4()) {
            event.send();
        }
    }
}

function silenceNotesThatNoLongerPass() {
    var key;
    for (key in activeNotes) {
        if (!activeNotes.hasOwnProperty(key)) {
            continue;
        }
        var state = activeNotes[key];
        if (state.sent && !shouldPassPitch(state.pitch)) {
            sendNoteOff(state.channel, state.pitch);
            state.sent = false;
        }
    }
}

function ParameterChanged(param, value) {
    if (param === 0) {
        currentMapIndex = menuIndex(value, DRUM_MAP_MENU);
    } else if (param === 1) {
        currentStemIndex = menuIndex(value, STEM_MENU);
    } else if (param === 2) {
        debugLog = menuIndex(value, DEBUG_MENU) === 1;
    } else {
        currentMapIndex = menuIndex(GetParameter("Drum Map"), DRUM_MAP_MENU);
        currentStemIndex = menuIndex(GetParameter("Stem"), STEM_MENU);
        debugLog = menuIndex(GetParameter("Debug Log"), DEBUG_MENU) === 1;
    }
    silenceNotesThatNoLongerPass();
}

function Reset() {
    var key;
    for (key in activeNotes) {
        if (!activeNotes.hasOwnProperty(key)) {
            continue;
        }
        var state = activeNotes[key];
        if (state.sent) {
            sendNoteOff(state.channel, state.pitch);
        }
    }
    activeNotes = {};
}
