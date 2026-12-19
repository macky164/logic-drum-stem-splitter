/*
  DrumStemFilter.js  —  Logic Pro MIDI FX Scripter
  =================================================

  日本語:
    1. ドラムのソフトウェア音源トラックを選択します。
    2. MIDI FX スロットをクリックし、「Scripter」を挿入します。
    3. Scripter の編集画面にこのファイルの内容をすべて貼り付け、「Run Script」を押します。
    4. 「Stem」メニューで聴きたいパラ（Kick / Snare / Hi-Hat など）を選びます。
       「All (Passthrough)」は元のドラムMIDIをそのまま通します。
    5. 再生中に Stem を切り替えても、このスクリプトが通したノートは Note Off されるので音が残りません。
    6. CC4（フットコントローラー / ハイハットペダル）は Stem が All または Hi-Hat のときだけ通ります。
    7. 「Debug Log」を On にすると、Note On を Trace します。

  English:
    Paste this entire file into Logic Pro's MIDI FX Scripter, then click Run Script.
    Choose a Stem to monitor or print one drum part. All (Passthrough) sends every
    event unchanged and does not track notes. Switching away from a filtered Stem
    sends Note Off for notes this script passed through. CC4 (hi-hat pedal) passes
    for All or Hi-Hat. Turn Debug Log On to Trace Note On events.

  Drum Map: Logic Drum Kit Designer
  Note mappings match maps/logic_standard.json.
  Future maps can be added to the note table without changing the filter logic.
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

function stemForPitch(pitch) {
    var stem = LOGIC_STANDARD_NOTE_TO_STEM[pitch];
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
        currentStemIndex = menuIndex(value, STEM_MENU);
    } else if (param === 1) {
        debugLog = menuIndex(value, DEBUG_MENU) === 1;
    } else {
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
