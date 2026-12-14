# 📻 PocketRadio India

**All-India Live Radio Desktop Tuner for Windows** — built with Python and `pywebview` in a crisp Retro-Comic / Neo-Brutalist UI. Stream hundreds of active Indian **FM, AM, Akashvani (AIR), and Web** radio stations with zero server cost, no API keys, and no browser tab clutter.

![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11-blue?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.10%2B-yellow?style=flat-square)
![Architecture](https://img.shields.io/badge/Cost-Zero%20Server%20%2F%20No%20API%20Key-brightgreen?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-orange?style=flat-square)

---

## ✨ Key Features

- **🇮🇳 All-India Radio Catalog (500+ Active Stations):** Loads live Indian stations from the free public Radio-Browser directory with 12-hour local caching and instant manual refresh.
- **🧭 Smart Band, Frequency, State & Language Filters:** Automatically detects **FM (MHz), AM (kHz), and WEB** bands along with Indian States (Maharashtra, Delhi, Karnataka, Tamil Nadu, etc.) and Languages (Marathi, Hindi, English, Tamil, Telugu, and more).
- **🎛️ Interactive Analog FM Dial & Live Visualizer:** Drag the retro frequency needle to tune stations alongside a responsive HTML5 canvas equalizer that pauses cleanly when idle or minimized.
- **🔴 One-Click Live MP3 Recorder:** Record live MP3/AAC radio streams directly to any folder on your PC (with native **Choose Folder** picker, live file-size monitoring, and a 500 MB safety cap).
- **🔇 Windows Smart Auto-Ducking (`pycaw`):** Automatically lowers radio volume to 10% whenever another app (Zoom, Meet, YouTube, VLC) plays audio, then restores it smoothly once silent.
- **📌 Floating Always-on-Top Mini-Bar & Manual Resize:** Collapse the app into a compact floating desktop bar or resize the main window from edges/corner with automatic DPI scaling and saved dimensions.
- **⏲️ Sleep Timer, Favorites & Custom Streams:** Built-in 15/30/60-minute sleep timer, persistent local Favorites, Custom Stream URL support (with delete), and physical keyboard Media Key support.

---

## 📸 Screenshots

<img width="953" height="538" alt="Screenshot 2026-12-14 193237" src="https://github.com/user-attachments/assets/070755e6-6bdb-481b-9608-42fa26a8f686" />

<img width="624" height="120" alt="image" src="https://github.com/user-attachments/assets/72615702-a250-476b-a90f-1f94d72989ac" />

## 🌐 Live Website (Android & PC Browser — No Install)

Open directly in Chrome, Edge, Brave, or Safari on **Android** or **PC**:

👉 **Live App:** **[https://ninadmhaskar1988.github.io/PocketRadio-India/](https://ninadmhaskar1988.github.io/PocketRadio/)**

- **Android App Experience:** Open the link in **Android Chrome** → tap **⋮ (Menu)** → **Add to Home screen** to launch it like a standalone radio app with lock-screen media controls (`Play / Pause / Next`).
- **Auto-Skip Offline Streams:** Automatically skips dead streams and caches the Indian station catalog locally for 12 hours.


## 🚀 Download Portable Windows App (`.exe`)

No Python installation required:

1. Go to the [**Releases**](https://github.com/ninadmhaskar1988/PocketRadio/releases) page.
2. Download **`PocketRadioIndia.exe`** from the latest release.
3. Place it in any folder and double-click to run (creates a portable `data/` folder right beside the executable).

> **Note:** Because this is an independent, unsigned open-source PyInstaller build, Windows SmartScreen may show a warning on first launch. Click **More info → Run anyway** if you trust the build, or run directly from source below.

---

## 🛠️ Run from Source (Windows)

### Prerequisites
- Windows 10 / 11
- Python 3.10 or higher

### Steps
```bash
# 1. Clone the repository
git clone [https://github.com/ninadmhaskar1988/PocketRadio-India.git](https://github.com/ninadmhaskar1988/PocketRadio-India.git)
cd PocketRadio-India
# 2. Install dependencies
pip install -r requirements.txt

# 3. Launch the app
python main.py



