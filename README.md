# Respawn Timer

A NiceGUI-based timer app for tracking in-game respawn intervals. Comes in two versions:

- **Full version** (`app.py`) — SQLite-backed with database management, interval recording, and spawn-location mappings
- **Portable version** (`app_portable.py`) — JSON-backed, no database, simplified UI with just timers and settings

## Requirements

- Python 3.11+

## Setup

1. Clone the repo:
   ```
   git clone https://github.com/michaldziurda/resp_timer.git
   cd resp_timer
   ```

2. Create a virtual environment (optional but recommended):
   ```
   python -m venv venv
   venv\Scripts\activate
   ```

3. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

## Running

### Full version (browser)
```
python app.py
```
Opens at `http://localhost:3000`.

### Full version (desktop window)
```
python app.py --desktop
```

### Portable version (browser)
```
python app_portable.py
```
Opens at `http://localhost:3001`.

### Portable version (desktop window)
```
python app_portable.py --desktop
```

## Building an EXE

NiceGUI has built-in support for packaging apps as standalone executables using PyInstaller.

1. Install PyInstaller:
   ```
   pip install pyinstaller
   ```

2. Build the full version:
   ```
   nicegui-pack --name "RespawnTimer" --onefile app.py
   ```

3. Or build the portable version:
   ```
   nicegui-pack --name "RespawnTimerPortable" --onefile app_portable.py
   ```

4. The EXE will be in the `dist/` folder.

### Notes on EXE builds

- The `--onefile` flag bundles everything into a single `.exe`. Omit it to get a folder-based build instead (faster startup).
- The full version stores its database (`resp_timer.db`) next to the executable at runtime.
- The portable version stores its state (`portable_state.json`) next to the executable at runtime.
- The full version will also need `defaults.yaml` available next to the executable for initial seed data. Copy it manually to the `dist/` folder, or include it via `--add-data`:
  ```
  nicegui-pack --name "RespawnTimer" --onefile --add-data "defaults.yaml;." app.py
  ```
