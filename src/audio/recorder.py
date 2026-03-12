"""Captura de áudio do microfone."""

import logging
import threading
from collections import deque
from typing import Callable

import numpy as np
import sounddevice as sd

from src.utils.config import Config

logger = logging.getLogger(__name__)

# Tipo do callback chamado ao finalizar a gravação
OnRecordingDone = Callable[[np.ndarray], None]


class AudioRecorder:
    """Grava áudio do microfone em uma thread separada.

    O método `start()` inicia a captura; `stop()` encerra e devolve
    o áudio gravado via callback. A detecção de silêncio pode encerrar
    a gravação automaticamente.
    """

    def __init__(self, config: Config) -> None:
        self._sample_rate: int = config.get("audio.sample_rate", 16000)
        self._channels: int = config.get("audio.channels", 1)
        self._silence_threshold: int = config.get("audio.silence_threshold", 500)
        self._silence_duration: float = config.get("audio.silence_duration", 1.5)
        self._device: int | None = config.get("audio.device", None)

        self._frames: list[np.ndarray] = []
        self._lock = threading.Lock()
        self._recording = False
        self._stream: sd.InputStream | None = None

        # Fila circular para detecção de silêncio
        silence_frames = int(self._silence_duration * self._sample_rate / 1024)
        self._recent_rms: deque[float] = deque(maxlen=max(silence_frames, 1))

    # ------------------------------------------------------------------
    # API pública
    # ------------------------------------------------------------------

    @property
    def is_recording(self) -> bool:
        return self._recording

    @property
    def sample_rate(self) -> int:
        return self._sample_rate

    def start(self, on_done: OnRecordingDone | None = None) -> None:
        """Inicia a gravação do microfone.

        Args:
            on_done: Callback chamado com o array numpy quando a gravação
                     é encerrada por silêncio. Não é chamado quando `stop()`
                     é invocado manualmente.
        """
        if self._recording:
            logger.warning("Gravação já em andamento — ignorado")
            return

        self._frames = []
        self._recent_rms.clear()
        self._recording = True
        self._on_done = on_done

        try:
            self._stream = sd.InputStream(
                samplerate=self._sample_rate,
                channels=self._channels,
                dtype="int16",
                blocksize=1024,
                callback=self._audio_callback,
                device=self._device,
            )
            self._stream.start()
            logger.info("Gravação iniciada (sample_rate=%d Hz)", self._sample_rate)
        except sd.PortAudioError as e:
            self._recording = False
            logger.error("Falha ao abrir stream de áudio: %s", e)
            raise

    def stop(self) -> np.ndarray:
        """Encerra a gravação e retorna o áudio capturado como array numpy.

        Returns:
            Array de shape (N,) com amostras int16. Array vazio se nada
            foi gravado.
        """
        if not self._recording:
            logger.warning("stop() chamado sem gravação ativa")
            return np.array([], dtype="int16")

        self._recording = False
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None

        audio = self._combine_frames()
        logger.info("Gravação encerrada: %.2f s capturados", len(audio) / self._sample_rate)
        return audio

    @staticmethod
    def list_devices() -> str:
        """Retorna uma string com os dispositivos de áudio disponíveis."""
        return str(sd.query_devices())

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _audio_callback(
        self,
        indata: np.ndarray,
        frames: int,
        time: object,
        status: sd.CallbackFlags,
    ) -> None:
        """Chamado pelo sounddevice a cada bloco de áudio capturado."""
        if status:
            logger.warning("Status do stream de áudio: %s", status)

        if not self._recording:
            return

        chunk = indata.copy().flatten()

        with self._lock:
            self._frames.append(chunk)

        rms = float(np.sqrt(np.mean(chunk.astype(np.float32) ** 2)))
        self._recent_rms.append(rms)

        if self._silence_detected():
            logger.debug("Silêncio detectado — encerrando gravação automaticamente")
            audio = self.stop()
            if self._on_done is not None and len(audio) > 0:
                self._on_done(audio)

    def _silence_detected(self) -> bool:
        """Retorna True se a janela recente está abaixo do limiar de silêncio."""
        if len(self._recent_rms) < self._recent_rms.maxlen:  # type: ignore[arg-type]
            return False
        return all(rms < self._silence_threshold for rms in self._recent_rms)

    def _combine_frames(self) -> np.ndarray:
        """Combina os frames capturados em um único array."""
        with self._lock:
            frames = list(self._frames)
        if not frames:
            return np.array([], dtype="int16")
        return np.concatenate(frames).astype("int16")
