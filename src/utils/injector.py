"""Injeção de texto no cursor ativo via clipboard."""

import logging
import time

import pyautogui
import pyperclip

from src.utils.config import Config

logger = logging.getLogger(__name__)


class TextInjector:
    """Injeta texto no cursor ativo usando clipboard + atalho de colar.

    Fluxo:
        1. Salva o conteúdo atual do clipboard
        2. Copia o texto a injetar para o clipboard
        3. Simula o atalho de colar (Ctrl+V por padrão)
        4. Restaura o clipboard original
    """

    def __init__(self, config: Config) -> None:
        self._method: str = config.get("injector.method", "clipboard")
        self._paste_shortcut: str = config.get("injector.paste_shortcut", "ctrl+v")
        # Pequena pausa entre copiar e colar (segundos)
        self._paste_delay: float = 0.05

    # ------------------------------------------------------------------
    # API pública
    # ------------------------------------------------------------------

    def inject(self, text: str) -> None:
        """Injeta o texto no campo ativo atualmente.

        Args:
            text: Texto a ser injetado. Ignorado se vazio.
        """
        if not text:
            logger.warning("inject() chamado com texto vazio — ignorado")
            return

        logger.debug("Injetando texto (%d chars)", len(text))

        try:
            self._inject_via_clipboard(text)
            logger.info("Texto injetado com sucesso (%d chars)", len(text))
        except Exception as e:
            logger.error("Falha ao injetar texto: %s", e)

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _inject_via_clipboard(self, text: str) -> None:
        """Injeta texto via clipboard, preservando o conteúdo anterior."""
        previous = self._get_clipboard()

        try:
            pyperclip.copy(text)
            time.sleep(self._paste_delay)
            self._send_paste()
        finally:
            # Restaura clipboard original em background após breve delay
            # para não interferir com o Ctrl+V ainda em processamento
            time.sleep(self._paste_delay)
            self._set_clipboard(previous)

    def _send_paste(self) -> None:
        """Envia o atalho de colar configurado."""
        keys = self._paste_shortcut.lower().split("+")
        pyautogui.hotkey(*keys)
        logger.debug("Atalho de colar enviado: %s", self._paste_shortcut)

    @staticmethod
    def _get_clipboard() -> str:
        """Retorna o conteúdo atual do clipboard, ou string vazia em caso de erro."""
        try:
            return pyperclip.paste()
        except Exception as e:
            logger.debug("Não foi possível ler o clipboard: %s", e)
            return ""

    @staticmethod
    def _set_clipboard(text: str) -> None:
        """Define o conteúdo do clipboard, ignorando erros."""
        try:
            pyperclip.copy(text)
        except Exception as e:
            logger.debug("Não foi possível restaurar o clipboard: %s", e)
