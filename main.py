import argparse
import sys
import time

from core.config_manager import ConfigManager
from core.led_controller import LedController
from ui.app_gui import LedCheatApp


def main():
    parser = argparse.ArgumentParser(description="LedCheat Pro - Logiciel multifonction pour LED clavier")
    parser.add_argument("--test", action="store_true", help="Teste immédiatement le clignotement de la LED de Maj")
    parser.add_argument("--tray", action="store_true", help="Démarre directement dans la barre d'état système (mode silencieux)")
    args = parser.parse_args()

    cfg_mgr = ConfigManager()
    target_key = cfg_mgr.get("led", "target_key", "caps_lock")
    method = cfg_mgr.get("led", "method", "auto")
    led_ctrl = LedController(target_key=target_key, method=method)

    if args.test:
        print("[LedCheat] Test de clignotement de la LED...")
        led_ctrl.blink_sync(count=3, on_ms=120, off_ms=120)
        print("[LedCheat] Test terminé avec succès !")
        led_ctrl.close()
        sys.exit(0)

    # Launch GUI
    app = LedCheatApp(config_manager=cfg_mgr, led_controller=led_ctrl)
    if args.tray or cfg_mgr.get("general", "start_minimized", False):
        app.hide_to_tray()
    app.mainloop()


if __name__ == "__main__":
    main()
