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


def check_once():
    detected = 0
    for note, freq in NOTES.items():
        det_flag = check_note(note, freq)
        detected += det_flag
    return detected


def detect_dominant_freq(signal: np.ndarray) -> float:
    """Estimate dominant frequency using FFT"""
    if signal.size == 0:
        return float("nan")
    fft_vals = np.fft.rfft(signal)
    freqs = np.fft.rfftfreq(len(signal), 1.0 / SAMPLE_RATE)
    magnitude = np.abs(fft_vals)
    peak_idx = np.argmax(magnitude)
    return freqs[peak_idx]


def detect_fundamental(signal: np.ndarray) -> float:
    """
    Robust fundamental detector:
    - Hann window + zero pad for resolution
    - Quadratic (parabolic) peak interpolation
    - Harmonic Product Spectrum (HPS) to bias toward the fundamental
    - Final sanity check to map 2x/3x peaks back down if needed
    """
    x = np.asarray(signal, dtype=float)
    if x.size == 0:
        return float("nan")

    # Window & zero-pad (gives finer bin spacing; >= 4096 works well for ~200–500 Hz)
    n = len(x)
    nfft = 1 << (max(12, int(np.ceil(np.log2(n)))))  # at least 4096
    w = np.hanning(n)
    xw = x * w
    X = np.fft.rfft(xw, n=nfft)
    mag = np.abs(X)

    # Remove DC & super-low bins (HPFs/AEC can distort DC/very low freq)
    mag[0:2] = 0.0

    # -------- Harmonic Product Spectrum (orders 2..4) --------
    # Downsample-and-multiply trick emphasizes fundamentals over harmonics.
    hps = mag.copy()
    max_order = 4
    for k in range(2, max_order + 1):
        ds = mag[::k]
        hps[: ds.size] *= ds

    # Peak bin from HPS
    k0 = int(np.argmax(hps))
    # Guard for edges
    if k0 <= 0 or k0 >= len(hps) - 1:
        f_peak = (k0 * SAMPLE_RATE) / nfft
        return f_peak

    # -------- Quadratic interpolation around peak (for sub-bin estimate) --------
    # parabolic interpolation: p = 0.5*(a-c)/(a-2b+c)
    a, b, c = hps[k0 - 1], hps[k0], hps[k0 + 1]
    denom = a - 2 * b + c
    delta = 0.5 * (a - c) / denom if abs(denom) > 1e-12 else 0.0
    k_refined = k0 + delta
    f_peak = (k_refined * SAMPLE_RATE) / nfft

    # -------- Map obvious harmonics back to base --------
    # If the fundamental is attenuated, we might still land on 2f or 3f.
    # Check if dividing by 2 or 3 lands near a strong local maximum cluster.
    for div in (3, 2):
        f_cand = f_peak / div
        k_cand = int(round(f_cand * nfft / SAMPLE_RATE))
        if 2 <= k_cand < len(mag) - 2:
            # ratio of energy around candidate fundamental vs current peak
            nb = 2  # ±2 bins neighborhood sum
            cand_energy = np.sum(mag[k_cand - nb : k_cand + nb + 1])
            peak_energy = np.sum(mag[int(k0) - nb : int(k0) + nb + 1])
            # if candidate + its harmonics collectively look good, accept it
            harm_ok = True
            for h in range(2, 4):  # check 2nd and 3rd harmonic presence
                kh = int(round(h * k_cand))
                if kh < len(mag):
                    cand_energy += 0.5 * mag[kh]  # weight harmonics
                else:
                    harm_ok = False
                    break
            if harm_ok and cand_energy > 0.7 * peak_energy:
                f_peak = f_cand
                break

    return float(f_peak)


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
    fundamental = detect_fundamental(recorded)

    if peak <= SILENCE_PEAK:
        print(f"{name}: Mic not picking up anything")
        return 0
    else:
        dom_freq_diff = abs(dom_freq - known_freq)
        fundamental_diff = abs(fundamental - known_freq)
        if dom_freq_diff < FREQ_TOLERANCE:
            print(
                f"{name}: Detected Dominant {dom_freq:.2f} Hz (close to {known_freq:.2f} Hz)"
            )
            return 1
        elif fundamental_diff < FREQ_TOLERANCE:
            print(
                f"{name}: Detected Fundamental {fundamental:.2f} Hz (close to {known_freq:.2f} Hz)"
            )
            return 1
        else:
            print(f"{name}: Detected {dom_freq:.2f} Hz, expected {known_freq:.2f} Hz")
            return 0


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

    input("Press Enter to exit...")
