"""Testes para o módulo WhisperEngine."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from src.transcription.whisper_engine import WhisperEngine
from src.utils.config import Config


@pytest.fixture
def config(tmp_path: Path) -> Config:
    return Config(config_path=tmp_path / "config.json")


def make_engine(config: Config) -> WhisperEngine:
    """Cria um WhisperEngine com modelo mockado."""
    mock_model = MagicMock()
    with patch("src.transcription.whisper_engine.WhisperModel", return_value=mock_model):
        engine = WhisperEngine(config)
    return engine


class TestWhisperEngineInit:
    def test_cria_instancia_sem_erro(self, config: Config) -> None:
        engine = make_engine(config)
        assert engine is not None

    def test_carrega_modelo_com_parametros_corretos(self, config: Config) -> None:
        with patch("src.transcription.whisper_engine.WhisperModel") as mock_cls:
            mock_cls.return_value = MagicMock()
            WhisperEngine(config)
            mock_cls.assert_called_once()
            call_kwargs = mock_cls.call_args
            # Primeiro arg é o nome do modelo
            assert call_kwargs[0][0] == config.get("whisper.model", "base")

    def test_falha_ao_carregar_modelo_levanta_excecao(self, config: Config) -> None:
        with patch(
            "src.transcription.whisper_engine.WhisperModel",
            side_effect=RuntimeError("modelo inválido"),
        ):
            with pytest.raises(RuntimeError):
                WhisperEngine(config)


class TestTranscribe:
    def test_retorna_string(self, config: Config) -> None:
        engine = make_engine(config)
        seg = MagicMock()
        seg.text = "  olá mundo  "
        info = MagicMock()
        info.language = "pt"
        info.duration = 1.0
        engine._model.transcribe.return_value = ([seg], info)

        audio = np.zeros(16000, dtype="int16")
        result = engine.transcribe(audio)
        assert isinstance(result, str)
        assert result == "olá mundo"

    def test_retorna_vazio_para_audio_vazio(self, config: Config) -> None:
        engine = make_engine(config)
        result = engine.transcribe(np.array([], dtype="int16"))
        assert result == ""
        engine._model.transcribe.assert_not_called()

    def test_multiplos_segmentos_concatenados(self, config: Config) -> None:
        engine = make_engine(config)
        seg1, seg2 = MagicMock(), MagicMock()
        seg1.text = "bom"
        seg2.text = "dia"
        info = MagicMock()
        info.language = "pt"
        info.duration = 2.0
        engine._model.transcribe.return_value = ([seg1, seg2], info)

        audio = np.zeros(16000, dtype="int16")
        result = engine.transcribe(audio)
        assert result == "bom dia"

    def test_retorna_vazio_em_excecao(self, config: Config) -> None:
        engine = make_engine(config)
        engine._model.transcribe.side_effect = RuntimeError("erro interno")
        audio = np.zeros(16000, dtype="int16")
        result = engine.transcribe(audio)
        assert result == ""

    def test_usa_vad_filter(self, config: Config) -> None:
        engine = make_engine(config)
        info = MagicMock()
        info.language = "pt"
        info.duration = 1.0
        engine._model.transcribe.return_value = ([], info)

        audio = np.zeros(16000, dtype="int16")
        engine.transcribe(audio)

        _, kwargs = engine._model.transcribe.call_args
        assert kwargs.get("vad_filter") is True


class TestToFloat32:
    def test_int16_normalizado(self) -> None:
        audio = np.array([0, 32767, -32768], dtype="int16")
        result = WhisperEngine._to_float32(audio)
        assert result.dtype == np.float32
        assert abs(result[1] - 1.0) < 0.001
        assert abs(result[2] - (-1.0)) < 0.001

    def test_float32_retorna_sem_alteracao(self) -> None:
        audio = np.array([0.5, -0.5], dtype="float32")
        result = WhisperEngine._to_float32(audio)
        assert result.dtype == np.float32
        np.testing.assert_array_equal(result, audio)


class TestListAvailableModels:
    def test_retorna_lista_nao_vazia(self) -> None:
        models = WhisperEngine.list_available_models()
        assert isinstance(models, list)
        assert "base" in models
        assert "small" in models


class TestLoadModelAuto:
    def test_auto_device_sem_torch_usa_cpu(self, config: Config) -> None:
        with patch("src.transcription.whisper_engine.WhisperModel") as mock_cls:
            mock_cls.return_value = MagicMock()
            with patch.dict("sys.modules", {"torch": None}):
                WhisperEngine._load_model("base", "auto", "auto")
            _, kwargs = mock_cls.call_args
            assert kwargs["device"] == "cpu"

    def test_compute_type_auto_cpu_usa_int8(self, config: Config) -> None:
        with patch("src.transcription.whisper_engine.WhisperModel") as mock_cls:
            mock_cls.return_value = MagicMock()
            with patch.dict("sys.modules", {"torch": None}):
                WhisperEngine._load_model("base", "auto", "auto")
            _, kwargs = mock_cls.call_args
            assert kwargs["compute_type"] == "int8"
