"""Testes para o módulo AudioRecorder."""

import threading
import time
from collections import deque
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from src.audio.recorder import AudioRecorder
from src.utils.config import Config


@pytest.fixture
def config(tmp_path):
    return Config(config_path=tmp_path / "config.json")


@pytest.fixture
def recorder(config):
    return AudioRecorder(config)


class TestAudioRecorderInit:
    def test_nao_esta_gravando_ao_criar(self, recorder):
        assert not recorder.is_recording

    def test_sample_rate_do_config(self, recorder, config):
        assert recorder.sample_rate == config.get("audio.sample_rate")


class TestAudioRecorderStart:
    def test_start_abre_stream(self, recorder):
        mock_stream = MagicMock()
        with patch("sounddevice.InputStream", return_value=mock_stream):
            recorder.start()
            assert recorder.is_recording
            mock_stream.start.assert_called_once()
        recorder.stop()

    def test_start_duplo_e_ignorado(self, recorder):
        mock_stream = MagicMock()
        with patch("sounddevice.InputStream", return_value=mock_stream):
            recorder.start()
            recorder.start()  # segundo start deve ser ignorado
            assert mock_stream.start.call_count == 1
        recorder.stop()

    def test_start_com_erro_de_audio_levanta_excecao(self, recorder):
        import sounddevice as sd
        with patch("sounddevice.InputStream", side_effect=sd.PortAudioError("sem mic")):
            with pytest.raises(sd.PortAudioError):
                recorder.start()
        assert not recorder.is_recording


class TestAudioRecorderStop:
    def test_stop_sem_gravacao_retorna_array_vazio(self, recorder):
        result = recorder.stop()
        assert isinstance(result, np.ndarray)
        assert len(result) == 0

    def test_stop_encerra_stream(self, recorder):
        mock_stream = MagicMock()
        with patch("sounddevice.InputStream", return_value=mock_stream):
            recorder.start()
            recorder.stop()
            mock_stream.stop.assert_called_once()
            mock_stream.close.assert_called_once()

    def test_stop_retorna_numpy_int16(self, recorder):
        mock_stream = MagicMock()
        with patch("sounddevice.InputStream", return_value=mock_stream):
            recorder.start()
            # Injeta frames manualmente
            recorder._frames = [np.array([100, 200, 300], dtype="int16")]
            audio = recorder.stop()
        assert audio.dtype == np.dtype("int16")
        assert list(audio) == [100, 200, 300]

    def test_estado_nao_gravando_apos_stop(self, recorder):
        mock_stream = MagicMock()
        with patch("sounddevice.InputStream", return_value=mock_stream):
            recorder.start()
            recorder.stop()
        assert not recorder.is_recording


class TestSilenceDetection:
    def test_sem_silencio_com_janela_incompleta(self, recorder):
        recorder._recent_rms = deque([100.0, 200.0], maxlen=10)
        assert not recorder._silence_detected()

    def test_silencio_detectado_com_janela_cheia_abaixo_limiar(self, recorder):
        recorder._recent_rms = deque(maxlen=3)
        recorder._recent_rms.extend([10.0, 20.0, 5.0])
        recorder._silence_threshold = 500
        assert recorder._silence_detected()

    def test_sem_silencio_com_valores_altos(self, recorder):
        recorder._recent_rms = deque(maxlen=3)
        recorder._recent_rms.extend([1000.0, 2000.0, 800.0])
        recorder._silence_threshold = 500
        assert not recorder._silence_detected()


class TestCombineFrames:
    def test_sem_frames_retorna_vazio(self, recorder):
        result = recorder._combine_frames()
        assert len(result) == 0

    def test_concatena_frames(self, recorder):
        recorder._frames = [
            np.array([1, 2], dtype="int16"),
            np.array([3, 4], dtype="int16"),
        ]
        result = recorder._combine_frames()
        assert list(result) == [1, 2, 3, 4]


class TestListDevices:
    def test_retorna_string(self):
        result = AudioRecorder.list_devices()
        assert isinstance(result, str)


class TestOnDoneCallback:
    def test_callback_chamado_apos_silencio(self, recorder):
        callback = MagicMock()
        mock_stream = MagicMock()

        with patch("sounddevice.InputStream", return_value=mock_stream):
            recorder.start(on_done=callback)
            # Injeta frames e força detecção de silêncio
            recorder._frames = [np.array([100, 200], dtype="int16")]
            # Preenche janela de silêncio com valores abaixo do limiar
            recorder._recent_rms = deque(
                [1.0] * recorder._recent_rms.maxlen,
                maxlen=recorder._recent_rms.maxlen,
            )
            # Dispara callback simulando silêncio
            recorder._silence_detected = lambda: True
            # Simula callback do sounddevice
            status = MagicMock()
            status.__bool__ = lambda s: False
            indata = np.zeros((1024, 1), dtype="int16")
            recorder._audio_callback(indata, 1024, None, status)

        callback.assert_called_once()
        audio_arg = callback.call_args[0][0]
        assert isinstance(audio_arg, np.ndarray)
