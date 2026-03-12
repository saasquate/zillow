"""Gerenciamento de configurações do Zillow."""

import copy
import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

DEFAULT_CONFIG: dict[str, Any] = {
    "hotkey": "ctrl_r",
    "audio": {
        "sample_rate": 16000,
        "channels": 1,
        "dtype": "int16",
        "silence_threshold": 500,
        "silence_duration": 1.5,
        "device": None,
    },
    "whisper": {
        "model": "base",
        "language": None,
        "device": "auto",
        "compute_type": "auto",
    },
    "ollama": {
        "enabled": False,
        "base_url": "http://localhost:11434",
        "model": "llama3",
    },
    "injector": {
        "method": "clipboard",
        "paste_shortcut": "ctrl+v",
    },
    "ui": {
        "show_notifications": True,
    },
}

CONFIG_PATH = Path.home() / ".config" / "zillow" / "config.json"


class Config:
    """Gerencia configurações persistidas em JSON.

    Carrega configurações de um arquivo JSON, aplicando valores padrão
    para chaves ausentes. Todas as leituras e escritas passam por esta classe.
    """

    def __init__(self, config_path: Path = CONFIG_PATH) -> None:
        self._path = config_path
        self._data: dict[str, Any] = {}
        self._load()

    def _load(self) -> None:
        """Carrega o arquivo de configuração, criando-o com valores padrão se não existir."""
        if self._path.exists():
            try:
                with self._path.open("r", encoding="utf-8") as f:
                    stored = json.load(f)
                self._data = self._merge(DEFAULT_CONFIG, stored)
                logger.debug("Configuração carregada de %s", self._path)
            except (json.JSONDecodeError, OSError) as e:
                logger.warning("Erro ao ler config (%s), usando padrões: %s", self._path, e)
                self._data = dict(DEFAULT_CONFIG)
        else:
            self._data = copy.deepcopy(DEFAULT_CONFIG)
            self._save()
            logger.info("Arquivo de configuração criado em %s", self._path)

    def _save(self) -> None:
        """Persiste as configurações no disco."""
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2, ensure_ascii=False)
        except OSError as e:
            logger.error("Falha ao salvar configuração: %s", e)

    @staticmethod
    def _merge(defaults: dict[str, Any], overrides: dict[str, Any]) -> dict[str, Any]:
        """Mescla recursivamente `overrides` sobre `defaults`."""
        result = copy.deepcopy(defaults)
        for key, value in overrides.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = Config._merge(result[key], value)
            else:
                result[key] = value
        return result

    def get(self, key: str, default: Any = None) -> Any:
        """Retorna o valor de uma chave, com suporte a notação de ponto.

        Exemplos:
            config.get("audio.sample_rate")  → 16000
            config.get("whisper.model")       → "base"
        """
        parts = key.split(".")
        value: Any = self._data
        for part in parts:
            if not isinstance(value, dict) or part not in value:
                return default
            value = value[part]
        return value

    def set(self, key: str, value: Any) -> None:
        """Define o valor de uma chave e persiste no disco.

        Suporta notação de ponto para chaves aninhadas:
            config.set("audio.sample_rate", 44100)
        """
        parts = key.split(".")
        target = self._data
        for part in parts[:-1]:
            if part not in target or not isinstance(target[part], dict):
                target[part] = {}
            target = target[part]
        target[parts[-1]] = value
        self._save()
        logger.debug("Config atualizado: %s = %r", key, value)

    def get_section(self, section: str) -> dict[str, Any]:
        """Retorna uma seção inteira da configuração como dicionário.

        Exemplo:
            config.get_section("audio")  → {"sample_rate": 16000, ...}
        """
        value = self._data.get(section, {})
        return value if isinstance(value, dict) else {}

    @property
    def path(self) -> Path:
        """Caminho do arquivo de configuração."""
        return self._path
