"""Testes para o módulo TextInjector."""

from pathlib import Path
from unittest.mock import MagicMock, patch, call

import pytest

from src.utils.config import Config
from src.utils.injector import TextInjector


@pytest.fixture
def config(tmp_path: Path) -> Config:
    return Config(config_path=tmp_path / "config.json")


@pytest.fixture
def injector(config: Config) -> TextInjector:
    return TextInjector(config)


class TestTextInjectorInit:
    def test_metodo_padrao_e_clipboard(self, injector: TextInjector) -> None:
        assert injector._method == "clipboard"

    def test_atalho_padrao_e_ctrl_v(self, injector: TextInjector) -> None:
        assert injector._paste_shortcut == "ctrl+v"

    def test_config_customizada(self, tmp_path: Path) -> None:
        config = Config(config_path=tmp_path / "config.json")
        config.set("injector.paste_shortcut", "ctrl+shift+v")
        inj = TextInjector(config)
        assert inj._paste_shortcut == "ctrl+shift+v"


class TestInject:
    def test_texto_vazio_e_ignorado(self, injector: TextInjector) -> None:
        with patch.object(injector, "_inject_via_clipboard") as mock:
            injector.inject("")
            mock.assert_not_called()

    def test_texto_valido_chama_clipboard(self, injector: TextInjector) -> None:
        with patch.object(injector, "_inject_via_clipboard") as mock:
            injector.inject("olá mundo")
            mock.assert_called_once_with("olá mundo")

    def test_excecao_interna_nao_propaga(self, injector: TextInjector) -> None:
        with patch.object(
            injector, "_inject_via_clipboard", side_effect=RuntimeError("falha")
        ):
            injector.inject("texto")  # não deve levantar exceção


class TestInjectViaClipboard:
    def test_copia_texto_para_clipboard(self, injector: TextInjector) -> None:
        injector._paste_delay = 0
        with patch("pyperclip.copy") as mock_copy, \
             patch("pyperclip.paste", return_value="anterior"), \
             patch("pyautogui.hotkey"):
            injector._inject_via_clipboard("novo texto")
            mock_copy.assert_any_call("novo texto")

    def test_restaura_clipboard_anterior(self, injector: TextInjector) -> None:
        injector._paste_delay = 0
        copies = []
        with patch("pyperclip.copy", side_effect=copies.append), \
             patch("pyperclip.paste", return_value="conteúdo anterior"), \
             patch("pyautogui.hotkey"):
            injector._inject_via_clipboard("novo texto")

        assert copies[0] == "novo texto"
        assert copies[-1] == "conteúdo anterior"

    def test_restaura_clipboard_mesmo_com_excecao(self, injector: TextInjector) -> None:
        injector._paste_delay = 0
        copies = []
        with patch("pyperclip.copy", side_effect=copies.append), \
             patch("pyperclip.paste", return_value="anterior"), \
             patch("pyautogui.hotkey", side_effect=RuntimeError("erro ao colar")):
            with pytest.raises(RuntimeError):
                injector._inject_via_clipboard("texto")

        # clipboard deve ser restaurado mesmo com erro
        assert "anterior" in copies


class TestSendPaste:
    def test_envia_hotkey_ctrl_v(self, injector: TextInjector) -> None:
        with patch("pyautogui.hotkey") as mock_hotkey:
            injector._send_paste()
            mock_hotkey.assert_called_once_with("ctrl", "v")

    def test_envia_hotkey_customizada(self, tmp_path: Path) -> None:
        config = Config(config_path=tmp_path / "config.json")
        config.set("injector.paste_shortcut", "ctrl+shift+v")
        inj = TextInjector(config)
        with patch("pyautogui.hotkey") as mock_hotkey:
            inj._send_paste()
            mock_hotkey.assert_called_once_with("ctrl", "shift", "v")


class TestGetClipboard:
    def test_retorna_conteudo_do_clipboard(self) -> None:
        with patch("pyperclip.paste", return_value="texto no clipboard"):
            result = TextInjector._get_clipboard()
            assert result == "texto no clipboard"

    def test_retorna_vazio_em_excecao(self) -> None:
        with patch("pyperclip.paste", side_effect=Exception("erro")):
            result = TextInjector._get_clipboard()
            assert result == ""


class TestSetClipboard:
    def test_define_conteudo_do_clipboard(self) -> None:
        with patch("pyperclip.copy") as mock_copy:
            TextInjector._set_clipboard("novo")
            mock_copy.assert_called_once_with("novo")

    def test_ignora_excecao(self) -> None:
        with patch("pyperclip.copy", side_effect=Exception("erro")):
            TextInjector._set_clipboard("texto")  # não deve levantar exceção
