"""Janela de configurações do Zillow (tkinter)."""

import logging
import threading
import tkinter as tk
from tkinter import ttk
from typing import Callable

import sounddevice as sd
from pynput import keyboard

from src.utils.config import Config
from src.utils.hotkey import _KEY_MAP

logger = logging.getLogger(__name__)

# Idiomas suportados pelo Whisper
WHISPER_LANGUAGES: list[tuple[str, str | None]] = [
    ("Automático", None),
    ("Português", "pt"),
    ("Inglês", "en"),
    ("Espanhol", "es"),
    ("Francês", "fr"),
    ("Alemão", "de"),
    ("Italiano", "it"),
    ("Japonês", "ja"),
    ("Chinês", "zh"),
    ("Russo", "ru"),
    ("Árabe", "ar"),
    ("Coreano", "ko"),
]

OnSettingsSavedCallback = Callable[[], None]


class SettingsDialog:
    """Janela de configurações com tkinter.

    Permite configurar microfone, idioma de transcrição e hotkey.
    Roda em thread daemon separada para não bloquear o app principal.
    """

    def __init__(self, config: Config, on_saved: OnSettingsSavedCallback | None = None) -> None:
        self._config = config
        self._on_saved = on_saved
        self._hotkey_listener: keyboard.Listener | None = None

    def open(self) -> None:
        """Abre a janela em uma nova thread daemon."""
        thread = threading.Thread(target=self._run, daemon=True, name="settings-dialog")
        thread.start()

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _run(self) -> None:
        try:
            self._build_window()
        except Exception as e:
            logger.error("Erro ao abrir janela de configurações: %s", e)

    def _build_window(self) -> None:
        root = tk.Tk()
        root.title("Zillow — Configurações")
        root.resizable(False, False)
        root.attributes("-topmost", True)

        # Centralizar na tela
        w, h = 440, 240
        root.update_idletasks()
        x = (root.winfo_screenwidth() - w) // 2
        y = (root.winfo_screenheight() - h) // 2
        root.geometry(f"{w}x{h}+{x}+{y}")

        frame = ttk.Frame(root, padding=20)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(1, weight=1)

        row = 0

        # --- Microfone ---
        ttk.Label(frame, text="Microfone:").grid(row=row, column=0, sticky="w", pady=6)

        devices = _list_input_devices()
        device_names = [name for _, name in devices]
        device_ids = [idx for idx, _ in devices]

        mic_var = tk.StringVar()
        current_device = self._config.get("audio.device", None)
        if current_device is not None and current_device in device_ids:
            mic_var.set(device_names[device_ids.index(current_device)])
        elif device_names:
            mic_var.set(device_names[0])

        mic_combo = ttk.Combobox(
            frame, textvariable=mic_var, values=device_names, state="readonly", width=34
        )
        mic_combo.grid(row=row, column=1, sticky="w", pady=6, padx=(12, 0))
        row += 1

        # --- Idioma ---
        ttk.Label(frame, text="Idioma:").grid(row=row, column=0, sticky="w", pady=6)

        lang_labels = [label for label, _ in WHISPER_LANGUAGES]
        lang_codes = [code for _, code in WHISPER_LANGUAGES]

        lang_var = tk.StringVar()
        current_lang = self._config.get("whisper.language", None)
        if current_lang in lang_codes:
            lang_var.set(lang_labels[lang_codes.index(current_lang)])
        else:
            lang_var.set(lang_labels[0])  # "Automático"

        lang_combo = ttk.Combobox(
            frame, textvariable=lang_var, values=lang_labels, state="readonly", width=34
        )
        lang_combo.grid(row=row, column=1, sticky="w", pady=6, padx=(12, 0))
        row += 1

        # --- Hotkey ---
        ttk.Label(frame, text="Hotkey:").grid(row=row, column=0, sticky="w", pady=6)

        hotkey_frame = ttk.Frame(frame)
        hotkey_frame.grid(row=row, column=1, sticky="w", pady=6, padx=(12, 0))

        current_hotkey = self._config.get("hotkey", "ctrl_r")
        hotkey_var = tk.StringVar(value=current_hotkey)

        hotkey_display = ttk.Label(
            hotkey_frame, textvariable=hotkey_var, width=14, relief="sunken", anchor="center", padding=4
        )
        hotkey_display.pack(side="left")

        capture_btn = ttk.Button(
            hotkey_frame,
            text="Configurar",
            command=lambda: self._start_hotkey_capture(hotkey_var, capture_btn, root),
        )
        capture_btn.pack(side="left", padx=(10, 0))
        row += 1

        # --- Separador ---
        ttk.Separator(frame, orient="horizontal").grid(
            row=row, column=0, columnspan=2, sticky="ew", pady=14
        )
        row += 1

        # --- Botões ---
        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=row, column=0, columnspan=2, sticky="e")

        def save() -> None:
            self._stop_hotkey_listener()

            # Microfone
            sel_mic = mic_var.get()
            if sel_mic in device_names:
                device_id = device_ids[device_names.index(sel_mic)]
                self._config.set("audio.device", device_id)

            # Idioma
            sel_lang = lang_var.get()
            if sel_lang in lang_labels:
                lang_code = lang_codes[lang_labels.index(sel_lang)]
                self._config.set("whisper.language", lang_code)

            # Hotkey
            self._config.set("hotkey", hotkey_var.get())

            logger.info("Configurações salvas")
            root.destroy()

            if self._on_saved is not None:
                try:
                    self._on_saved()
                except Exception as e:
                    logger.error("Erro no callback on_saved: %s", e)

        def cancel() -> None:
            self._stop_hotkey_listener()
            root.destroy()

        ttk.Button(btn_frame, text="Salvar", command=save).pack(side="left", padx=(0, 8))
        ttk.Button(btn_frame, text="Cancelar", command=cancel).pack(side="left")

        root.protocol("WM_DELETE_WINDOW", cancel)
        root.mainloop()

    def _start_hotkey_capture(
        self, hotkey_var: tk.StringVar, btn: ttk.Button, root: tk.Tk
    ) -> None:
        """Inicia a captura de uma nova hotkey via pynput."""
        self._stop_hotkey_listener()

        btn.configure(text="Pressione a tecla...", state="disabled")
        hotkey_var.set("...")

        def on_key(key: keyboard.Key | keyboard.KeyCode | None) -> bool | None:
            key_name = _key_to_name(key)
            if key_name is None:
                return None  # continua ouvindo

            def update_ui() -> None:
                hotkey_var.set(key_name)
                btn.configure(text="Configurar", state="normal")

            root.after(0, update_ui)
            return False  # para o listener

        listener = keyboard.Listener(on_press=on_key)
        listener.daemon = True
        listener.start()
        self._hotkey_listener = listener

    def _stop_hotkey_listener(self) -> None:
        if self._hotkey_listener is not None:
            try:
                self._hotkey_listener.stop()
            except Exception:
                pass
            self._hotkey_listener = None


# ------------------------------------------------------------------
# Funções auxiliares (nível de módulo)
# ------------------------------------------------------------------


def _list_input_devices() -> list[tuple[int, str]]:
    """Retorna lista de (device_id, nome) para dispositivos de entrada."""
    devices: list[tuple[int, str]] = []
    try:
        for i, dev in enumerate(sd.query_devices()):
            if dev["max_input_channels"] > 0:
                devices.append((i, f"{dev['name']} [{i}]"))
    except Exception as e:
        logger.error("Erro ao listar dispositivos de áudio: %s", e)
    return devices


def _key_to_name(key: keyboard.Key | keyboard.KeyCode | None) -> str | None:
    """Converte uma tecla pynput para o nome de config (ex: 'ctrl_r', 'f5').

    Retorna None se a tecla não estiver no mapa suportado.
    """
    for name, mapped_key in _KEY_MAP.items():
        if key == mapped_key:
            return name
    return None
