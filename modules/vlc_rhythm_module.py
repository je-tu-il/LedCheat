import base64
import threading
import time
from typing import Callable, Optional
import requests

from core.led_controller import LedController
from core.audio_meter import AudioPeakDetector


class VlcRhythmModule:
    """Module 3: VLC Music Rhythm Mode.
    Connects to the VLC HTTP Web Server (http://localhost:8080/requests/status.json)
    and synchronizes Caps Lock LED flashes with music beats and audio rhythm.
    """

    def __init__(self, led_ctrl: LedController, config: dict, on_status_cb: Optional[Callable] = None):
        self.led_ctrl = led_ctrl
        self.config = config
        self.on_status_cb = on_status_cb
        
        self._running = False
        self._thread = None
        self._audio_detector = None
        self._session = requests.Session()

    def update_config(self, new_config: dict):
        self.config = new_config
        if self._audio_detector:
            vlc_cfg = self.config.get("vlc_rhythm", {})
            self._audio_detector.threshold = vlc_cfg.get("audio_threshold", 0.35)
            self._audio_detector.cooldown_ms = vlc_cfg.get("cooldown_ms", 250)

    def test_connection(self) -> tuple[bool, str]:
        """Tests connection to VLC Web Server and returns status."""
        vlc_cfg = self.config.get("vlc_rhythm", {})
        host = vlc_cfg.get("host", "127.0.0.1")
        port = vlc_cfg.get("port", 8080)
        password = vlc_cfg.get("password", "vlcremote")
        url = f"http://{host}:{port}/requests/status.json"

        try:
            auth = requests.auth.HTTPBasicAuth("", password)
            resp = self._session.get(url, auth=auth, timeout=2.0)
            if resp.status_code == 200:
                data = resp.json()
                state = data.get("state", "unknown")
                meta = data.get("information", {}).get("category", {}).get("meta", {})
                title = meta.get("title", meta.get("filename", "Aucun titre"))
                return True, f"Connecté à VLC ! État: {state} | Piste: {title}"
            elif resp.status_code == 401:
                return False, "Erreur 401: Mot de passe VLC incorrect !"
            else:
                return False, f"Erreur HTTP VLC {resp.status_code}"
        except requests.exceptions.ConnectionError:
            return False, f"Impossible de joindre VLC sur http://{host}:{port} (VLC est-il ouvert avec le serveur Web activé ?)"
        except Exception as e:
            return False, f"Erreur de connexion VLC: {e}"

    def start(self):
        if self._running:
            return
        self._running = True
        
        vlc_cfg = self.config.get("vlc_rhythm", {})
        threshold = vlc_cfg.get("audio_threshold", 0.35)
        cooldown = vlc_cfg.get("cooldown_ms", 250)
        self._audio_detector = AudioPeakDetector(target_process="vlc.exe", threshold=threshold, cooldown_ms=cooldown)
        
        self._thread = threading.Thread(target=self._rhythm_loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=1.0)
            self._thread = None

    def _rhythm_loop(self):
        last_vlc_poll = 0.0
        vlc_state = "stopped"
        current_title = ""
        current_time_sec = 0

        while self._running:
            now = time.time()
            vlc_cfg = self.config.get("vlc_rhythm", {})
            host = vlc_cfg.get("host", "127.0.0.1")
            port = vlc_cfg.get("port", 8080)
            password = vlc_cfg.get("password", "vlcremote")
            flash_ms = vlc_cfg.get("flash_duration_ms", 60)

            # 1. Poll VLC HTTP Web Server periodically (every 1.5 seconds)
            if now - last_vlc_poll > 1.5:
                last_vlc_poll = now
                try:
                    url = f"http://{host}:{port}/requests/status.json"
                    auth = requests.auth.HTTPBasicAuth("", password)
                    resp = self._session.get(url, auth=auth, timeout=1.0)
                    if resp.status_code == 200:
                        data = resp.json()
                        vlc_state = data.get("state", "stopped")
                        current_time_sec = data.get("time", 0)
                        meta = data.get("information", {}).get("category", {}).get("meta", {})
                        current_title = meta.get("title", meta.get("filename", "Piste en cours"))
                    else:
                        vlc_state = "offline"
                except Exception:
                    vlc_state = "offline"

            # 2. If VLC is playing, track audio peaks / beats
            current_peak = 0.0
            beat_triggered = False

            if self._audio_detector:
                current_peak = self._audio_detector.get_peak()
                # If VLC is playing or even if VLC web is offline but audio is playing
                if vlc_state == "playing" or (vlc_state == "offline" and current_peak > 0.1):
                    if self._audio_detector.check_beat():
                        beat_triggered = True
                        self.led_ctrl.pulse_beat(flash_ms=flash_ms)

            # 3. Report telemetry back to UI
            if self.on_status_cb:
                self.on_status_cb({
                    "vlc_state": vlc_state,
                    "title": current_title,
                    "time_sec": current_time_sec,
                    "peak": current_peak,
                    "beat": beat_triggered
                })

            # Small sleep to yield CPU (~30-60 Hz loop for responsive rhythm)
            time.sleep(0.02)
