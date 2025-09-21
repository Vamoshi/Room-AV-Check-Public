import time
import subprocess
import numpy as np
import sounddevice as sd

SAMPLE_RATE = 48000
NOTE_DURATION = 1.0
BEEP_FREQ = 500
BEEP_MS = 1000
DANTE_WAKE_SECONDS = 5
SILENCE_PEAK = 0.01

NOTES = {
    "C": 261.63,
    "E": 329.63,
    "G": 392.00,
}


def beep(freq=BEEP_FREQ, duration_ms=BEEP_MS):
    subprocess.run(
        ["powershell", "-Command", f"[console]::Beep({freq}, {duration_ms})"],
        check=True,
    )


def detect_dominant_freq(signal: np.ndarray, sr: int) -> float:
    """Estimate dominant frequency using FFT"""
    if signal.size == 0:
        return float("nan")
    fft_vals = np.fft.rfft(signal)
    freqs = np.fft.rfftfreq(len(signal), 1.0 / sr)
    magnitude = np.abs(fft_vals)
    peak_idx = np.argmax(magnitude)
    return freqs[peak_idx]


def check_note(name: str, known_freq: float, sr: int):
    """Play one note and check if mic hears it"""
    print(f"Playing note {name} ({known_freq:.2f} Hz)")
    # Create tone
    tone = np.linspace(0, NOTE_DURATION, int(sr * NOTE_DURATION), endpoint=False)
    tone = (0.5 * np.sin(2 * np.pi * known_freq * tone)).astype(np.float32)
    # Play and record tone
    sd.default.channels = (1, 1)  # type: ignore
    rec = sd.playrec(tone.reshape(-1, 1), samplerate=sr, channels=1, dtype="float32")
    sd.wait()
    recorded = rec.flatten()

    peak = np.max(np.abs(recorded)) if recorded.size else 0.0
    dom_freq = detect_dominant_freq(recorded, sr)

    if peak <= SILENCE_PEAK:
        print(f"{name}: Mic not picking up anything")
        return 0, 0  # detected_flag=0, audio_present=0
    else:
        diff = abs(dom_freq - known_freq)
        if diff < 20:
            print(f"{name}: Detected {dom_freq:.2f} Hz (close to {known_freq:.2f} Hz)")
            return 1, 1  # detected, audio present
        else:
            print(f"{name}: Detected {dom_freq:.2f} Hz, expected {known_freq:.2f} Hz")
            return 0, 1  # not detected, but audio present


def check_once():
    detected = 0
    for note, freq in NOTES.items():
        det_flag, audio_flag = check_note(note, freq, SAMPLE_RATE)
        detected += det_flag
    return detected


def detect_ambient(sr: int, duration: float = 1.0) -> bool:
    """Record briefly with no playback to see if ambient sound is present"""
    print("Listening for ambient sound...")
    sd.default.channels = (1, 1)  # type: ignore
    rec = sd.rec(int(sr * duration), samplerate=sr, channels=1, dtype="float32")
    sd.wait()
    recorded = rec.flatten()
    peak = np.max(np.abs(recorded)) if recorded.size else 0.0
    print(f"Ambient peak level: {peak:.4f}")
    return peak > SILENCE_PEAK


def check_speaker_mic():
    total_detected = 0
    round = 0

    # Try up to 3 times (max 9 notes)
    for round in range(3):
        print(f"=== Round {round + 1} ===")
        notes_detected = check_once()
        total_detected += notes_detected

        if notes_detected == 3 and total_detected >= 6:
            break

    if 6 <= total_detected <= 9:
        return f"Result: {total_detected}/{(round + 1) * 3} notes detected: all good"

    if total_detected == 0:
        # No notes at all - distinguish ambient vs. silence
        ambient = detect_ambient(SAMPLE_RATE, duration=1.0)
        if ambient:
            return "Result: No notes detected but ambient sound present - speaker not working, mic most probably working"
        else:
            return "Result: No notes detected and no ambient sound - mic not working, speaker might not be working"

    # Between 1 and 5 total detected
    return "Result: Less than 6 notes detected - might be something wrong"


def get_mic(devices):
    # Show default mic in use
    mic_input = sd.default.device[0]
    if mic_input in (None, -1):
        raise RuntimeError(
            "ERROR: Input invalid. Please set another input device index."
        )
    mic_info = devices[mic_input]
    print(f"Using microphone: index {mic_input} - {mic_info['name']}")  # type: ignore


def get_speaker(devices):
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


if __name__ == "__main__":
    # List all devices
    devices = get_devices()

    get_mic(devices)
    get_speaker(devices)

    print("Beeping then waiting 5 sec to wake up Dante")
    beep()
    time.sleep(DANTE_WAKE_SECONDS)

    # Run the test
    result = check_speaker_mic()
    print(result)
