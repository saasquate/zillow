"""Testes para o ZillowApp (main.py)."""

import threading
from pathlib import Path
from unittest.mock import MagicMock, patch, PropertyMock

import numpy as np
import pytest

from main import ZillowApp


@pytest.fixture
def app(tmp_path: Path) -> ZillowApp:
    """ZillowApp com todos os componentes mockados."""
    with patch("main.Config") as MockConfig, \
         patch("main.AudioRecorder") as MockRecorder, \
         patch("main.WhisperEngine") as MockWhisper, \
         patch("main.TextInjector") as MockInjector, \
         patch("main.TrayApp") as MockTray, \
         patch("main.HotkeyManager") as MockHotkey:

        mock_config = MagicMock()
        mock_config.get.return_value = "ctrl_r"
        MockConfig.return_value = mock_config

        mock_recorder = MagicMock()
        mock_recorder.is_recording = False
        mock_recorder.sample_rate = 16000
        MockRecorder.return_value = mock_recorder

        mock_whisper = MagicMock()
        MockWhisper.return_value = mock_whisper

        mock_injector = MagicMock()
        MockInjector.return_value = mock_injector

        mock_tray = MagicMock()
        MockTray.return_value = mock_tray

        mock_hotkey = MagicMock()
        MockHotkey.return_value = mock_hotkey

        instance = ZillowApp()

    return instance


class TestZillowAppInit:
    def test_cria_instancia(self, app: ZillowApp) -> None:
        assert app is not None

    def test_stop_event_nao_setado(self, app: ZillowApp) -> None:
        assert not app._stop_event.is_set()


class TestZillowAppRun:
    def test_run_inicia_tray_e_hotkey(self, app: ZillowApp) -> None:
        app._stop_event.set()  # evita bloqueio
        app.run()
        app._tray.start.assert_called_once()
        app._hotkey.start.assert_called_once()

    def test_run_passa_callbacks_corretos_ao_hotkey(self, app: ZillowApp) -> None:
        app._stop_event.set()
        app.run()
        _, kwargs = app._hotkey.start.call_args
        assert kwargs["on_press"] == app._on_hotkey_press
        assert kwargs["on_release"] == app._on_hotkey_release

    def test_run_nao_encerra_com_stop_event_nao_setado(self, app: ZillowApp) -> None:
        """Garante que o loop continua enquanto _stop_event não for setado."""
        import threading

        def set_after_delay():
            import time
            time.sleep(0.2)
            app._stop_event.set()

        t = threading.Thread(target=set_after_delay, daemon=True)
        t.start()
        app.run()  # deve bloquear ~0.2s e depois retornar
        assert app._stop_event.is_set()


class TestZillowAppStop:
    def test_stop_encerra_hotkey_e_tray(self, app: ZillowApp) -> None:
        app.stop()
        app._hotkey.stop.assert_called_once()
        app._tray.stop.assert_called_once()

    def test_stop_seta_stop_event(self, app: ZillowApp) -> None:
        app.stop()
        assert app._stop_event.is_set()

    def test_stop_para_gravacao_se_ativa(self, app: ZillowApp) -> None:
        app._recorder.is_recording = True
        app.stop()
        app._recorder.stop.assert_called_once()

    def test_stop_nao_chama_recorder_stop_se_idle(self, app: ZillowApp) -> None:
        app._recorder.is_recording = False
        app.stop()
        app._recorder.stop.assert_not_called()


class TestOnHotkeyPress:
    def test_inicia_gravacao(self, app: ZillowApp) -> None:
        app._recorder.is_recording = False
        app._on_hotkey_press()
        app._recorder.start.assert_called_once()

    def test_atualiza_tray_para_gravando(self, app: ZillowApp) -> None:
        app._recorder.is_recording = False
        app._on_hotkey_press()
        app._tray.set_recording.assert_called_with(True)

    def test_ignora_se_ja_gravando(self, app: ZillowApp) -> None:
        app._recorder.is_recording = True
        app._on_hotkey_press()
        app._recorder.start.assert_not_called()

    def test_erro_ao_iniciar_gravacao_reseta_tray(self, app: ZillowApp) -> None:
        app._recorder.is_recording = False
        app._recorder.start.side_effect = Exception("sem microfone")
        app._on_hotkey_press()
        app._tray.set_recording.assert_called_with(False)


class TestOnHotkeyRelease:
    def test_para_gravacao_e_transcreve(self, app: ZillowApp) -> None:
        audio = np.zeros(16000, dtype="int16")
        app._recorder.is_recording = True
        app._recorder.stop.return_value = audio
        app._whisper.transcribe.return_value = "texto transcrito"

        app._on_hotkey_release()

        app._recorder.stop.assert_called_once()
        app._whisper.transcribe.assert_called_once()
        app._injector.inject.assert_called_once_with("texto transcrito")

    def test_ignora_se_nao_estava_gravando(self, app: ZillowApp) -> None:
        app._recorder.is_recording = False
        app._on_hotkey_release()
        app._recorder.stop.assert_not_called()

    def test_nao_injeta_se_audio_vazio(self, app: ZillowApp) -> None:
        app._recorder.is_recording = True
        app._recorder.stop.return_value = np.array([], dtype="int16")
        app._on_hotkey_release()
        app._whisper.transcribe.assert_not_called()

    def test_atualiza_tray_para_idle(self, app: ZillowApp) -> None:
        app._recorder.is_recording = True
        app._recorder.stop.return_value = np.array([], dtype="int16")
        app._on_hotkey_release()
        app._tray.set_recording.assert_called_with(False)


class TestOnRecordingDone:
    def test_transcreve_e_injeta(self, app: ZillowApp) -> None:
        audio = np.zeros(16000, dtype="int16")
        app._whisper.transcribe.return_value = "olá mundo"
        app._on_recording_done(audio)
        app._injector.inject.assert_called_once_with("olá mundo")

    def test_atualiza_tray_para_idle(self, app: ZillowApp) -> None:
        audio = np.zeros(16000, dtype="int16")
        app._whisper.transcribe.return_value = ""
        app._on_recording_done(audio)
        app._tray.set_recording.assert_called_with(False)


class TestTranscribeAndInject:
    def test_injeta_texto_transcrito(self, app: ZillowApp) -> None:
        audio = np.zeros(16000, dtype="int16")
        app._whisper.transcribe.return_value = "bom dia"
        app._transcribe_and_inject(audio)
        app._injector.inject.assert_called_once_with("bom dia")

    def test_nao_injeta_texto_vazio(self, app: ZillowApp) -> None:
        audio = np.zeros(16000, dtype="int16")
        app._whisper.transcribe.return_value = ""
        app._transcribe_and_inject(audio)
        app._injector.inject.assert_not_called()

    def test_erro_na_transcricao_nao_propaga(self, app: ZillowApp) -> None:
        audio = np.zeros(16000, dtype="int16")
        app._whisper.transcribe.side_effect = RuntimeError("erro gpu")
        app._transcribe_and_inject(audio)  # não deve levantar exceção
        app._injector.inject.assert_not_called()
