"""Testes para o módulo Config."""

import json
import pytest
from pathlib import Path
from src.utils.config import Config, DEFAULT_CONFIG


@pytest.fixture
def tmp_config(tmp_path: Path) -> Config:
    """Retorna uma instância de Config usando um diretório temporário."""
    config_path = tmp_path / "config.json"
    return Config(config_path=config_path)


class TestConfigInit:
    def test_cria_arquivo_se_nao_existe(self, tmp_path: Path) -> None:
        config_path = tmp_path / "config.json"
        assert not config_path.exists()
        Config(config_path=config_path)
        assert config_path.exists()

    def test_valores_padrao_aplicados(self, tmp_config: Config) -> None:
        assert tmp_config.get("hotkey") == DEFAULT_CONFIG["hotkey"]
        assert tmp_config.get("audio.sample_rate") == DEFAULT_CONFIG["audio"]["sample_rate"]

    def test_carrega_arquivo_existente(self, tmp_path: Path) -> None:
        config_path = tmp_path / "config.json"
        config_path.write_text(json.dumps({"hotkey": "f9"}), encoding="utf-8")
        config = Config(config_path=config_path)
        assert config.get("hotkey") == "f9"

    def test_arquivo_json_invalido_usa_padrao(self, tmp_path: Path) -> None:
        config_path = tmp_path / "config.json"
        config_path.write_text("{ invalid json }", encoding="utf-8")
        config = Config(config_path=config_path)
        assert config.get("hotkey") == DEFAULT_CONFIG["hotkey"]


class TestConfigGet:
    def test_get_chave_simples(self, tmp_config: Config) -> None:
        assert tmp_config.get("hotkey") == DEFAULT_CONFIG["hotkey"]

    def test_get_chave_aninhada(self, tmp_config: Config) -> None:
        assert tmp_config.get("audio.sample_rate") == 16000

    def test_get_chave_inexistente_retorna_default(self, tmp_config: Config) -> None:
        assert tmp_config.get("nao.existe", "fallback") == "fallback"

    def test_get_chave_inexistente_sem_default_retorna_none(self, tmp_config: Config) -> None:
        assert tmp_config.get("nao.existe") is None


class TestConfigSet:
    def test_set_chave_simples(self, tmp_config: Config) -> None:
        tmp_config.set("hotkey", "f9")
        assert tmp_config.get("hotkey") == "f9"

    def test_set_chave_aninhada(self, tmp_config: Config) -> None:
        tmp_config.set("audio.sample_rate", 44100)
        assert tmp_config.get("audio.sample_rate") == 44100

    def test_set_persiste_no_disco(self, tmp_path: Path) -> None:
        config_path = tmp_path / "config.json"
        config = Config(config_path=config_path)
        config.set("hotkey", "f9")
        # Recarregar de disco
        config2 = Config(config_path=config_path)
        assert config2.get("hotkey") == "f9"

    def test_set_nao_apaga_outras_chaves(self, tmp_config: Config) -> None:
        original_rate = tmp_config.get("audio.sample_rate")
        tmp_config.set("audio.channels", 2)
        assert tmp_config.get("audio.sample_rate") == original_rate


class TestConfigMerge:
    def test_merge_preserva_chaves_ausentes_no_override(self) -> None:
        defaults = {"a": 1, "b": {"c": 2, "d": 3}}
        overrides = {"b": {"c": 99}}
        result = Config._merge(defaults, overrides)
        assert result["a"] == 1
        assert result["b"]["c"] == 99
        assert result["b"]["d"] == 3

    def test_merge_override_chave_simples(self) -> None:
        defaults = {"x": "old"}
        overrides = {"x": "new"}
        result = Config._merge(defaults, overrides)
        assert result["x"] == "new"


class TestConfigGetSection:
    def test_get_section_retorna_dict(self, tmp_config: Config) -> None:
        section = tmp_config.get_section("audio")
        assert isinstance(section, dict)
        assert "sample_rate" in section

    def test_get_section_inexistente_retorna_dict_vazio(self, tmp_config: Config) -> None:
        assert tmp_config.get_section("nao_existe") == {}
