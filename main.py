"""Ponto de entrada do Zillow."""

import logging
import signal
import sys
import threading

from src.audio.recorder import AudioRecorder
from src.transcription.whisper_engine import WhisperEngine
from src.ui.settings import SettingsDialog
from src.ui.tray import TrayApp
from src.utils.config import Config
from src.utils.hotkey import HotkeyManager
from src.utils.injector import TextInjector

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


class ZillowApp:
    """Orquestra todos os módulos do Zillow.

    Fluxo:
        1. Control direito pressionado → inicia gravação
        2. Silêncio detectado → gravação encerrada automaticamente
        3. WhisperEngine transcreve o áudio
        4. TextInjector injeta o texto no cursor ativo
    """

    def __init__(self) -> None:
        self._config = Config()
        self._recorder = AudioRecorder(self._config)
        self._whisper = WhisperEngine(self._config)
        self._injector = TextInjector(self._config)
        self._tray = TrayApp(on_quit=self.stop, on_settings=self._open_settings)
        self._hotkey = HotkeyManager(self._config)
        self._stop_event = threading.Event()

    # ------------------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------------------

    def run(self) -> None:
        """Inicia o app e bloqueia até receber sinal de encerramento."""
        logger.info("Zillow iniciando...")

        self._tray.start()
        self._hotkey.start(
            on_press=self._on_hotkey_press,
            on_release=self._on_hotkey_release,
        )

        hotkey_name = self._config.get("hotkey", "ctrl_r")
        logger.info("Pronto. Pressione [%s] para gravar.", hotkey_name)
        self._tray.notify("Zillow", f"Pronto. Pressione [{hotkey_name}] para gravar.")

        # Loop com timeout para garantir que KeyboardInterrupt ou
        # retornos espúrios do wait() não encerrem o app.
        while not self._stop_event.is_set():
            self._stop_event.wait(timeout=0.5)

        logger.info("Zillow encerrado.")

    def stop(self) -> None:
        """Encerra o app de forma limpa."""
        logger.info("Encerrando Zillow...")
        if self._recorder.is_recording:
            self._recorder.stop()
        self._hotkey.stop()
        self._tray.stop()
        self._stop_event.set()

    # ------------------------------------------------------------------
    # Configurações
    # ------------------------------------------------------------------

    def _open_settings(self) -> None:
        """Abre a janela de configurações."""
        dialog = SettingsDialog(self._config, on_saved=self._apply_settings)
        dialog.open()

    def _apply_settings(self) -> None:
        """Aplica as configurações salvas reiniciando os componentes afetados."""
        logger.info("Aplicando novas configurações...")

        # Reinicia o HotkeyManager com a nova hotkey
        self._hotkey.stop()
        self._hotkey = HotkeyManager(self._config)
        self._hotkey.start(
            on_press=self._on_hotkey_press,
            on_release=self._on_hotkey_release,
        )

        hotkey_name = self._config.get("hotkey", "ctrl_r")
        logger.info("Hotkey atualizada: [%s]", hotkey_name)
        self._tray.notify("Zillow", f"Configurações salvas. Hotkey: [{hotkey_name}]")

    # ------------------------------------------------------------------
    # Callbacks da hotkey
    # ------------------------------------------------------------------

    def _on_hotkey_press(self) -> None:
        """Inicia a gravação ao pressionar a hotkey."""
        if self._recorder.is_recording:
            return
        logger.info("Gravação iniciada via hotkey")
        self._tray.set_recording(True)
        try:
            self._recorder.start(on_done=self._on_recording_done)
        except Exception as e:
            logger.error("Falha ao iniciar gravação: %s", e)
            self._tray.set_recording(False)

    def _on_hotkey_release(self) -> None:
        """Encerra a gravação manualmente ao soltar a hotkey (modo push-to-talk)."""
        if not self._recorder.is_recording:
            return
        logger.info("Gravação encerrada via hotkey release")
        audio = self._recorder.stop()
        self._tray.set_recording(False)
        if len(audio) > 0:
            self._transcribe_and_inject(audio)

    # ------------------------------------------------------------------
    # Processamento
    # ------------------------------------------------------------------

    def _on_recording_done(self, audio) -> None:
        """Callback chamado pelo AudioRecorder ao detectar silêncio."""
        self._tray.set_recording(False)
        self._transcribe_and_inject(audio)

    def _transcribe_and_inject(self, audio) -> None:
        """Transcreve o áudio e injeta o texto no cursor ativo."""
        try:
            text = self._whisper.transcribe(audio, self._recorder.sample_rate)
        except Exception as e:
            logger.error("Erro na transcrição: %s", e)
            return

        if not text:
            logger.info("Transcrição vazia — nada a injetar")
            return

        logger.info("Texto transcrito: %r", text)
        self._injector.inject(text)


def main() -> None:
    app = ZillowApp()

    # Encerra apenas com SIGTERM (fechar terminal) ou via systray.
    # SIGINT (Ctrl+C) é ignorado intencionalmente — o usuário usa
    # Ctrl como hotkey e não deve encerrar o app por acidente.
    def _handle_sigterm(sig, frame):
        logger.info("SIGTERM recebido — encerrando")
        app.stop()

    signal.signal(signal.SIGINT, signal.SIG_IGN)
    signal.signal(signal.SIGTERM, _handle_sigterm)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, _handle_sigterm)  # Ctrl+Break no Windows

    try:
        app.run()
    except KeyboardInterrupt:
        # Captura residual caso SIG_IGN não bloqueie completamente no Windows
        pass
    except Exception as e:
        logger.critical("Erro fatal: %s", e, exc_info=True)
        app.stop()
        sys.exit(1)


if __name__ == "__main__":
    main()
