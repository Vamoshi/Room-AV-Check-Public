import json
import time
import subprocess
import numpy as np
import sounddevice as sd

# Load config file
with open("audio_config.json", "r") as f:
    cfg = json.load(f)

SAMPLE_RATE = cfg["sample_rate"]
NOTE_DURATION = cfg["note_duration_sec"]
BEEP_FREQ = cfg["beep_freq_hz"]
BEEP_MS = cfg["beep_duration_ms"]
DANTE_WAKE_SECONDS = cfg["dante_wake_seconds"]
SILENCE_PEAK = cfg["silence_peak_threshold"]

NOTES = cfg["notes_hz"]

FREQ_TOLERANCE = cfg["freq_tolerance_hz"]
ROUNDS = cfg["rounds"]
AMBIENT_DURATION = cfg["ambient_listen_duration_sec"]

INPUT_DEVICE_INDEX = (
    cfg["input_device_index"] if cfg["input_device_index"] is not None else -1
)
OUTPUT_DEVICE_INDEX = (
    cfg["output_device_index"] if cfg["output_device_index"] is not None else -1
)


def beep(freq=BEEP_FREQ, duration_ms=BEEP_MS):
    subprocess.run(
        ["powershell", "-Command", f"[console]::Beep({freq}, {duration_ms})"],
        check=True,
    )


def detect_dominant_freq(signal: np.ndarray) -> float:
    """Estimate dominant frequency using FFT"""
    if signal.size == 0:
        return float("nan")
    fft_vals = np.fft.rfft(signal)
    freqs = np.fft.rfftfreq(len(signal), 1.0 / SAMPLE_RATE)
    magnitude = np.abs(fft_vals)
    peak_idx = np.argmax(magnitude)
    return freqs[peak_idx]


def check_note(name: str, known_freq: float):
    """Play one note and check if mic hears it"""
    print(f"Playing note {name} ({known_freq:.2f} Hz)")
    # Create tone
    tone = np.linspace(
        0, NOTE_DURATION, int(SAMPLE_RATE * NOTE_DURATION), endpoint=False
    )
    tone = (0.5 * np.sin(2 * np.pi * known_freq * tone)).astype(np.float32)
    # Play and record tone
    rec = sd.playrec(
        tone.reshape(-1, 1), samplerate=SAMPLE_RATE, channels=1, dtype="float32"
    )
    sd.wait()
    recorded = rec.flatten()

    peak = np.max(np.abs(recorded)) if recorded.size else 0.0
    dom_freq = detect_dominant_freq(recorded)

    if peak <= SILENCE_PEAK:
        print(f"{name}: Mic not picking up anything")
        return 0
    else:
        diff = abs(dom_freq - known_freq)
        if diff < FREQ_TOLERANCE:
            print(f"{name}: Detected {dom_freq:.2f} Hz (close to {known_freq:.2f} Hz)")
            return 1
        else:
            print(f"{name}: Detected {dom_freq:.2f} Hz, expected {known_freq:.2f} Hz")
            return 0


def check_once():
    detected = 0
    for note, freq in NOTES.items():
        det_flag = check_note(note, freq)
        detected += det_flag
    return detected


def detect_ambient() -> bool:
    """Record briefly with no playback to see if ambient sound is present"""
    print("Listening for ambient sound...")
    rec = sd.rec(
        int(SAMPLE_RATE * AMBIENT_DURATION),
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="float32",
    )
    sd.wait()
    recorded = rec.flatten()
    peak = np.max(np.abs(recorded)) if recorded.size else 0.0
    print(f"Ambient peak level: {peak:.4f}")
    return peak > SILENCE_PEAK


def check_speaker_mic():
    total_detected = 0
    round = 0

    # Try up to 3 times (max 9 notes)
    for round in range(ROUNDS):
        print(f"=== Round {round + 1} ===")
        notes_detected = check_once()
        total_detected += notes_detected

        # if all notes detected in ROUNDS - 1 rounds, we can skip the last round
        if notes_detected == len(NOTES.keys()) and total_detected >= len(
            NOTES.keys()
        ) * (ROUNDS - 1):
            break

    if total_detected >= len(NOTES.keys()) * (ROUNDS - 1):
        return f"Result: {total_detected}/{(round + 1) * len(NOTES.keys())} notes detected: all good"

    if total_detected == 0:
        # No notes at all - distinguish ambient vs. silence
        ambient = detect_ambient()
        if ambient:
            return "Result: No notes detected but ambient sound present - speaker not working, mic most probably working"
        else:
            return "Result: No notes detected and no ambient sound - mic not working, speaker might not be working"

    # Between 1 and 5 total detected
    return "Result: Less than 6 notes detected - might be something wrong"


def show_mic_used(devices):
    # Show default mic in use
    mic_input = sd.default.device[0]
    if mic_input in (None, -1):
        raise RuntimeError(
            "ERROR: Input invalid. Please set another input device index."
        )
    mic_info = devices[mic_input]
    print(f"Using microphone: index {mic_input} - {mic_info['name']}")  # type: ignore


def show_speaker_used(devices):
    # Show default speaker in use
    speaker_output = sd.default.device[1]
    if speaker_output in (None, -1):
        raise RuntimeError(
            "ERROR: Output invalid. Please set another output device index."
        )
    speaker_info = devices[speaker_output]
    print(f"Using speaker: index {speaker_output} - {speaker_info['name']}")  # type: ignore


def get_devices():
    print("=== Available Audio Devices ===")
    devices = sd.query_devices()
    for idx, device in enumerate(devices):
        print(
            f"[{idx}] {device['name']} - Input Channels: {device['max_input_channels']}, Output Channels: {device['max_output_channels']}"  # type: ignore
        )
    return devices


def init():
    if sd.default.device is None:
        return "ERROR: No default audio device. Please set input_device_index and output_device_index in audio_config.json"

    sd.default.device = (  # type: ignore
        INPUT_DEVICE_INDEX if INPUT_DEVICE_INDEX >= 0 else sd.default.device[0],
        OUTPUT_DEVICE_INDEX if OUTPUT_DEVICE_INDEX >= 0 else sd.default.device[1],
    )


if __name__ == "__main__":
    try:
        if init():
            print(init())
            exit(1)

            # List all devices
            devices = get_devices()

            show_mic_used(devices)
            show_speaker_used(devices)

            print(f"Beeping then waiting {DANTE_WAKE_SECONDS} to wake up Dante")
            beep()
            time.sleep(DANTE_WAKE_SECONDS)

            # Run the test
            result = check_speaker_mic()
            print(result)

    except Exception as e:
        print(f"ERROR: {e}")
        exit(1)
