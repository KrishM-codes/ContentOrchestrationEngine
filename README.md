# YTAutomation — Text-to-Video Pipeline for Stoic Shorts

## What You Have

A **production-grade, fully autonomous** system that transforms Stoic philosophy topics into 30-second YouTube Shorts. The pipeline consists of 5 modular "engines" orchestrated by a single CLI.

### Project Structure
```
YTAutomation/
├── config.py                  # Central settings (URLs, paths, video specs)
├── database.py                # SQLAlchemy models + pipeline state machine
├── prompts.py                 # All Gemini prompt templates
├── main.py                    # CLI orchestrator
├── requirements.txt           # All dependencies
└── engines/
    ├── browser.py             # Shared Selenium helpers (Firefox removal, stealth)
    ├── brain.py               # Topic + script generation (Gemini)
    ├── voice.py               # TTS with cinematic effects (Kokoro)
    ├── eyes.py                # Image generation + download (Gemini)
    └── hands.py               # Video assembly with 6 visual effects (moviepy)
```

---

## Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

Key packages:
- `selenium` + `undetected-chromedriver` – robust browser automation
- `kokoro-onnx` – local TTS with deep voice
- `moviepy` – video assembly
- `sqlalchemy` – state management
- `rich` – pretty CLI output

### 2. Configure Chrome Profile

Edit [config.py](config.py):
```python
CHROME_PROFILE_DIR = r"D:\SeleniumChromeProfile"  # already set
```

**Critical:** Make sure this directory exists and:
- Contains a valid Chrome profile (created by opening Chrome normally once)
- **Chrome browser is fully closed** when running the pipeline (no lock conflicts)
- Is not in use by another Chrome instance

### 3. Configure Gemini URLs

In [config.py](config.py), update these:
```python
SCRIPT_CHAT_URL = "https://gemini.google.com/app/054f459a17b2717e"  # for topic + script
IMAGE_CHAT_URL  = "https://gemini.google.com/app/db10daa68a9c790e"  # for images
```

Get these URLs by:
1. Open Gemini in Chrome (logged into your account)
2. Create two **separate chat threads** — one for scripts, one for images
3. Copy the full URL from each tab (e.g., `https://gemini.google.com/app/XXXXX`)
4. Paste into config.py

### 4. Run the Pipeline

```bash
# Generate a new video from topic → MP4
python main.py

# View all projects and their statuses
python main.py --status

# Force a new project (ignore any pending ones)
python main.py --new
```

---

## How It Works

### The 5 Engines

#### **1. Brain (Topic + Script Generation)**
- Connects to your Gemini chat URL (script)
- **Step A:** Asks Gemini to suggest 1 trending Stoic topic (aware of last 5 titles)
- **Step B:** Asks Gemini to write a JSON script with:
  - `quote`: The main Stoic quote
  - `elaboration`: 3-4 sentences (~30s narration)
  - `image_prompts`: 3 distinct vertical (9:16) image descriptions
  - `title`: A catchy YouTube title with emoji
- **Output:** Database entry with status `SCRIPT`

#### **2. Voice (TTS + Cinematic Audio)**
- Uses local **Kokoro ONNX model** (no cloud dependency)
- Generates voiceover from: `"{quote}\n\n{elaboration}"`
- Applies **"tape-slow" effect**:
  - Speed: `0.9×` (slower)
  - Pitch: `0.9×` (deeper)
  - Combined: `0.81×` = cinematic deep narrator tone
- **Output:** `voiceover.wav` + status `AUDIO`

#### **3. Eyes (Image Generation + Download)**
- Connects to your Gemini chat URL (images)
- For each of 3 image prompts:
  - Sends prompt to Gemini image generator
  - Polls DOM for `<img>` tag
  - Upgrades Google-hosted URLs to high resolution (`=s1920`)
  - Validates file size > 50 KB (rejects thumbnails)
  - Downloads locally
- **Output:** 3 PNG files + status `VISUALS`

#### **4. Hands (Video Assembly + Effects)**
- Uses **moviepy**
- Resizes images to 1080×1920 (vertical, center-cropped)
- Divides audio duration ÷ image count → per-image duration
- Applies **6 layered visual effects**:
  1. **Ken Burns zoom** – randomised per-image (1.0→1.12 scale)
  2. **Drift Pan** – gentle horizontal/vertical camera movement
  3. **Vignette** – radial darkening at frame edges
  4. **Film Grain** – subtle per-frame noise texture
  5. **Breathe Pulsation** – ~0.2 Hz sinusoidal brightness oscillation
  6. **Darken Grade** – 0.78× multiply for white-text contrast
- **Captions:**
  - Burns the quote as on-screen text
  - Center-lowered, serif font (Georgia), white on black shadow
  - Fade in/out (0.6s each)
- **Transitions:** 1.0s crossfade between clips
- **Output:** `short_ID.mp4` (1080×1920, 30 fps, H.264, 8 Mbps)

#### **5. Manager (Orchestrator)**
- CLI entry point (`main.py`)
- Checks database for unfinished projects
- Creates new ones if none pending
- Steps through pipeline: `TOPIC → SCRIPT → AUDIO → VISUALS → RENDER`
- Shows progress via Rich CLI tables

---

## Database Schema

SQLite table: `videos`

| Column | Type | Notes |
|--------|------|-------|
| `id` | INTEGER | Primary key |
| `topic` | STRING | The Stoic topic chosen |
| `title` | STRING | YouTube title |
| `quote` | TEXT | The main Stoic quote |
| `elaboration` | TEXT | 3-4 sentence narration |
| `image_prompts` | TEXT | JSON list of 3 image descriptions |
| `script_json` | TEXT | Full JSON blob from Gemini |
| `audio_path` | STRING | Path to `voiceover.wav` |
| `image_paths` | TEXT | JSON list of local PNG paths |
| `video_path` | STRING | Path to final MP4 |
| `status` | ENUM | One of: `TOPIC`, `SCRIPT`, `AUDIO`, `VISUALS`, `RENDER`, `FAILED` |
| `error_msg` | TEXT | Human-readable error if `FAILED` |
| `created_at` | DATETIME | Project creation timestamp |
| `updated_at` | DATETIME | Last update timestamp |

---

## Filesystem Layout (Auto-Created)

```
YTAutomation/
├── output/
│   └── video_1/
│       ├── voiceover.wav
│       ├── images/
│       │   ├── scene_1.png
│       │   ├── scene_2.png
│       │   └── scene_3.png
│       └── short_1.mp4           ← FINAL OUTPUT
├── assets/
│   └── fonts/                    ← (reserved for custom fonts)
├── temp/
│   └── (temporary files during processing)
├── logs/
│   └── run_20260218_075833.log   ← Each run logs here
└── videos.db                     ← SQLite database
```

---

## Customisation

### Colors & Styling
Edit [config.py](config.py):
```python
CAPTION_FONT       = "Georgia"
CAPTION_FONTSIZE   = 52
CAPTION_COLOR      = "white"
CAPTION_STROKE_CLR = "black"
CAPTION_STROKE_W   = 3
DARKEN_FACTOR      = 0.78        # color-grade multiply
```

### Audio Processing
```python
VOICE_SPEED        = 0.9          # slowdown factor
VOICE_PITCH        = 0.9          # pitch drop factor
```

### Video Specs
```python
VIDEO_WIDTH        = 1080
VIDEO_HEIGHT       = 1920
VIDEO_FPS          = 30
```

### Visual Effects
Edit [engines/hands.py](engines/hands.py) functions:
- `_apply_ken_burns()` – zoom + pan presets
- `_apply_breathe()` – pulsation amplitude & frequency
- `_create_vignette()` – darkness strength
- `_create_grain_frame()` – grain intensity

---

## Troubleshooting

### Chrome Session Crashes
**Symptom:** `SessionNotCreatedException`

**Fix:**
1. Fully close Chrome (all instances)
2. The browser module auto-kills existing processes, but manual close is safer
3. Make sure `CHROME_PROFILE_DIR` is not in use

### Gemini Input Not Found
**Symptom:** `RuntimeError: Could not locate Gemini chat input`

**Cause:** Gemini UI changed or you're not logged in

**Fix:**
1. Open each Gemini URL in Chrome manually
2. Log in
3. Verify text input box is visible
4. Browser selectors may need updating in [engines/browser.py](engines/browser.py)

### Kokoro TTS Not Loading
**Symptom:** `ModuleNotFoundError: kokoro-onnx`

**Fix:**
```bash
pip install kokoro-onnx soundfile scipy
```

### MoviePy Rendering Hangs
**Symptom:** Video rendering stuck at 0%

**Fix:**
1. Some systems need `ffmpeg` installed separately
2. On Windows: `choco install ffmpeg` or download from ffmpeg.org
3. Reduce `VIDEO_FPS` or `bitrate` in [engines/hands.py](engines/hands.py)

### Image Download Fails
**Symptom:** `Timed out waiting for a valid image from Gemini`

**Cause:** Gemini's image generator failed or URL couldn't be extracted

**Fix:**
1. Check Gemini chat is working manually
2. Try increasing `ELEMENT_WAIT` and image polling timeout in [config.py](config.py)
3. Check network connectivity

---

## Advanced Usage

### Resume Interrupted Pipeline
```bash
# If a project failed mid-way, view its status
python main.py --status

# It will automatically resume from that stage on next run
python main.py
```

### Inspect Database
```bash
python -c "
from database import get_session, Video
s = get_session()
video = s.query(Video).first()
print(f'Project {video.id}: {video.title}')
print(f'Status: {video.status.value}')
print(f'Quote: {video.quote}')
s.close()
"
```

### Change Gemini URLs Mid-Run
Edit `config.py`, save. Existing projects won't be affected; new ones will use the new URLs.

---

## Architecture & Design Philosophy

### Why 5 Engines?
- **Modularity** – each engine is independent, testable, and reusable
- **State Machine** – database tracks progress; no data loss on crash
- **Lazy Loading** – Kokoro model only loads when needed
- **Graceful Fallback** – undetected-chromedriver → standard Selenium

### Why Selenium Instead of APIs?
- **No authentication** – Gemini web interface doesn't require API keys
- **No rate limits** – use at your own pace
- **Automation** – exact same UX as manual use
- **Persistent profiles** – Chrome remembers login sessions

### Why Local TTS (Kokoro)?
- **Privacy** – no audio sent to cloud
- **Speed** – no network latency
- **Reliability** – offline operation
- **Quality** – deep voice model tuned for cinematic tone

### Why SQLite?
- **Simplicity** – single file, no server
- **Durability** – ACID transactions
- **Inspectability** – standard SQL queries
- **Portability** – entire DB is one `.db` file

---

## What's Next?

1. **Run your first pipeline:**
   ```bash
   python main.py
   ```
   Sit back — the entire process is fully autonomous!

2. **Watch the output:**
   ```
   output/video_1/short_1.mp4
   ```

3. **Customise effects** for your brand in [engines/hands.py](engines/hands.py)

4. **Batch runs** – modify `main.py` to loop and auto-generate multiple videos

5. **Advanced:** Integrate with YouTube API for auto-upload (outside this scope)

---

## File-by-File Guide

| File | Purpose | Key Classes/Functions |
|------|---------|----------------------|
| [config.py](config.py) | Central settings | All global constants |
| [database.py](database.py) | State management | `Video` model, `Status` enum, session helpers |
| [prompts.py](prompts.py) | Gemini prompts | `TOPIC_SYSTEM`, `SCRIPT_SYSTEM`, `IMAGE_PROMPT_TEMPLATE` |
| [main.py](main.py) | Orchestrator | `main()`, `_run_pipeline()`, CLI args |
| [engines/browser.py](engines/browser.py) | Browser automation | `create_driver()`, `send_message()`, `poll_response()` |
| [engines/brain.py](engines/brain.py) | Topic + script | `BrainEngine` class |
| [engines/voice.py](engines/voice.py) | TTS + effects | `VoiceEngine.synthesize()`, `_tape_slow()` |
| [engines/eyes.py](engines/eyes.py) | Image generation | `EyesEngine.generate_images()` |
| [engines/hands.py](engines/hands.py) | Video assembly | `HandsEngine.assemble()`, 6 effect functions |

---

## License & Credits

Built from scratch for autonomous Stoic Shorts generation.  
Uses Selenium, moviepy, Kokoro ONNX, and SQLAlchemy.

---

*Generated: February 18, 2026*
