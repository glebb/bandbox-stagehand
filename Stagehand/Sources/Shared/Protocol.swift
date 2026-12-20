import Foundation

// JBL BandBox Trio control protocol (reverse engineered; see protocol-notes.md).
//
// Every message, both directions, little-endian:
//   00 dd | type u16 | fragTotal u8, fragIndex u8 | length u16 | payload
// GET payload:   list of u16 property IDs
// SET payload:   property records
// Replies/events: u16 status + property records
// Property record: id u16 | length u16 | value

enum MessageType: UInt16 {
    case get = 1, set = 2, event = 3, ack = 4
}

struct PropertyRecord {
    let id: UInt16
    let value: [UInt8]
}

enum Property {
    static let modelName: UInt16 = 0x0006
    static let battery: UInt16 = 0x000D
    static let keepAlive: UInt16 = 0x0002
    static let musicSource: UInt16 = 0x0BA1       // the music source playing (AudioSource)
    static let usbStatus: UInt16 = 0x200A         // what is in the USB-C port (USBStatus)
    static let musicMuted: UInt16 = 0x2D41        // 01: the music source is muted
    /// The JBL app's AudioVolume: the level of the music the speaker plays (from a computer over USB,
    /// Bluetooth or aux), 0-32. The speaker shows it as channel 4, which has no input jack.
    static let streamVolume: UInt16 = 0x2D42
    static let stemType: UInt16 = 0x3081          // ch type: stem channel 1-2 type (StemType)
    static let stemLevel: UInt16 = 0x3082         // ch VV: stem channel 1-3 volume, 0-32
    static let stemTypeQuery: UInt16 = 0x3083     // SET ch: speaker answers with a stemType event
    static let stemLevelQuery: UInt16 = 0x3084    // SET ch: speaker answers with a stemLevel event
    static let stemAI: UInt16 = 0x3085
    static let karaoke: UInt16 = 0x3080           // 00/01: STEM AI karaoke mode (vocals and others only)
    static let pitchShiftActive: UInt16 = 0x30C0  // 01 while the pitch shift isn't 0 (event only)
    static let pitchShift: UInt16 = 0x30C1        // signed semitones, ff = -1
    static let tuner: UInt16 = 0x3100
    static let tunerReference: UInt16 = 0x3103
    static let tunerFeed: UInt16 = 0x3106         // string mode's live readings (TunerReading)
    static let tunerChromatic: UInt16 = 0x3107    // 01: the tuner is chromatic, any note; 00: guitar strings
    static let chromaticFeed: UInt16 = 0x3108     // chromatic mode's live readings (ChromaticReading)
    static let outputLocation: UInt16 = 0x3180    // where the speaker sends what it records (OutputLocation)
    /// Separate tracks: 01 each input on a USB channel of its own (input 3 on USB 3), 00 the inputs on
    /// USB 1 and 2. Both after the tone: it isn't a dry feed. Tried on a Trio, 2026-12-20.
    static let separateTracks: UInt16 = 0x3182
    /// Direct monitor, the JBL app's Output page with "PC" picked: 01 the speaker plays the inputs it
    /// sends to the computer, 00 it doesn't (the DI). What the computer plays is a music source, not an input.
    static let directMonitor: UInt16 = 0x3187
    static let channelQuery: UInt16 = 0x3400      // SET n: speaker answers with a channelInfo event
    static let channelInfo: UInt16 = 0x3401       // n plugged type: what is in channel n; its volume is level (n, type)
    static let pickupQuery: UInt16 = 0x3402       // SET ch: speaker answers with a pickup event
    static let pickup: UInt16 = 0x3403            // ch type: guitar channel ch's pickup type (Pickup)
    static let levelQuery: UInt16 = 0x3405
    static let level: UInt16 = 0x3406
    static let presetLibrary: UInt16 = 0x3440     // GET: all tones (id, category, name); 2 fragments
    static let presetQuery: UInt16 = 0x3441       // SET ch: speaker answers with a preset event
    static let preset: UInt16 = 0x3442            // ch NN: guitar channel ch (1 or 3) plays tone NN from the library
    static let toneDetailsQuery: UInt16 = 0x3443  // SET NN: speaker answers with a toneDetails event
    static let toneDetails: UInt16 = 0x3444       // tone NN's name and effect blocks
    static let effectBlock: UInt16 = 0x3445       // SET ch NN op slot …: 01 bypass, 02 / 03 model, 04 one param (EffectOp)
    static let toneAction: UInt16 = 0x3446        // ch op NN target cat len name: save, save as, rename… (ToneAction)
    static let presetCategories: UInt16 = 0x344A  // GET: category names
    static let pageInUse: UInt16 = 0x3804         // page state: which tool page a client has open (PageInUse)
    static let capabilities: UInt16 = 0x3805      // the speaker's features, one Capability byte each
}

/// 0x3804 `page state`, as the JBL app sends it while one of its tool pages is open.
enum PageInUse {
    static let tuner: UInt8 = 1                   // also 2 looper, 3 drums, 4 metronome
    static let notInUse: UInt8 = 0, appInUse: UInt8 = 2
}

/// The features in the speaker's capability list (0x3805) that Stagehand looks at.
enum Capability: UInt8 {
    case chromaticTuning = 1                      // the tuner's chromatic mode
    case outputToComputer = 13                    // the JBL app's Output to "PC", with direct monitor
}

/// A music source (0x0BA1, and the low bits of 0x200A), by the JBL app's list.
enum AudioSource: UInt8 {
    case none = 0, bluetooth = 1, aux = 2, usbDrive = 3, optical = 4, fmRadio = 5, dabRadio = 6
    case computer = 7                             // USB Audio Class: a computer with the speaker as its sound card
    case rca = 8, a2b = 9, coaxial = 10, auracast = 16

    var name: String {
        switch self {
        case .none: "Nothing"
        case .bluetooth: "Bluetooth"
        case .aux: "Aux"
        case .usbDrive: "USB drive"
        case .optical: "Optical"
        case .fmRadio: "FM radio"
        case .dabRadio: "DAB radio"
        case .computer: "Computer"
        case .rca: "RCA"
        case .a2b: "A2B"
        case .coaxial: "Coaxial"
        case .auracast: "Auracast"
        }
    }
}

/// The USB-C port (0x200A): bit 7 set when something is plugged in, the rest what it runs as.
struct USBStatus: Equatable {
    let plugged: Bool
    let source: AudioSource?

    init(_ byte: UInt8) {
        plugged = byte & 0x80 != 0
        source = AudioSource(rawValue: byte & 0x7F)
    }

    /// A computer is using the speaker as its sound card.
    var hasComputer: Bool { plugged && source == .computer }
}

/// Where the speaker sends what it records (0x3180): the JBL app's "Output to".
enum OutputLocation: UInt8 {
    case phone = 0, usbDrive = 1, computer = 2

    var name: String {
        switch self {
        case .phone: "the phone"
        case .usbDrive: "the USB drive"
        case .computer: "the computer"
        }
    }
}

struct Tone: Identifiable, Hashable {
    let id: Int
    let categoryID: Int
    let name: String

    /// Saved by the user (save as): 0x33 up; the 27 factory tones are 0x01–0x1b.
    /// User tones can be renamed and deleted, factory tones reset.
    var isUser: Bool { id >= 0x33 }
}

/// One knob of an effect block: parameter ID and value (meaning per model, see EffectSlot.models).
struct EffectParam: Hashable {
    let id: UInt8
    var value: Float
}

/// One effect slot of a tone, as carried in 0x3444 and 0x3445:
/// slot u8 | model u16 | bypass u8 | k u8 | k × (param u8, float32).
struct EffectBlock: Hashable {
    let slot: Int
    let model: UInt16
    var bypassed: Bool
    var params: [EffectParam]

    var bytes: [UInt8] {
        [UInt8(slot)] + BandBoxProtocol.le16(model) + [bypassed ? 1 : 0, UInt8(params.count)]
            + params.flatMap { [$0.id] + BandBoxProtocol.f32($0.value) }
    }

    func value(_ param: UInt8) -> Float? { params.first { $0.id == param }?.value }
}

/// A tone's name and its eight effect blocks (0x3444).
struct ToneDetails: Equatable {
    let id: Int
    var name: String
    var blocks: [EffectBlock]

    func block(_ slot: EffectSlot) -> EffectBlock? { blocks.first { $0.slot == slot.rawValue } }
}

/// The ops of 0x3445: `ch NN op slot …`, editing the tone the channel plays until it's saved.
enum EffectOp: UInt8 {
    case block = 0x00       // speaker → host: a whole block, the answer to a model change
    case bypass = 0x01      // a whole block; only its bypass byte is applied
    case model = 0x02       // slot model(u16) ff 00
    case variant = 0x03     // the same, between the variants of the amps and cabs
    case param = 0x04       // slot model(u16) ff 01 param f32: one knob
}

/// The ops of 0x3446: `ch op NN target cat len name…` (protocol-notes.md, Tone actions).
enum ToneAction: UInt8 {
    case reset = 0x02       // factory tone back to factory settings
    case rename = 0x03      // user tone, target = NN
    case save = 0x04        // edits into the tone itself
    case delete = 0x07      // user tone
    case discard = 0x08     // drop the edits
    case saveAs = 0x09      // a new user tone with the edits; the echo's target is its ID
}

/// A tone made by save as, and the guitar channel it was saved from.
struct CreatedTone: Equatable, Identifiable {
    let channel: Int
    let id: Int
}

/// The pedals the tones screen switches, by their slot in a tone's chain.
enum Pedal: Int, CaseIterable, Identifiable, Codable {
    case compressor = 1, distortion = 2, fx = 5, delay = 6, reverb = 7

    var id: Int { rawValue }
    var slot: EffectSlot { EffectSlot(rawValue: rawValue)! }
    var name: String { slot.name }
    var models: [EffectModel] { slot.models }
}

/// What a channel's switch is set to (channel 3 is always guitar).
enum InputType: UInt8 {
    case mic = 1, guitar = 2, line = 3
}

/// One input channel's state, from 0x3401.
struct ChannelInput: Equatable {
    let plugged: Bool
    let type: InputType?

    var hasGuitar: Bool { plugged && type == .guitar }
}

/// A guitar input's pickup setting, in the order the controller shows them.
enum Pickup: UInt8, CaseIterable, Identifiable {
    case active = 1, passiveHumbucker = 2, singleCoil = 0

    var id: UInt8 { rawValue }
    var name: String {
        switch self {
        case .active: "Active"
        case .passiveHumbucker: "Humbucker"
        case .singleCoil: "Single coil"
        }
    }
}

enum StemType: UInt8, CaseIterable, Identifiable {
    case off = 0, guitar = 1, vocals = 2, drums = 3

    var id: UInt8 { rawValue }
    var name: String {
        switch self {
        case .off: "Off"
        case .guitar: "Guitar"
        case .vocals: "Vocals"
        case .drums: "Drums"
        }
    }
}

/// One sample of the live tuner feed (0x3106), in string mode: it matches a guitar's six strings.
struct TunerReading: Equatable {
    let frequency: Float
    let string: Int         // 1 = high E … 6 = low E
    let cents: Float
    let hasSignal: Bool

    var noteName: String {
        ["", "E", "B", "G", "D", "A", "E"][min(max(string, 0), 6)]
    }
}

/// One sample of the chromatic tuner (0x3108): the nearest note, in any tuning, and how far off it is.
struct ChromaticReading: Equatable {
    let semitonesFromA4: Int   // the nearest note: 0 A4, −5 E4, −29 E2 (the JBL app names C2–B4)
    let cents: Int             // from that note, −50…50; below 0 is flat
    let frequency: Float       // what it hears, Hz
    let hasSignal: Bool

    private static let names = ["C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B"]
    private var midiNote: Int { 69 + semitonesFromA4 }

    var noteName: String { Self.names[(midiNote % 12 + 12) % 12] }
    var octave: Int { Int((Double(midiNote) / 12).rounded(.down)) - 1 }
}

struct Message {
    let type: UInt16
    let fragmentTotal: UInt8
    let fragmentIndex: UInt8
    let payload: [UInt8]
}

enum BandBoxProtocol {
    static func le16(_ v: UInt16) -> [UInt8] { [UInt8(v & 0xFF), UInt8(v >> 8)] }

    static func f32(_ v: Float) -> [UInt8] {
        let bits = v.bitPattern
        return [UInt8(bits & 0xFF), UInt8(bits >> 8 & 0xFF), UInt8(bits >> 16 & 0xFF), UInt8(bits >> 24)]
    }

    static func f32(_ v: [UInt8], at i: Int) -> Float {
        Float(bitPattern: UInt32(v[i]) | UInt32(v[i + 1]) << 8 | UInt32(v[i + 2]) << 16 | UInt32(v[i + 3]) << 24)
    }

    /// 0x3446: `ch op NN target cat len name`; ff where a field doesn't apply.
    static func toneAction(_ op: ToneAction, channel: Int, tone: Int, target: UInt8 = 0xFF,
                           category: UInt8 = 0xFF, name: String = "") -> Data {
        let n = Array(name.utf8.prefix(255))
        return set(Property.toneAction, [UInt8(channel), op.rawValue, UInt8(tone), target, category, UInt8(n.count)] + n)
    }

    static func frame(_ type: MessageType, _ payload: [UInt8]) -> Data {
        Data([0x00, 0xDD] + le16(type.rawValue) + [0x01, 0x00] + le16(UInt16(payload.count)) + payload)
    }

    static func get(_ ids: [UInt16]) -> Data {
        frame(.get, ids.flatMap(le16))
    }

    static func set(_ records: [PropertyRecord]) -> Data {
        frame(.set, records.flatMap { le16($0.id) + le16(UInt16($0.value.count)) + $0.value })
    }

    static func set(_ id: UInt16, _ value: [UInt8]) -> Data {
        set([PropertyRecord(id: id, value: value)])
    }

    static func parse(_ data: Data) -> Message? {
        let b = [UInt8](data)
        guard b.count >= 8, b[0] == 0x00, b[1] == 0xDD else { return nil }
        return Message(type: UInt16(b[2]) | UInt16(b[3]) << 8,
                       fragmentTotal: b[4], fragmentIndex: b[5],
                       payload: Array(b[8...]))
    }

    /// Splits a reply/event payload into its status and property records.
    static func records(_ payload: [UInt8]) -> (status: UInt16, records: [PropertyRecord]) {
        guard payload.count >= 2 else { return (0, []) }
        let status = UInt16(payload[0]) | UInt16(payload[1]) << 8
        var out: [PropertyRecord] = []
        var i = 2
        while i + 4 <= payload.count {
            let id = UInt16(payload[i]) | UInt16(payload[i + 1]) << 8
            let len = Int(UInt16(payload[i + 2]) | UInt16(payload[i + 3]) << 8)
            guard i + 4 + len <= payload.count else { break }
            out.append(PropertyRecord(id: id, value: Array(payload[i + 4 ..< i + 4 + len])))
            i += 4 + len
        }
        return (status, out)
    }

    /// Entries of the form `id cat len name` (tone library, 0x3440).
    static func tones(_ v: [UInt8]) -> [Tone] {
        var out: [Tone] = []
        var i = 0
        while i + 3 <= v.count, i + 3 + Int(v[i + 2]) <= v.count {
            let n = Int(v[i + 2])
            out.append(Tone(id: Int(v[i]), categoryID: Int(v[i + 1]),
                            name: String(decoding: v[i + 3 ..< i + 3 + n], as: UTF8.self)))
            i += 3 + n
        }
        return out
    }

    /// Entries of the form `cat len name` (tone categories, 0x344a).
    static func categories(_ v: [UInt8]) -> [Int: String] {
        var out: [Int: String] = [:]
        var i = 0
        while i + 2 <= v.count, i + 2 + Int(v[i + 1]) <= v.count {
            let n = Int(v[i + 1])
            out[Int(v[i])] = String(decoding: v[i + 2 ..< i + 2 + n], as: UTF8.self)
            i += 2 + n
        }
        return out
    }

    /// One effect block starting at `i`; nil if it runs past the end.
    static func effectBlock(_ v: [UInt8], at i: Int) -> EffectBlock? {
        guard i + 5 <= v.count else { return nil }
        let end = i + 5 + Int(v[i + 4]) * 5
        guard end <= v.count else { return nil }
        // A value that isn't a number would crash the knobs' Int conversions; show it as 0.
        let params = stride(from: i + 5, to: end, by: 5).map { j in
            let value = f32(v, at: j + 1)
            return EffectParam(id: v[j], value: value.isFinite ? value : 0)
        }
        return EffectBlock(slot: Int(v[i]), model: UInt16(v[i + 1]) | UInt16(v[i + 2]) << 8,
                           bypassed: v[i + 3] != 0, params: params)
    }

    /// 0x3444: `NN cat len name… cnt` then `cnt` effect blocks.
    static func toneDetails(_ v: [UInt8]) -> ToneDetails? {
        guard v.count >= 4, 3 + Int(v[2]) < v.count else { return nil }
        let nameEnd = 3 + Int(v[2])
        var blocks: [EffectBlock] = []
        var i = nameEnd + 1
        for _ in 0 ..< Int(v[nameEnd]) {
            guard let block = effectBlock(v, at: i) else { break }
            blocks.append(block)
            i += block.bytes.count
        }
        return ToneDetails(id: Int(v[0]), name: String(decoding: v[3 ..< nameEnd], as: UTF8.self), blocks: blocks)
    }

    /// 0x3106: frequency f32 | string u8 | offset f32 in half-cents | signal u8.
    static func tunerReading(_ v: [UInt8]) -> TunerReading? {
        guard v.count >= 10 else { return nil }
        let frequency = f32(v, at: 0), cents = f32(v, at: 5) * 2
        guard frequency.isFinite, cents.isFinite else { return nil }
        return TunerReading(frequency: frequency, string: Int(v[4]), cents: min(max(cents, -1000), 1000),
                            hasSignal: v[9] == 1)
    }

    /// 0x3108: note i8 (semitones from A4) | the note's frequency f32 | cents i8 | frequency heard f32 | signal u8.
    static func chromaticReading(_ v: [UInt8]) -> ChromaticReading? {
        guard v.count >= 11 else { return nil }
        let frequency = f32(v, at: 6)
        return ChromaticReading(semitonesFromA4: Int(Int8(bitPattern: v[0])), cents: Int(Int8(bitPattern: v[5])),
                                frequency: frequency.isFinite ? frequency : 0, hasSignal: v[10] == 1)
    }

    static func hex(_ bytes: [UInt8]) -> String {
        bytes.map { String(format: "%02x", $0) }.joined(separator: " ")
    }
}
