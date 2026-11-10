import os
import sys
import threading
import time
from typing import Optional
from PIL import Image, ImageTk
import customtkinter as ctk

from core.config_manager import ConfigManager
from core.led_controller import LedController
from modules.ai_cheat_module import AiCheatModule
from modules.app_monitor_module import AppMonitorModule
from modules.vlc_rhythm_module import VlcRhythmModule
from modules.web_zone_module import WebZoneModule
from ui.snipping_tool import SnippingOverlay
from ui.tray_icon import SystemTrayManager


class LedCheatApp(ctk.CTk):
    """Main Application GUI for LedCheat Pro."""

    def __init__(self, config_manager: ConfigManager, led_controller: LedController):
        super().__init__()

        self.cfg_mgr = config_manager
        self.led_ctrl = led_controller

        # Window Setup
        self.title("LedCheat Pro - Contrôleur Clavier LED Polyvalent")
        self.geometry("980x700")
        self.minsize(880, 620)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        # Initialize Modules
        self.ai_module = AiCheatModule(
            self.led_ctrl,
            self.cfg_mgr.config,
            on_result_cb=self._on_ai_result
        )
        self.app_monitor = AppMonitorModule(
            self.led_ctrl,
            self.cfg_mgr.config,
            on_event_cb=self._on_app_event
        )
        self.vlc_module = VlcRhythmModule(
            self.led_ctrl,
            self.cfg_mgr.config,
            on_status_cb=self._on_vlc_status
        )
        self.web_zone_module = WebZoneModule(
            self.led_ctrl,
            self.cfg_mgr.config,
            on_update_cb=self._on_zone_update
        )

        # System Tray
        self.tray = SystemTrayManager(
            on_show_window=self.restore_window,
            on_exit=self.quit_app,
            on_test_blink=lambda: self.led_ctrl.blink_async(2, 100, 100)
        )
        if self.cfg_mgr.get("general", "minimize_to_tray", True):
            self.tray.start()

        self.protocol("WM_DELETE_WINDOW", self._on_close_button)

        # Build UI Layout
        self._create_sidebar()
        self._create_main_content()

        # Start AI hotkey listener
        if self.cfg_mgr.get("ai_cheat", "enabled", True):
            self.ai_module.start()

        # Start periodic UI updater (caps lock hardware state poll)
        self.after(200, self._update_led_indicator_loop)

    def _create_sidebar(self):
        self.sidebar_frame = ctk.CTkFrame(self, width=220, corner_radius=0)
        self.sidebar_frame.pack(side="left", fill="y", padx=0, pady=0)
        self.sidebar_frame.pack_propagate(False)

        # App Logo & Title
        title_label = ctk.CTkLabel(
            self.sidebar_frame,
            text="⚡ LedCheat Pro",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color="#00e5ff"
        )
        title_label.pack(padx=20, pady=(20, 5))

        subtitle = ctk.CTkLabel(
            self.sidebar_frame,
            text="Contrôle LED & Automatisation",
            font=ctk.CTkFont(size=11),
            text_color="gray60"
        )
        subtitle.pack(padx=20, pady=(0, 15))

        # Live Hardware LED Status Badge
        self.led_badge = ctk.CTkButton(
            self.sidebar_frame,
            text="💡 LED: OFF",
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#2b2b2b",
            hover_color="#3a3a3a",
            corner_radius=12,
            height=30,
            command=self._manual_toggle_led
        )
        self.led_badge.pack(padx=20, pady=(0, 20), fill="x")

        # Navigation Buttons
        self.nav_buttons = {}
        pages = [
            ("ai", "👁️  Assistant IA QCM"),
            ("app", "🔔  Surveillance App"),
            ("vlc", "🎵  Rythme VLC & Son"),
            ("zone", "🌐  Surveillance Zone"),
            ("settings", "⚙️  Paramètres & Test")
        ]

        for page_id, label in pages:
            btn = ctk.CTkButton(
                self.sidebar_frame,
                text=label,
                anchor="w",
                font=ctk.CTkFont(size=13, weight="bold"),
                height=38,
                corner_radius=8,
                fg_color="transparent",
                text_color="gray85",
                hover_color="#1f538d",
                command=lambda pid=page_id: self._select_page(pid)
            )
            btn.pack(padx=12, pady=4, fill="x")
            self.nav_buttons[page_id] = btn

        # Bottom Utilities
        self.sidebar_frame.rowconfigure(9, weight=1)
        spacer = ctk.CTkFrame(self.sidebar_frame, fg_color="transparent")
        spacer.pack(expand=True, fill="both")

        stealth_switch = ctk.CTkSwitch(
            self.sidebar_frame,
            text="Mode Furtif",
            font=ctk.CTkFont(size=12),
            command=self._on_stealth_toggled
        )
        stealth_switch.pack(padx=20, pady=(10, 5), anchor="w")
        if self.cfg_mgr.get("ai_cheat", "stealth_mode", True):
            stealth_switch.select()

        minimize_btn = ctk.CTkButton(
            self.sidebar_frame,
            text="📥 Masquer dans Tray",
            font=ctk.CTkFont(size=11),
            height=28,
            fg_color="#252525",
            hover_color="#333333",
            command=self.hide_to_tray
        )
        minimize_btn.pack(padx=20, pady=(5, 15), fill="x")

    def _create_main_content(self):
        self.main_container = ctk.CTkFrame(self, corner_radius=0, fg_color="#1a1a1a")
        self.main_container.pack(side="right", fill="both", expand=True)

        self.pages = {}
        self._build_page_ai()
        self._build_page_app()
        self._build_page_vlc()
        self._build_page_zone()
        self._build_page_settings()

        self._select_page("ai")

    def _select_page(self, page_id: str):
        for pid, frame in self.pages.items():
            frame.pack_forget()
            self.nav_buttons[pid].configure(fg_color="transparent", text_color="gray85")

        self.pages[page_id].pack(fill="both", expand=True, padx=25, pady=25)
        self.nav_buttons[page_id].configure(fg_color="#1f538d", text_color="white")

    # =========================================================================
    # TAB 1: AI CHEAT / ASSISTANT MODE
    # =========================================================================
    def _build_page_ai(self):
        frame = ctk.CTkFrame(self.main_container, fg_color="transparent")
        self.pages["ai"] = frame

        header = ctk.CTkLabel(
            frame,
            text="👁️ Assistant IA Silencieux (QCM & Examen)",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color="#ffffff"
        )
        header.pack(anchor="w", pady=(0, 4))

        sub = ctk.CTkLabel(
            frame,
            text="Capture l'écran silencieusement, détecte la question avec Gemini et clignote la LED selon la réponse.",
            font=ctk.CTkFont(size=12),
            text_color="gray65"
        )
        sub.pack(anchor="w", pady=(0, 15))

        # Settings Card
        settings_card = ctk.CTkFrame(frame, corner_radius=10, fg_color="#242424")
        settings_card.pack(fill="x", pady=(0, 15), padx=0)

        # Row 1: Hotkey + Trigger Button
        r1 = ctk.CTkFrame(settings_card, fg_color="transparent")
        r1.pack(fill="x", padx=15, pady=10)

        ctk.CTkLabel(r1, text="Raccourci Global:", font=ctk.CTkFont(size=13, weight="bold")).pack(side="left")
        
        self.ai_hotkey_entry = ctk.CTkEntry(r1, width=140, placeholder_text="ctrl+alt+s")
        self.ai_hotkey_entry.insert(0, self.cfg_mgr.get("ai_cheat", "hotkey", "ctrl+alt+s"))
        self.ai_hotkey_entry.pack(side="left", padx=(10, 10))

        save_hotkey_btn = ctk.CTkButton(
            r1, text="Enregistrer", width=90,
            command=self._save_ai_hotkey
        )
        save_hotkey_btn.pack(side="left", padx=(0, 15))

        test_ai_btn = ctk.CTkButton(
            r1, text="📸 Analyser l'écran maintenant",
            fg_color="#2e7d32", hover_color="#1b5e20",
            command=self.ai_module.process_screen_query
        )
        test_ai_btn.pack(side="right")

        # Row 2: API Key + Model
        r2 = ctk.CTkFrame(settings_card, fg_color="transparent")
        r2.pack(fill="x", padx=15, pady=(0, 12))

        ctk.CTkLabel(r2, text="Clé API Gemini:", font=ctk.CTkFont(size=13, weight="bold")).pack(side="left")
        self.api_key_entry = ctk.CTkEntry(r2, width=280, placeholder_text="Collez votre clé API Gemini...", show="*")
        self.api_key_entry.insert(0, self.cfg_mgr.get("ai_cheat", "api_key", ""))
        self.api_key_entry.pack(side="left", padx=(10, 10))

        save_api_btn = ctk.CTkButton(r2, text="Sauvegarder Clé", width=110, command=self._save_api_key)
        save_api_btn.pack(side="left")

        self.model_combo = ctk.CTkComboBox(
            r2,
            values=["gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash"],
            width=150,
            command=self._on_model_selected
        )
        self.model_combo.set(self.cfg_mgr.get("ai_cheat", "model", "gemini-2.5-flash"))
        self.model_combo.pack(side="right")
        ctk.CTkLabel(r2, text="Modèle:", font=ctk.CTkFont(size=13)).pack(side="right", padx=(0, 8))

        # Legend Card
        legend_card = ctk.CTkFrame(frame, corner_radius=10, fg_color="#1e293b")
        legend_card.pack(fill="x", pady=(0, 15))

        leg_title = ctk.CTkLabel(
            legend_card,
            text="💡 Code des clignotements de la LED Verr Maj :",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#38bdf8"
        )
        leg_title.pack(anchor="w", padx=15, pady=(8, 4))

        leg_text = (
            "• 1 Clignotement = Réponse 1 (Option A)      • 2 Clignotements = Réponse 2 (Option B)\n"
            "• 3 Clignotements = Réponse 3 (Option C)      • 4 Clignotements = Réponse 4 (Option D)\n"
            "• 5 Clignotements = Réponse 5 (Option E)      • 1 Flash long (400ms) = Indéterminé / Erreur"
        )
        ctk.CTkLabel(
            legend_card,
            text=leg_text,
            font=ctk.CTkFont(size=11),
            text_color="#cbd5e1",
            justify="left"
        ).pack(anchor="w", padx=15, pady=(0, 10))

        # Result Display Area
        res_frame = ctk.CTkFrame(frame, corner_radius=10, fg_color="#242424")
        res_frame.pack(fill="both", expand=True)

        res_header = ctk.CTkLabel(
            res_frame,
            text="📊 Dernier Résultat d'Analyse",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        res_header.pack(anchor="w", padx=15, pady=(12, 5))

        self.ai_status_label = ctk.CTkLabel(
            res_frame,
            text="Prêt. Appuyez sur votre raccourci pour capturer et analyser l'écran.",
            font=ctk.CTkFont(size=12),
            text_color="gray60"
        )
        self.ai_status_label.pack(anchor="w", padx=15, pady=(0, 8))

        # Big answer box
        self.ai_answer_box = ctk.CTkLabel(
            res_frame,
            text="En attente de déclenchement...",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color="#00e5ff",
            fg_color="#181818",
            corner_radius=8,
            height=45
        )
        self.ai_answer_box.pack(fill="x", padx=15, pady=(0, 10))

        self.ai_explanation_label = ctk.CTkLabel(
            res_frame,
            text="",
            font=ctk.CTkFont(size=12),
            text_color="gray75",
            wraplength=650,
            justify="left"
        )
        self.ai_explanation_label.pack(anchor="w", padx=15, pady=(0, 10))

        self.ai_thumb_label = ctk.CTkLabel(res_frame, text="")
        self.ai_thumb_label.pack(padx=15, pady=(0, 10))

    # =========================================================================
    # TAB 2: APP NOTIFICATION MONITOR
    # =========================================================================
    def _build_page_app(self):
        frame = ctk.CTkFrame(self.main_container, fg_color="transparent")
        self.pages["app"] = frame

        header = ctk.CTkLabel(
            frame,
            text="🔔 Surveillance d'Application & Notifications",
            font=ctk.CTkFont(size=20, weight="bold")
        )
        header.pack(anchor="w", pady=(0, 4))

        sub = ctk.CTkLabel(
            frame,
            text="Sélectionnez une application PC (ex: Discord, WhatsApp, Telegram). Dès qu'une notification ou un message arrive, la LED clignote !",
            font=ctk.CTkFont(size=12),
            text_color="gray65"
        )
        sub.pack(anchor="w", pady=(0, 15))

        card = ctk.CTkFrame(frame, corner_radius=10, fg_color="#242424")
        card.pack(fill="x", pady=(0, 15))

        r1 = ctk.CTkFrame(card, fg_color="transparent")
        r1.pack(fill="x", padx=15, pady=12)

        ctk.CTkLabel(r1, text="Application cible :", font=ctk.CTkFont(size=13, weight="bold")).pack(side="left")

        self.app_combo = ctk.CTkComboBox(r1, width=220, values=["Discord.exe", "Telegram.exe", "WhatsApp.exe", "msedge.exe", "brave.exe", "chrome.exe"])
        saved_app = self.cfg_mgr.get("app_monitor", "target_process", "Discord.exe")
        self.app_combo.set(saved_app)
        self.app_combo.pack(side="left", padx=(10, 10))

        refresh_apps_btn = ctk.CTkButton(r1, text="🔄 Rafraîchir", width=95, command=self._refresh_apps_list)
        refresh_apps_btn.pack(side="left", padx=(0, 15))

        self.app_monitor_switch = ctk.CTkSwitch(
            r1,
            text="Activer la surveillance",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_app_monitor_toggle
        )
        self.app_monitor_switch.pack(side="right")

        # Row 2: Blink settings for app
        r2 = ctk.CTkFrame(card, fg_color="transparent")
        r2.pack(fill="x", padx=15, pady=(0, 12))

        ctk.CTkLabel(r2, text="Nombre de clignotements par notif :").pack(side="left")
        self.app_blink_count_slider = ctk.CTkSlider(r2, from_=1, to=5, number_of_steps=4, width=120)
        self.app_blink_count_slider.set(self.cfg_mgr.get("app_monitor", "blink_count", 2))
        self.app_blink_count_slider.pack(side="left", padx=(10, 15))

        test_notif_btn = ctk.CTkButton(
            r2, text="Simuler une notification", width=160,
            command=lambda: self.led_ctrl.blink_async(int(self.app_blink_count_slider.get()), 100, 100)
        )
        test_notif_btn.pack(side="right")

        # Event log
        log_card = ctk.CTkFrame(frame, corner_radius=10, fg_color="#242424")
        log_card.pack(fill="both", expand=True)

        ctk.CTkLabel(log_card, text="📜 Historique des notifications détectées", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=15, pady=(12, 6))

        self.app_log_textbox = ctk.CTkTextbox(log_card, font=ctk.CTkFont(family="Consolas", size=11), fg_color="#181818")
        self.app_log_textbox.pack(fill="both", expand=True, padx=15, pady=(0, 15))
        self.app_log_textbox.insert("end", "[Système] Prêt. Lancez la surveillance pour détecter les notifications.\n")

    # =========================================================================
    # TAB 3: VLC MUSIC RHYTHM
    # =========================================================================
    def _build_page_vlc(self):
        frame = ctk.CTkFrame(self.main_container, fg_color="transparent")
        self.pages["vlc"] = frame

        header = ctk.CTkLabel(
            frame,
            text="🎵 Rythme Musique & Serveur Web VLC",
            font=ctk.CTkFont(size=20, weight="bold")
        )
        header.pack(anchor="w", pady=(0, 4))

        sub = ctk.CTkLabel(
            frame,
            text="Connecte l'app au serveur Web de VLC et fait pulser la LED de Maj en rythme avec les basses et le tempo de la musique !",
            font=ctk.CTkFont(size=12),
            text_color="gray65"
        )
        sub.pack(anchor="w", pady=(0, 15))

        # Connection Config Card
        conn_card = ctk.CTkFrame(frame, corner_radius=10, fg_color="#242424")
        conn_card.pack(fill="x", pady=(0, 15))

        r1 = ctk.CTkFrame(conn_card, fg_color="transparent")
        r1.pack(fill="x", padx=15, pady=12)

        ctk.CTkLabel(r1, text="Hôte:").pack(side="left")
        self.vlc_host_entry = ctk.CTkEntry(r1, width=100)
        self.vlc_host_entry.insert(0, self.cfg_mgr.get("vlc_rhythm", "host", "127.0.0.1"))
        self.vlc_host_entry.pack(side="left", padx=(5, 12))

        ctk.CTkLabel(r1, text="Port:").pack(side="left")
        self.vlc_port_entry = ctk.CTkEntry(r1, width=65)
        self.vlc_port_entry.insert(0, str(self.cfg_mgr.get("vlc_rhythm", "port", 8080)))
        self.vlc_port_entry.pack(side="left", padx=(5, 12))

        ctk.CTkLabel(r1, text="Mot de passe:").pack(side="left")
        self.vlc_pwd_entry = ctk.CTkEntry(r1, width=110, show="*")
        self.vlc_pwd_entry.insert(0, self.cfg_mgr.get("vlc_rhythm", "password", "vlcremote"))
        self.vlc_pwd_entry.pack(side="left", padx=(5, 12))

        test_vlc_btn = ctk.CTkButton(r1, text="🔗 Tester Connexion", width=140, command=self._test_vlc_connection)
        test_vlc_btn.pack(side="left")

        self.vlc_toggle_switch = ctk.CTkSwitch(
            r1,
            text="Activer le Rythme",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_vlc_rhythm_toggle
        )
        self.vlc_toggle_switch.pack(side="right")

        # Telemetry Card
        telem_card = ctk.CTkFrame(frame, corner_radius=10, fg_color="#242424")
        telem_card.pack(fill="x", pady=(0, 15))

        r2 = ctk.CTkFrame(telem_card, fg_color="transparent")
        r2.pack(fill="x", padx=15, pady=(12, 6))

        self.vlc_status_title = ctk.CTkLabel(
            r2,
            text="🎶 Piste : (VLC non connecté)",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#38bdf8"
        )
        self.vlc_status_title.pack(side="left")

        self.vlc_state_badge = ctk.CTkLabel(
            r2,
            text="HORS LIGNE",
            font=ctk.CTkFont(size=11, weight="bold"),
            fg_color="#374151",
            corner_radius=6,
            padx=8, pady=2
        )
        self.vlc_state_badge.pack(side="right")

        # Audio VU-Meter Bar
        r3 = ctk.CTkFrame(telem_card, fg_color="transparent")
        r3.pack(fill="x", padx=15, pady=(6, 12))

        ctk.CTkLabel(r3, text="Vu-mètre crête audio :", font=ctk.CTkFont(size=12)).pack(side="left")
        self.vlc_vu_meter = ctk.CTkProgressBar(r3, height=14)
        self.vlc_vu_meter.set(0.0)
        self.vlc_vu_meter.pack(side="left", fill="x", expand=True, padx=(10, 15))

        self.vlc_beat_indicator = ctk.CTkLabel(
            r3,
            text="⚡ BEAT",
            font=ctk.CTkFont(size=11, weight="bold"),
            fg_color="#333333",
            corner_radius=6,
            padx=8, pady=2
        )
        self.vlc_beat_indicator.pack(side="right")

        # Controls & Sliders
        ctl_card = ctk.CTkFrame(frame, corner_radius=10, fg_color="#242424")
        ctl_card.pack(fill="x", pady=(0, 15))

        r4 = ctk.CTkFrame(ctl_card, fg_color="transparent")
        r4.pack(fill="x", padx=15, pady=12)

        ctk.CTkLabel(r4, text="Sensibilité du Beat (Seuil)").pack(side="left")
        self.vlc_threshold_slider = ctk.CTkSlider(r4, from_=0.10, to=0.85, width=150, command=self._on_vlc_sliders_changed)
        self.vlc_threshold_slider.set(self.cfg_mgr.get("vlc_rhythm", "audio_threshold", 0.35))
        self.vlc_threshold_slider.pack(side="left", padx=(10, 25))

        ctk.CTkLabel(r4, text="Durée flash LED (ms)").pack(side="left")
        self.vlc_flash_slider = ctk.CTkSlider(r4, from_=30, to=150, width=120, command=self._on_vlc_sliders_changed)
        self.vlc_flash_slider.set(self.cfg_mgr.get("vlc_rhythm", "flash_duration_ms", 60))
        self.vlc_flash_slider.pack(side="left", padx=(10, 10))

        # Helper info
        help_card = ctk.CTkFrame(frame, corner_radius=10, fg_color="#1e293b")
        help_card.pack(fill="both", expand=True)

        ctk.CTkLabel(
            help_card,
            text="💡 Comment activer le serveur Web dans VLC en 3 étapes :",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#38bdf8"
        ).pack(anchor="w", padx=15, pady=(10, 4))

        guide = (
            "1. Dans VLC : Outils -> Préférences -> En bas à gauche, cochez 'Tous' (paramètres avancés).\n"
            "2. Dans la colonne de gauche : Interface -> Interfaces principales -> Cochez 'Web'.\n"
            "3. Déroulez Interface -> Interfaces principales -> Lua -> Entrez le mot de passe HTTP (ex: vlcremote) et Enregistrez.\n"
            "4. Redémarrez VLC et lancez votre musique !"
        )
        ctk.CTkLabel(
            help_card,
            text=guide,
            font=ctk.CTkFont(size=11),
            text_color="#cbd5e1",
            justify="left"
        ).pack(anchor="w", padx=15, pady=(0, 10))

    # =========================================================================
    # TAB 4: WEB PAGE / SCREEN ZONE MONITOR
    # =========================================================================
    def _build_page_zone(self):
        frame = ctk.CTkFrame(self.main_container, fg_color="transparent")
        self.pages["zone"] = frame

        header = ctk.CTkLabel(
            frame,
            text="🌐 Surveillance de Page Web / Zone Écran",
            font=ctk.CTkFont(size=20, weight="bold")
        )
        header.pack(anchor="w", pady=(0, 4))

        sub = ctk.CTkLabel(
            frame,
            text="Sélectionnez une zone sur votre écran (ex: tableau de bord, enchère, résultat en direct) ou une URL. Dès qu'un changement survient, la LED clignote !",
            font=ctk.CTkFont(size=12),
            text_color="gray65"
        )
        sub.pack(anchor="w", pady=(0, 15))

        card = ctk.CTkFrame(frame, corner_radius=10, fg_color="#242424")
        card.pack(fill="x", pady=(0, 15))

        r1 = ctk.CTkFrame(card, fg_color="transparent")
        r1.pack(fill="x", padx=15, pady=12)

        select_zone_btn = ctk.CTkButton(
            r1,
            text="🎯 Sélectionner la zone à surveiller",
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#0284c7",
            hover_color="#0369a1",
            command=self._launch_snipping_tool
        )
        select_zone_btn.pack(side="left", padx=(0, 15))

        self.zone_coords_label = ctk.CTkLabel(
            r1,
            text="Zone : Non définie",
            font=ctk.CTkFont(size=12),
            text_color="gray70"
        )
        self.zone_coords_label.pack(side="left")

        self.zone_toggle_switch = ctk.CTkSwitch(
            r1,
            text="Activer la surveillance",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_zone_monitor_toggle
        )
        self.zone_toggle_switch.pack(side="right")

        # Sliders: Sensitivity + Interval
        r2 = ctk.CTkFrame(card, fg_color="transparent")
        r2.pack(fill="x", padx=15, pady=(0, 12))

        ctk.CTkLabel(r2, text="Seuil de changement (%) :").pack(side="left")
        self.zone_thresh_slider = ctk.CTkSlider(r2, from_=0.5, to=15.0, width=120)
        self.zone_thresh_slider.set(self.cfg_mgr.get("web_zone", "diff_threshold_pct", 2.0))
        self.zone_thresh_slider.pack(side="left", padx=(10, 20))

        ctk.CTkLabel(r2, text="Intervalle (secondes) :").pack(side="left")
        self.zone_interval_slider = ctk.CTkSlider(r2, from_=0.5, to=10.0, width=120)
        self.zone_interval_slider.set(self.cfg_mgr.get("web_zone", "check_interval_sec", 2.0))
        self.zone_interval_slider.pack(side="left", padx=(10, 15))

        # Live Status Card
        stat_card = ctk.CTkFrame(frame, corner_radius=10, fg_color="#242424")
        stat_card.pack(fill="both", expand=True)

        ctk.CTkLabel(stat_card, text="📈 Évolution de la différence d'image", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=15, pady=(12, 4))

        self.zone_diff_status_label = ctk.CTkLabel(
            stat_card,
            text="Différence actuelle : 0.0% (Aucun changement)",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#00e5ff"
        )
        self.zone_diff_status_label.pack(anchor="w", padx=15, pady=(0, 8))

        self.zone_diff_progress = ctk.CTkProgressBar(stat_card, height=14)
        self.zone_diff_progress.set(0.0)
        self.zone_diff_progress.pack(fill="x", padx=15, pady=(0, 15))

        reset_base_btn = ctk.CTkButton(
            stat_card,
            text="📸 Réinitialiser l'image de référence (Baseline)",
            width=220,
            command=self.web_zone_module.reset_baseline
        )
        reset_base_btn.pack(padx=15, pady=(0, 15), anchor="w")

    # =========================================================================
    # TAB 5: SETTINGS & LED HARDWARE CONTROL
    # =========================================================================
    def _build_page_settings(self):
        frame = ctk.CTkFrame(self.main_container, fg_color="transparent")
        self.pages["settings"] = frame

        header = ctk.CTkLabel(
            frame,
            text="⚙️ Paramètres Généraux & Contrôle LED",
            font=ctk.CTkFont(size=20, weight="bold")
        )
        header.pack(anchor="w", pady=(0, 4))

        sub = ctk.CTkLabel(
            frame,
            text="Configurez les caractéristiques matérielles de votre clavier et testez les séquences de clignotement.",
            font=ctk.CTkFont(size=12),
            text_color="gray65"
        )
        sub.pack(anchor="w", pady=(0, 15))

        # Hardware Target Key
        card1 = ctk.CTkFrame(frame, corner_radius=10, fg_color="#242424")
        card1.pack(fill="x", pady=(0, 15))

        r1 = ctk.CTkFrame(card1, fg_color="transparent")
        r1.pack(fill="x", padx=15, pady=12)

        ctk.CTkLabel(r1, text="LED Clavier cible :", font=ctk.CTkFont(size=13, weight="bold")).pack(side="left")
        self.led_target_combo = ctk.CTkComboBox(
            r1,
            values=["caps_lock", "num_lock", "scroll_lock"],
            width=160,
            command=self._on_target_key_changed
        )
        self.led_target_combo.set(self.cfg_mgr.get("led", "target_key", "caps_lock"))
        self.led_target_combo.pack(side="left", padx=(10, 20))

        ctk.CTkLabel(r1, text="Méthode d'injection :", font=ctk.CTkFont(size=13, weight="bold")).pack(side="left")
        self.led_method_combo = ctk.CTkComboBox(
            r1,
            values=["auto", "pynput", "win32", "com"],
            width=120,
            command=self._on_method_changed
        )
        self.led_method_combo.set(self.cfg_mgr.get("led", "method", "auto"))
        self.led_method_combo.pack(side="left", padx=(10, 0))

        # Speed and Timings
        r2 = ctk.CTkFrame(card1, fg_color="transparent")
        r2.pack(fill="x", padx=15, pady=(0, 12))

        ctk.CTkLabel(r2, text="Vitesse d'allumage (ms) :").pack(side="left")
        self.blink_speed_entry = ctk.CTkEntry(r2, width=65)
        self.blink_speed_entry.insert(0, str(self.cfg_mgr.get("led", "blink_speed_ms", 120)))
        self.blink_speed_entry.pack(side="left", padx=(5, 20))

        ctk.CTkLabel(r2, text="Pause entre flashs (ms) :").pack(side="left")
        self.blink_pause_entry = ctk.CTkEntry(r2, width=65)
        self.blink_pause_entry.insert(0, str(self.cfg_mgr.get("led", "blink_pause_ms", 120)))
        self.blink_pause_entry.pack(side="left", padx=(5, 20))

        save_timing_btn = ctk.CTkButton(r2, text="Enregistrer Délais", width=130, command=self._save_timings)
        save_timing_btn.pack(side="left")

        # Hardware LED Testing Bench
        bench = ctk.CTkFrame(frame, corner_radius=10, fg_color="#242424")
        bench.pack(fill="x", pady=(0, 15))

        ctk.CTkLabel(bench, text="🧪 Banc d'Essai Matériel (Testez votre clavier en direct)", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=15, pady=(12, 10))

        btn_grid1 = ctk.CTkFrame(bench, fg_color="transparent")
        btn_grid1.pack(fill="x", padx=15, pady=(0, 8))

        ctk.CTkButton(btn_grid1, text="1 Flash (Choix 1)", command=lambda: self.led_ctrl.blink_async(1)).pack(side="left", padx=(0, 8), expand=True, fill="x")
        ctk.CTkButton(btn_grid1, text="2 Flashs (Choix 2)", command=lambda: self.led_ctrl.blink_async(2)).pack(side="left", padx=(0, 8), expand=True, fill="x")
        ctk.CTkButton(btn_grid1, text="3 Flashs (Choix 3)", command=lambda: self.led_ctrl.blink_async(3)).pack(side="left", padx=(0, 8), expand=True, fill="x")
        ctk.CTkButton(btn_grid1, text="4 Flashs (Choix 4)", command=lambda: self.led_ctrl.blink_async(4)).pack(side="left", expand=True, fill="x")

        btn_grid2 = ctk.CTkFrame(bench, fg_color="transparent")
        btn_grid2.pack(fill="x", padx=15, pady=(0, 15))

        ctk.CTkButton(btn_grid2, text="5 Flashs (Choix 5)", command=lambda: self.led_ctrl.blink_async(5)).pack(side="left", padx=(0, 8), expand=True, fill="x")
        ctk.CTkButton(btn_grid2, text="Pulsation Beat (50ms)", fg_color="#d97706", hover_color="#b45309", command=lambda: self.led_ctrl.pulse_beat(50)).pack(side="left", padx=(0, 8), expand=True, fill="x")
        ctk.CTkButton(btn_grid2, text="Inverser État", fg_color="#475569", hover_color="#334155", command=self.led_ctrl.toggle).pack(side="left", expand=True, fill="x")

        # General Options
        gen_card = ctk.CTkFrame(frame, corner_radius=10, fg_color="#242424")
        gen_card.pack(fill="both", expand=True)

        ctk.CTkLabel(gen_card, text="Options Système", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=15, pady=(12, 8))

        self.tray_switch = ctk.CTkSwitch(
            gen_card,
            text="Minimiser automatiquement dans la barre des tâches (Tray)",
            command=self._on_tray_toggle
        )
        if self.cfg_mgr.get("general", "minimize_to_tray", True):
            self.tray_switch.select()
        self.tray_switch.pack(anchor="w", padx=15, pady=5)

    # =========================================================================
    # EVENT HANDLERS & CALLBACKS
    # =========================================================================
    def _manual_toggle_led(self):
        self.led_ctrl.toggle()

    def _update_led_indicator_loop(self):
        try:
            is_on = self.led_ctrl.get_state()
            if is_on:
                self.led_badge.configure(text="💡 LED: ALLUMÉE", fg_color="#16a34a", hover_color="#15803d")
            else:
                self.led_badge.configure(text="💡 LED: ÉTEINTE", fg_color="#2b2b2b", hover_color="#3a3a3a")
        except Exception:
            pass
        self.after(200, self._update_led_indicator_loop)

    def _on_ai_result(self, res: dict):
        def _update():
            if res.get("success"):
                ans = res.get("answer_num", 0)
                exp = res.get("explanation", "")
                elapsed = res.get("elapsed", 0.0)
                
                label_text = f"✨ RÉPONSE DÉTECTÉE : {ans} ({chr(64 + ans) if 1 <= ans <= 5 else '?'}) — {ans} Clignotement(s)"
                self.ai_answer_box.configure(text=label_text, text_color="#22c55e", fg_color="#052e16")
                self.ai_status_label.configure(text=f"Analyse terminée en {elapsed}s !", text_color="#22c55e")
                self.ai_explanation_label.configure(text=f"Explication: {exp}")

                # Thumbnail
                thumb = res.get("thumbnail")
                if thumb:
                    thumb_copy = thumb.copy()
                    thumb_copy.thumbnail((260, 140))
                    ctk_img = ctk.CTkImage(light_image=thumb_copy, dark_image=thumb_copy, size=thumb_copy.size)
                    self.ai_thumb_label.configure(image=ctk_img)
            else:
                err = res.get("error", "Erreur inconnue")
                self.ai_answer_box.configure(text="❌ ERREUR D'ANALYSE", text_color="#ef4444", fg_color="#450a0a")
                self.ai_status_label.configure(text=err, text_color="#ef4444")
                self.ai_explanation_label.configure(text="")
        
        self.after(0, _update)

    def _on_app_event(self, ev: dict):
        def _update():
            t = ev.get("time", "")
            proc = ev.get("process", "")
            title = ev.get("title", "")
            msg = f"[{t}] Notification sur {proc} -> '{title}' (Clignotement déclenché)\n"
            self.app_log_textbox.insert("1.0", msg)
        self.after(0, _update)

    def _on_vlc_status(self, st: dict):
        def _update():
            state = st.get("vlc_state", "stopped")
            title = st.get("title", "")
            peak = st.get("peak", 0.0)
            beat = st.get("beat", False)

            if state == "playing":
                self.vlc_state_badge.configure(text="LECTURE", fg_color="#16a34a")
                self.vlc_status_title.configure(text=f"🎶 Piste : {title or 'Lecture en cours'}")
            elif state == "paused":
                self.vlc_state_badge.configure(text="PAUSE", fg_color="#d97706")
                self.vlc_status_title.configure(text=f"⏸️ En pause : {title}")
            else:
                self.vlc_state_badge.configure(text="HORS LIGNE", fg_color="#374151")
                self.vlc_status_title.configure(text="🎶 Piste : (VLC non connecté)")

            self.vlc_vu_meter.set(min(1.0, max(0.0, peak)))
            if beat:
                self.vlc_beat_indicator.configure(fg_color="#e11d48", text_color="#ffffff")
            else:
                self.vlc_beat_indicator.configure(fg_color="#333333", text_color="#9ca3af")
        self.after(0, _update)

    def _on_zone_update(self, ev: dict):
        def _update():
            diff_pct = ev.get("diff_pct", 0.0)
            change = ev.get("change_detected", False)
            pct_text = f"{diff_pct:.2f}%"
            
            if change:
                self.zone_diff_status_label.configure(
                    text=f"⚡ CHANGEMENT DÉTECTÉ ({pct_text}) ! Clignotement LED activé.",
                    text_color="#22c55e"
                )
            else:
                self.zone_diff_status_label.configure(
                    text=f"Différence actuelle : {pct_text}",
                    text_color="#00e5ff"
                )
            self.zone_diff_progress.set(min(1.0, diff_pct / 15.0))
        self.after(0, _update)

    # UI actions
    def _save_ai_hotkey(self):
        new_hk = self.ai_hotkey_entry.get().strip()
        if new_hk:
            self.cfg_mgr.set("ai_cheat", "hotkey", new_hk)
            self.ai_module.update_config(self.cfg_mgr.config)

    def _save_api_key(self):
        key = self.api_key_entry.get().strip()
        self.cfg_mgr.set("ai_cheat", "api_key", key)
        self.ai_module.update_config(self.cfg_mgr.config)

    def _on_model_selected(self, model: str):
        self.cfg_mgr.set("ai_cheat", "model", model)
        self.ai_module.update_config(self.cfg_mgr.config)

    def _refresh_apps_list(self):
        apps = AppMonitorModule.get_running_applications()
        if apps:
            self.app_combo.configure(values=apps)
            if "Discord.exe" in apps:
                self.app_combo.set("Discord.exe")
            else:
                self.app_combo.set(apps[0])

    def _on_app_monitor_toggle(self):
        is_on = bool(self.app_monitor_switch.get())
        target = self.app_combo.get().strip()
        cnt = int(self.app_blink_count_slider.get())
        self.cfg_mgr.set("app_monitor", "enabled", is_on)
        self.cfg_mgr.set("app_monitor", "target_process", target)
        self.cfg_mgr.set("app_monitor", "blink_count", cnt)
        self.app_monitor.update_config(self.cfg_mgr.config)
        if is_on:
            self.app_monitor.start()
        else:
            self.app_monitor.stop()

    def _test_vlc_connection(self):
        self.cfg_mgr.set("vlc_rhythm", "host", self.vlc_host_entry.get().strip())
        self.cfg_mgr.set("vlc_rhythm", "port", int(self.vlc_port_entry.get().strip() or 8080))
        self.cfg_mgr.set("vlc_rhythm", "password", self.vlc_pwd_entry.get().strip())
        self.vlc_module.update_config(self.cfg_mgr.config)
        ok, msg = self.vlc_module.test_connection()
        if ok:
            self.vlc_status_title.configure(text=f"✅ {msg}", text_color="#22c55e")
        else:
            self.vlc_status_title.configure(text=f"❌ {msg}", text_color="#ef4444")

    def _on_vlc_rhythm_toggle(self):
        is_on = bool(self.vlc_toggle_switch.get())
        self.cfg_mgr.set("vlc_rhythm", "enabled", is_on)
        self.cfg_mgr.set("vlc_rhythm", "host", self.vlc_host_entry.get().strip())
        self.cfg_mgr.set("vlc_rhythm", "port", int(self.vlc_port_entry.get().strip() or 8080))
        self.cfg_mgr.set("vlc_rhythm", "password", self.vlc_pwd_entry.get().strip())
        self.vlc_module.update_config(self.cfg_mgr.config)
        if is_on:
            self.vlc_module.start()
        else:
            self.vlc_module.stop()

    def _on_vlc_sliders_changed(self, _):
        thresh = round(float(self.vlc_threshold_slider.get()), 2)
        flash = int(self.vlc_flash_slider.get())
        self.cfg_mgr.set("vlc_rhythm", "audio_threshold", thresh)
        self.cfg_mgr.set("vlc_rhythm", "flash_duration_ms", flash)
        self.vlc_module.update_config(self.cfg_mgr.config)

    def _launch_snipping_tool(self):
        def _on_selected(rect):
            self.zone_coords_label.configure(
                text=f"Zone : X={rect[0]}, Y={rect[1]}, L={rect[2]}, H={rect[3]}"
            )
            self.web_zone_module.set_zone_rect(rect)
            self.cfg_mgr.set("web_zone", "zone_rect", list(rect))

        SnippingOverlay(on_selected=_on_selected)

    def _on_zone_monitor_toggle(self):
        is_on = bool(self.zone_toggle_switch.get())
        thresh = round(float(self.zone_thresh_slider.get()), 1)
        interval = round(float(self.zone_interval_slider.get()), 1)
        self.cfg_mgr.set("web_zone", "enabled", is_on)
        self.cfg_mgr.set("web_zone", "diff_threshold_pct", thresh)
        self.cfg_mgr.set("web_zone", "check_interval_sec", interval)
        self.web_zone_module.update_config(self.cfg_mgr.config)
        if is_on:
            self.web_zone_module.start()
        else:
            self.web_zone_module.stop()

    def _on_target_key_changed(self, key: str):
        self.cfg_mgr.set("led", "target_key", key)
        self.led_ctrl.set_target_key(key)

    def _on_method_changed(self, method: str):
        self.cfg_mgr.set("led", "method", method)
        self.led_ctrl.method = method

    def _save_timings(self):
        sp = int(self.blink_speed_entry.get().strip() or 120)
        pa = int(self.blink_pause_entry.get().strip() or 120)
        self.cfg_mgr.set("led", "blink_speed_ms", sp)
        self.cfg_mgr.set("led", "blink_pause_ms", pa)

    def _on_stealth_toggled(self):
        # Stealth mode toggled
        pass

    def _on_tray_toggle(self):
        val = bool(self.tray_switch.get())
        self.cfg_mgr.set("general", "minimize_to_tray", val)

    def hide_to_tray(self):
        self.withdraw()

    def restore_window(self):
        self.deiconify()
        self.lift()
        self.focus_force()

    def _on_close_button(self):
        if self.cfg_mgr.get("general", "minimize_to_tray", True):
            self.hide_to_tray()
        else:
            self.quit_app()

    def quit_app(self):
        try:
            self.ai_module.stop()
            self.app_monitor.stop()
            self.vlc_module.stop()
            self.web_zone_module.stop()
            self.led_ctrl.close()
            self.tray.stop()
        except Exception:
            pass
        self.destroy()
        sys.exit(0)
