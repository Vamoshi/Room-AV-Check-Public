# Speaker & Microphone Check

This tool plays a set of tones through a configured **output device (speaker)** and records the result through a configured **input device (microphone)**.  
It then analyzes the recording to confirm that the tones are detected at the correct frequencies — helping verify that both the speaker and microphone are functioning properly.

---

## ✨ Features

- Plays configurable test tones (C, E, G by default).
- Records through a chosen input device.
- Detects dominant frequencies using FFT.
- Checks for silence, mismatched tones, or ambient noise.
- JSON-based configuration for device indices, thresholds, and timing.
- Bundles into a single `.exe` for easy deployment.

---

## ⚙️ Requirements

- Python **3.9+**
- [NumPy](https://numpy.org/)
- [sounddevice](https://python-sounddevice.readthedocs.io/)
- [PyInstaller](https://pyinstaller.org/)

Install dependencies:

```bash
pip install numpy sounddevice pyinstaller
```

---

## 🔧 Configuration

All runtime parameters are stored in `audio_config.json`.

Example:

```json
{
  "sample_rate": 48000,
  "note_duration_sec": 1.0,
  "beep_freq_hz": 500,
  "beep_duration_ms": 1000,
  "dante_wake_seconds": 5,
  "silence_peak_threshold": 0.01,

  "notes_hz": {
    "C": 261.63,
    "E": 329.63,
    "G": 392.0
  },

  "freq_tolerance_hz": 20,
  "rounds": 3,
  "ambient_listen_duration_sec": 1.0,

  "input_device_index": 1,
  "output_device_index": 3
}
```

### 🖥 Choosing Devices

1. Run the script once with:
   ```bash
   python check_speaker_mic.py
   ```
2. Look for the **Available Audio Devices** list.
3. Set `input_device_index` to your microphone (device with `max_input_channels > 0`).
4. Set `output_device_index` to your speaker (device with `max_output_channels > 0`).

---

## ▶️ Running from Python

```bash
python check_speaker_mic.py
```

Sample output:

```
=== Available Audio Devices ===
[0] Microphone (Realtek) - Input Channels: 2, Output Channels: 0
[1] Speakers (Realtek)   - Input Channels: 0, Output Channels: 2

Using microphone: index 0 - Microphone (Realtek)
Using speaker: index 1 - Speakers (Realtek)

Beeping then waiting 5 to wake up Dante
=== Round 1 ===
Playing note C (261.63 Hz)
C: Detected 261.76 Hz (close to 261.63 Hz)
...
Result: 6/6 notes detected: all good
```

---

## 📦 Building a Standalone EXE

### Step 1: Install PyInstaller

```bash
pip install pyinstaller
```

### Step 2: Build

```bash
pyinstaller --onefile --name speaker_mic_check ^
  --add-data "audio_config.json;." ^
  check_speaker_mic.py
```

- `--onefile` → bundle into a single exe.
- `--name speaker_mic_check` → output exe will be `speaker_mic_check.exe`.
- `--add-data "audio_config.json;."` → include `audio_config.json` inside the bundle.
  > ⚠ On Linux/macOS, use a colon (`:`) instead of a semicolon (`;`).

### Step 3: Run

Your exe will be located in:

```
dist/speaker_mic_check.exe
```

---

## 🛠 Troubleshooting

- **Invalid number of channels [PaErrorCode -9998]**  
  Selected an output device with `0` output channels (e.g., microphone).  
  Set `output_device_index` to a proper speaker or -1 to use default Windows output device.

- **No config found**  
  → Ensure `audio_config.json` is either next to the exe or bundled correctly with `--add-data`.

---
