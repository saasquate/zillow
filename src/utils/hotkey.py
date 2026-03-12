"""Gerenciamento de hotkeys globais via pynput."""

import logging
import threading
from typing import Callable

from pynput import keyboard

from src.utils.config import Config

logger = logging.getLogger(__name__)

# Mapeamento de nomes de config para teclas pynput
_KEY_MAP: dict[str, keyboard.Key] = {
    "ctrl_r": keyboard.Key.ctrl_r,
    "ctrl_l": keyboard.Key.ctrl_l,
    "alt_r": keyboard.Key.alt_r,
    "alt_l": keyboard.Key.alt_l,
    "shift_r": keyboard.Key.shift_r,
    "shift_l": keyboard.Key.shift_l,
    "f1": keyboard.Key.f1,
    "f2": keyboard.Key.f2,
    "f3": keyboard.Key.f3,
    "f4": keyboard.Key.f4,
    "f5": keyboard.Key.f5,
    "f6": keyboard.Key.f6,
    "f7": keyboard.Key.f7,
    "f8": keyboard.Key.f8,
    "f9": keyboard.Key.f9,
    "f10": keyboard.Key.f10,
    "f11": keyboard.Key.f11,
    "f12": keyboard.Key.f12,
}

OnHotkeyCallback = Callable[[], None]


class HotkeyManager:
    """Monitora uma hotkey global e dispara callbacks de pressionar/soltar.

    Usa pynput para captura global de teclado, funcionando em qualquer
    janela ativa no Windows. O listener roda em thread daemon separada.
    """

    def __init__(self, config: Config) -> None:
        hotkey_name: str = config.get("hotkey", "ctrl_r")
        self._hotkey: keyboard.Key = self._resolve_key(hotkey_name)
        self._hotkey_name = hotkey_name

        self._on_press_cb: OnHotkeyCallback | None = None
        self._on_release_cb: OnHotkeyCallback | None = None

        self._listener: keyboard.Listener | None = None
        self._pressed = False
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # API pública
    # ------------------------------------------------------------------

    def start(
        self,
        on_press: OnHotkeyCallback | None = None,
        on_release: OnHotkeyCallback | None = None,
    ) -> None:
        """Inicia o listener de hotkey em background.

        Args:
            on_press: Chamado quando a hotkey é pressionada.
            on_release: Chamado quando a hotkey é solta.
        """
        if self._listener is not None and self._listener.is_alive():
            logger.warning("HotkeyManager já está rodando — ignorado")
            return

        self._on_press_cb = on_press
        self._on_release_cb = on_release

        self._listener = keyboard.Listener(
            on_press=self._handle_press,
            on_release=self._handle_release,
        )
        self._listener.daemon = True
        self._listener.start()
        logger.info("HotkeyManager iniciado (hotkey=%s)", self._hotkey_name)

    def stop(self) -> None:
        """Para o listener de hotkey."""
        if self._listener is not None:
            self._listener.stop()
            self._listener = None
            logger.info("HotkeyManager encerrado")

    @property
    def is_running(self) -> bool:
        return self._listener is not None and self._listener.is_alive()

    @staticmethod
    def available_hotkeys() -> list[str]:
        """Retorna os nomes de hotkeys suportados."""
        return list(_KEY_MAP.keys())

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _handle_press(self, key: keyboard.Key | keyboard.KeyCode | None) -> None:
        if key != self._hotkey:
            return
        with self._lock:
            if self._pressed:
                return  # ignora repetição de tecla pressionada
            self._pressed = True

        logger.debug("Hotkey pressionada: %s", self._hotkey_name)
        if self._on_press_cb is not None:
            try:
                self._on_press_cb()
            except Exception as e:
                logger.error("Erro no callback on_press: %s", e)

    def _handle_release(self, key: keyboard.Key | keyboard.KeyCode | None) -> None:
        if key != self._hotkey:
            return
        with self._lock:
            self._pressed = False

        logger.debug("Hotkey solta: %s", self._hotkey_name)
        if self._on_release_cb is not None:
            try:
                self._on_release_cb()
            except Exception as e:
                logger.error("Erro no callback on_release: %s", e)

    @staticmethod
    def _resolve_key(name: str) -> keyboard.Key:
        """Converte o nome da config para o objeto Key do pynput."""
        key = _KEY_MAP.get(name)
        if key is None:
            logger.warning(
                "Hotkey '%s' não reconhecida, usando ctrl_r como padrão", name
            )
            return keyboard.Key.ctrl_r
        return key
