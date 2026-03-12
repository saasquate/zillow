"""Transcrição de áudio usando faster-whisper."""

import logging
from pathlib import Path
from typing import Optional

import numpy as np
from faster_whisper import WhisperModel

from src.utils.config import Config

logger = logging.getLogger(__name__)


class WhisperEngine:
    """Wrapper do faster-whisper para transcrição local de áudio.

    Carrega o modelo uma única vez e reutiliza para transcrições subsequentes.
    O modelo é baixado automaticamente na primeira utilização.
    """

    def __init__(self, config: Config) -> None:
        model_name: str = config.get("whisper.model", "base")
        language: Optional[str] = config.get("whisper.language", None)
        device: str = config.get("whisper.device", "auto")
        compute_type: str = config.get("whisper.compute_type", "auto")

        self._language = language or None
        self._model: WhisperModel = self._load_model(model_name, device, compute_type)

    # ------------------------------------------------------------------
    # API pública
    # ------------------------------------------------------------------

    def transcribe(self, audio: np.ndarray, sample_rate: int = 16000) -> str:
        """Transcreve um array de áudio e retorna o texto.

        Args:
            audio: Array numpy com amostras int16 ou float32.
            sample_rate: Taxa de amostragem do áudio (Hz).

        Returns:
            Texto transcrito, ou string vazia se não houver fala.
        """
        if audio is None or len(audio) == 0:
            logger.warning("Áudio vazio recebido para transcrição")
            return ""

        audio_f32 = self._to_float32(audio)

        logger.debug("Iniciando transcrição (%.2f s)", len(audio_f32) / sample_rate)

        try:
            segments, info = self._model.transcribe(
                audio_f32,
                language=self._language,
                beam_size=5,
                vad_filter=True,
            )
            text = " ".join(seg.text.strip() for seg in segments).strip()
            logger.info(
                "Transcrição concluída (idioma=%s, %.2f s): %r",
                info.language,
                info.duration,
                text[:80],
            )
            return text
        except Exception as e:
            logger.error("Erro durante transcrição: %s", e)
            return ""

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    @staticmethod
    def _load_model(model_name: str, device: str, compute_type: str) -> WhisperModel:
        """Carrega o modelo Whisper, resolvendo 'auto' automaticamente."""
        resolved_device = device
        resolved_compute = compute_type

        if device == "auto":
            try:
                import torch  # type: ignore[import]
                resolved_device = "cuda" if torch.cuda.is_available() else "cpu"
            except ImportError:
                resolved_device = "cpu"

        if compute_type == "auto":
            resolved_compute = "float16" if resolved_device == "cuda" else "int8"

        logger.info(
            "Carregando modelo Whisper '%s' (device=%s, compute_type=%s)",
            model_name,
            resolved_device,
            resolved_compute,
        )
        try:
            model = WhisperModel(
                model_name,
                device=resolved_device,
                compute_type=resolved_compute,
            )
            logger.info("Modelo Whisper '%s' carregado com sucesso", model_name)
            return model
        except Exception as e:
            logger.error("Falha ao carregar modelo Whisper '%s': %s", model_name, e)
            raise

    @staticmethod
    def _to_float32(audio: np.ndarray) -> np.ndarray:
        """Converte amostras int16 ou float32 para float32 normalizado [-1.0, 1.0]."""
        if audio.dtype == np.float32:
            return audio
        if audio.dtype == np.int16:
            return audio.astype(np.float32) / 32768.0
        return audio.astype(np.float32)

    @staticmethod
    def list_available_models() -> list[str]:
        """Retorna os nomes dos modelos Whisper disponíveis."""
        return ["tiny", "base", "small", "medium", "large-v2", "large-v3"]

    @staticmethod
    def download_model(model_name: str, cache_dir: Optional[Path] = None) -> None:
        """Pré-baixa um modelo Whisper sem realizar transcrição.

        Args:
            model_name: Nome do modelo (ex: 'base', 'small').
            cache_dir: Diretório de cache (usa o padrão do faster-whisper se None).
        """
        kwargs: dict = {"device": "cpu", "compute_type": "int8"}
        if cache_dir is not None:
            kwargs["download_root"] = str(cache_dir)

        logger.info("Baixando modelo '%s'...", model_name)
        WhisperModel(model_name, **kwargs)
        logger.info("Modelo '%s' baixado com sucesso", model_name)
