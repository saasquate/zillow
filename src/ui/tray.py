"""Ícone na system tray com menu de controle."""

import logging
import threading
from typing import Callable

from PIL import Image, ImageDraw
from pystray import Icon, Menu, MenuItem

logger = logging.getLogger(__name__)

OnQuitCallback = Callable[[], None]
OnSettingsCallback = Callable[[], None]


def _build_icon(size: int = 64, recording: bool = False) -> Image.Image:
    """Gera o ícone do tray dinamicamente via Pillow.

    Args:
        size: Tamanho em pixels (quadrado).
        recording: Se True, usa cor vermelha (gravando); senão, azul (idle).
    """
    color = (220, 50, 50) if recording else (50, 120, 220)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((4, 4, size - 4, size - 4), fill=color)
    return img


class TrayApp:
    """Gerencia o ícone na system tray do Windows.

    Exibe o estado atual (idle / gravando) e oferece menu com
    opção de sair. Roda em thread daemon separada.
    """

    def __init__(
        self,
        on_quit: OnQuitCallback | None = None,
        on_settings: OnSettingsCallback | None = None,
    ) -> None:
        self._on_quit = on_quit
        self._on_settings = on_settings
        self._icon: Icon | None = None
        self._thread: threading.Thread | None = None
        self._recording = False

    # ------------------------------------------------------------------
    # API pública
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Inicia o tray em thread daemon."""
        if self._thread is not None and self._thread.is_alive():
            logger.warning("TrayApp já está rodando — ignorado")
            return

        self._icon = self._build_tray_icon()
        self._thread = threading.Thread(target=self._run, daemon=True, name="tray")
        self._thread.start()
        logger.info("TrayApp iniciado")

    def stop(self) -> None:
        """Para o ícone do tray."""
        if self._icon is not None:
            self._icon.stop()
            self._icon = None
        logger.info("TrayApp encerrado")

    def set_recording(self, recording: bool) -> None:
        """Atualiza o ícone para refletir o estado de gravação."""
        self._recording = recording
        if self._icon is not None:
            self._icon.icon = _build_icon(recording=recording)
            self._icon.title = "Zillow — Gravando..." if recording else "Zillow"
        logger.debug("Estado do tray: %s", "gravando" if recording else "idle")

    def notify(self, title: str, message: str) -> None:
        """Exibe uma notificação balão no tray (Windows).

        Silencia erros caso o sistema não suporte notificações.
        """
        if self._icon is None:
            return
        try:
            self._icon.notify(message, title)
        except Exception as e:
            logger.debug("Notificação não suportada: %s", e)

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _run(self) -> None:
        """Bloqueia rodando o loop do tray (chamado na thread daemon)."""
        try:
            if self._icon is not None:
                self._icon.run()
        except Exception as e:
            logger.error("Erro no loop do tray: %s", e)

    def _build_tray_icon(self) -> Icon:
        """Constrói o objeto Icon do pystray."""
        menu = Menu(
            MenuItem("Zillow", None, enabled=False),
            Menu.SEPARATOR,
            MenuItem("Configurações", self._handle_settings),
            Menu.SEPARATOR,
            MenuItem("Sair", self._handle_quit),
        )
        return Icon(
            name="zillow",
            icon=_build_icon(recording=False),
            title="Zillow",
            menu=menu,
        )

    def _handle_settings(self, icon: Icon, item: MenuItem) -> None:
        """Callback do menu 'Configurações'."""
        logger.info("Abrindo configurações via menu do tray")
        if self._on_settings is not None:
            try:
                self._on_settings()
            except Exception as e:
                logger.error("Erro no callback on_settings: %s", e)

    def _handle_quit(self, icon: Icon, item: MenuItem) -> None:
        """Callback do menu 'Sair'."""
        logger.info("Saindo via menu do tray")
        self.stop()
        if self._on_quit is not None:
            try:
                self._on_quit()
            except Exception as e:
                logger.error("Erro no callback on_quit: %s", e)
