import json
import os
from typing import Any, Dict

DEFAULT_CONFIG: Dict[str, Any] = {
    "led": {
        "target_key": "caps_lock",  # "caps_lock", "num_lock", "scroll_lock"
        "method": "auto",           # "auto", "pynput", "keyboard", "com", "win32"
        "blink_speed_ms": 120,      # Duration LED is ON
        "blink_pause_ms": 120,      # Duration LED is OFF between blinks in a sequence
        "sequence_pause_ms": 400,   # Pause after completing an answer sequence
        "restore_state": True       # Restore original LED state after sequence
    },
    "ai_cheat": {
        "enabled": True,
        "hotkey": "ctrl+alt+s",
        "api_key": "",
        "model": "gemini-2.5-flash",
        "stealth_mode": True,       # No sounds, silent logging
        "capture_mode": "fullscreen", # "fullscreen" or "active_window"
        "prompt_template": (
            "Analyze this screenshot. It contains a question or exam problem with multiple options/choices. "
            "Identify the question and determine the single correct answer choice. "
            "Respond in strictly the following format:\n"
            "ANSWER: <digit>\n"
            "EXPLANATION: <short 1-line reason>\n\n"
            "Rules for <digit>:\n"
            "1 = Option A / 1st option\n"
            "2 = Option B / 2nd option\n"
            "3 = Option C / 3rd option\n"
            "4 = Option D / 4th option\n"
            "5 = Option E / 5th option\n"
            "0 = Not a multiple choice question or unable to determine."
        )
    },
    "app_monitor": {
        "enabled": False,
        "target_process": "Discord.exe",
        "detection_mode": "title_or_flash", # "title_change", "flash_window", "title_or_flash"
        "poll_interval_ms": 800,
        "blink_count": 2,
        "blink_speed_ms": 100
    },
    "vlc_rhythm": {
        "enabled": False,
        "host": "127.0.0.1",
        "port": 8080,
        "password": "vlcremote",
        "use_audio_peak": True,      # High-performance WASAPI audio beat tracking
        "audio_threshold": 0.35,     # Peak volume to trigger beat
        "cooldown_ms": 250,          # Minimum time between beat flashes
        "flash_duration_ms": 60      # Quick flash for rhythm
    },
    "web_zone": {
        "enabled": False,
        "zone_rect": None,           # [x, y, width, height]
        "check_interval_sec": 2.0,
        "diff_threshold_pct": 2.0,   # Percentage change to trigger alert
        "blink_count": 3,
        "url_mode": False,
        "target_url": ""
    },
    "general": {
        "theme": "dark",
        "start_minimized": False,
        "minimize_to_tray": True
    }
}

class ConfigManager:
    """Manages persistent JSON configuration for LedCheat."""
    
    def __init__(self, filepath: str = "config.json"):
        self.filepath = filepath
        self.config = self._load_config()

    def _load_config(self) -> Dict[str, Any]:
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                    # Merge with defaults
                    merged = DEFAULT_CONFIG.copy()
                    for section, values in saved.items():
                        if section in merged and isinstance(values, dict):
                            merged[section].update(values)
                        else:
                            merged[section] = values
                    return merged
            except Exception as e:
                print(f"[ConfigManager] Error reading config: {e}. Using defaults.")
        return DEFAULT_CONFIG.copy()

    def save_config(self) -> bool:
        try:
            with open(self.filepath, "w", encoding="utf-8") as f:
                json.dump(self.config, f, indent=4, ensure_ascii=False)
            return True
        except Exception as e:
            print(f"[ConfigManager] Error saving config: {e}")
            return False

    def get(self, section: str, key: str, default: Any = None) -> Any:
        return self.config.get(section, {}).get(key, default)

    def set(self, section: str, key: str, value: Any) -> None:
        if section not in self.config:
            self.config[section] = {}
        self.config[section][key] = value
        self.save_config()
