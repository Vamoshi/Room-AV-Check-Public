import numpy as np
import sounddevice as sd
from scipy.fft import fft, fftfreq
import time


def generate_beep(duration=1, freq=800, sample_rate=44100):
    """Generate a short beep to wake up speakers."""
    t = np.linspace(0, duration, int(sample_rate * duration))
    return 0.3 * np.sin(2 * np.pi * freq * t)


def generate_sine_wave(duration=3, freq=1000, sample_rate=44100):
    """Generate a test sine wave."""
    t = np.linspace(0, duration, int(sample_rate * duration))
    return 0.5 * np.sin(2 * np.pi * freq * t)


def play_and_record(audio, sample_rate=44100):
    """Play audio and record simultaneously."""
    recording = sd.playrec(audio, samplerate=sample_rate, channels=1)
    sd.wait()
    return recording.flatten()


def analyze_recording(recording, test_freq=1000, sample_rate=44100):
    """Check if test frequency is present in recording."""
    if len(recording) == 0:
        return False, False, 0

    # FFT analysis
    fft_result = fft(recording)
    freqs = fftfreq(len(recording), 1 / sample_rate)
    magnitude = np.abs(fft_result[: len(recording) // 2])  # type: ignore
    positive_freqs = freqs[: len(recording) // 2]

    # Find amplitude at test frequency
    test_idx = np.argmin(np.abs(positive_freqs - test_freq))
    test_amplitude = magnitude[test_idx]

    # Calculate noise floor (excluding area around test frequency)
    mask = np.abs(positive_freqs - test_freq) > 100
    noise_floor = np.mean(magnitude[mask]) if np.any(mask) else np.mean(magnitude) * 0.1

    # Detection logic
    max_amplitude = np.max(np.abs(recording))
    sine_detected = test_amplitude > max(noise_floor * 3, 0.01)
    noise_detected = max_amplitude > 0.005

    return sine_detected, noise_detected, max_amplitude


def test_audio():
    """Run the complete audio test."""
    print("Starting audio test...")

    # Wake up Dante speakers
    print("Firing beep - Dante takes some time to wake up sometimes")
    beep = generate_beep()
    sd.play(beep, 44100)
    sd.wait()

    print("Waiting 5 seconds to make sure speakers are ready")
    time.sleep(5)

    # Test up to 3 times
    test_tone = generate_sine_wave()

    for attempt in range(3):
        print(f"\nAttempt {attempt + 1}/3...")

        try:
            recording = play_and_record(test_tone)
            sine_detected, noise_detected, amplitude = analyze_recording(recording)

            print(f"  Max amplitude: {amplitude:.4f}")
            print(f"  Sine wave detected: {sine_detected}")
            print(f"  Ambient noise detected: {noise_detected}")

            if sine_detected:
                print("\nSUCCESS: Both mic and speaker working!")
                return "both_working"
            elif noise_detected:
                if attempt == 2:  # Last attempt
                    print("\nPARTIAL: Mic working, speaker may not be working")
                    return "mic_only"
            else:
                if attempt == 2:  # Last attempt
                    print("\nFAILURE: Mic not working (speaker unknown)")
                    return "mic_broken"

            if attempt < 2:
                print("  Retrying...")
                time.sleep(1)

        except Exception as e:
            print(f"  Error: {e}")
            if attempt == 2:
                print("\nERROR: Test failed")
                return "error"

    return "unknown"


if __name__ == "__main__":
    # Install with: pip install sounddevice numpy scipy
    print("Available audio devices:")
    print(sd.query_devices())
    print("\n" + "=" * 40)

    result = test_audio()

    print("\n" + "=" * 40)
    print("FINAL RESULT:", result)
