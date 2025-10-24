## Requirements

Install the required Python packages:

```bash
pip install numpy sounddevice
```

Or install everything at once using the provided requirements file:

```bash
pip install -r requirements.txt
```

---

## How to Run

1. Make sure you have **Python 3.8+** installed.
2. Place `check_speaker_mic.py` and `audio_config.json` in the same directory.
3. Run the script:

```bash
python check_speaker_mic.py
```

The script will:

- List all audio input/output devices
- Play test tones
- Record and analyze microphone input
- Display the test result in the terminal

---

## Compile to EXE (Windows)

To create a standalone executable:

```bash
pyinstaller --onefile --name speaker_mic_check ^
  --add-data "audio_config.json;." ^
  check_speaker_mic.py
```

After building, the `.exe` file will appear in the **`dist/`** folder. Ensure there is an audio_config.json in the same directory as the `.exe` file

---

## Notes

- Only works on Windows
- Edit `audio_config.json` to customize sample rate, tone frequencies, or device indices.
- Negative/null device indices will use laptop defaults.
