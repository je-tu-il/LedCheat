import time
from typing import Optional

try:
    from pycaw.pycaw import AudioUtilities, IAudioMeterInformation
    import comtypes
    PYCAW_AVAILABLE = True
except Exception:
    PYCAW_AVAILABLE = False


class AudioPeakDetector:
    """Detects audio amplitude peaks and rhythm beats via Windows Core Audio (pycaw)."""

    def __init__(self, target_process: str = "vlc.exe", threshold: float = 0.35, cooldown_ms: int = 250):
        self.target_process = target_process.lower()
        self.threshold = threshold
        self.cooldown_ms = cooldown_ms
        self.last_beat_time = 0.0
        self.is_initialized = False
        self._init_com()

    def _init_com(self):
        if not PYCAW_AVAILABLE:
            return
        try:
            comtypes.CoInitialize()
            self.is_initialized = True
        except Exception:
            pass

    def get_peak(self) -> float:
        """Returns the current peak audio level (0.0 to 1.0) for the target process or system."""
        if not PYCAW_AVAILABLE:
            return 0.0

        try:
            sessions = AudioUtilities.GetAllSessions()
            # 1. First look for matching process (e.g. vlc.exe)
            for session in sessions:
                if session.Process and session.Process.name().lower() == self.target_process:
                    meter = session._ctl.QueryInterface(IAudioMeterInformation)
                    return float(meter.GetPeakValue())
            
            # 2. If target process not found or not producing sound, check master or active sessions
            max_peak = 0.0
            for session in sessions:
                try:
                    meter = session._ctl.QueryInterface(IAudioMeterInformation)
                    val = float(meter.GetPeakValue())
                    if val > max_peak:
                        max_peak = val
                except Exception:
                    pass
            return max_peak
        except Exception:
            return 0.0

    def check_beat(self) -> bool:
        """Checks if a rhythm beat occurred based on amplitude threshold and cooldown."""
        current_time = time.time() * 1000.0  # in ms
        if current_time - self.last_beat_time < self.cooldown_ms:
            return False

        peak = self.get_peak()
        if peak >= self.threshold:
            self.last_beat_time = current_time
            return True
        return False
