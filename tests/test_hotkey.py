"""Testes para o módulo HotkeyManager."""

import threading
from pathlib import Path
from unittest.mock import MagicMock, patch, call

import pytest
from pynput import keyboard

from src.utils.config import Config
from src.utils.hotkey import HotkeyManager, _KEY_MAP


@pytest.fixture
def config(tmp_path: Path) -> Config:
    return Config(config_path=tmp_path / "config.json")


@pytest.fixture
def manager(config: Config) -> HotkeyManager:
    return HotkeyManager(config)


class TestHotkeyManagerInit:
    def test_nao_esta_rodando_ao_criar(self, manager: HotkeyManager) -> None:
        assert not manager.is_running

    def test_hotkey_padrao_e_ctrl_r(self, config: Config) -> None:
        manager = HotkeyManager(config)
        assert manager._hotkey == keyboard.Key.ctrl_r

    def test_hotkey_customizada(self, tmp_path: Path) -> None:
        config = Config(config_path=tmp_path / "config.json")
        config.set("hotkey", "f9")
        manager = HotkeyManager(config)
        assert manager._hotkey == keyboard.Key.f9

    def test_hotkey_desconhecida_usa_ctrl_r(self, tmp_path: Path) -> None:
        config = Config(config_path=tmp_path / "config.json")
        config.set("hotkey", "tecla_invalida")
        manager = HotkeyManager(config)
        assert manager._hotkey == keyboard.Key.ctrl_r


class TestHotkeyManagerStart:
    def test_start_inicia_listener(self, manager: HotkeyManager) -> None:
        mock_listener = MagicMock()
        mock_listener.is_alive.return_value = True
        with patch("src.utils.hotkey.keyboard.Listener", return_value=mock_listener):
            manager.start()
            mock_listener.start.assert_called_once()
            assert manager.is_running

    def test_start_duplo_e_ignorado(self, manager: HotkeyManager) -> None:
        mock_listener = MagicMock()
        mock_listener.is_alive.return_value = True
        with patch("src.utils.hotkey.keyboard.Listener", return_value=mock_listener):
            manager.start()
            manager.start()
            assert mock_listener.start.call_count == 1

    def test_listener_e_daemon(self, manager: HotkeyManager) -> None:
        mock_listener = MagicMock()
        mock_listener.is_alive.return_value = True
        with patch("src.utils.hotkey.keyboard.Listener", return_value=mock_listener):
            manager.start()
            assert mock_listener.daemon is True


class TestHotkeyManagerStop:
    def test_stop_encerra_listener(self, manager: HotkeyManager) -> None:
        mock_listener = MagicMock()
        mock_listener.is_alive.return_value = True
        with patch("src.utils.hotkey.keyboard.Listener", return_value=mock_listener):
            manager.start()
            manager.stop()
            mock_listener.stop.assert_called_once()
            assert manager._listener is None

    def test_stop_sem_start_nao_falha(self, manager: HotkeyManager) -> None:
        manager.stop()  # não deve levantar exceção


class TestHandlePress:
    def test_callback_chamado_ao_pressionar_hotkey(self, manager: HotkeyManager) -> None:
        cb = MagicMock()
        manager._on_press_cb = cb
        manager._handle_press(keyboard.Key.ctrl_r)
        cb.assert_called_once()

    def test_callback_nao_chamado_para_outra_tecla(self, manager: HotkeyManager) -> None:
        cb = MagicMock()
        manager._on_press_cb = cb
        manager._handle_press(keyboard.Key.f1)
        cb.assert_not_called()

    def test_repeticao_de_press_ignorada(self, manager: HotkeyManager) -> None:
        cb = MagicMock()
        manager._on_press_cb = cb
        manager._handle_press(keyboard.Key.ctrl_r)
        manager._handle_press(keyboard.Key.ctrl_r)  # segundo press ignorado
        assert cb.call_count == 1

    def test_excecao_no_callback_nao_propaga(self, manager: HotkeyManager) -> None:
        manager._on_press_cb = MagicMock(side_effect=RuntimeError("boom"))
        # não deve levantar exceção
        manager._handle_press(keyboard.Key.ctrl_r)

    def test_sem_callback_nao_falha(self, manager: HotkeyManager) -> None:
        manager._on_press_cb = None
        manager._handle_press(keyboard.Key.ctrl_r)


class TestHandleRelease:
    def test_callback_chamado_ao_soltar_hotkey(self, manager: HotkeyManager) -> None:
        cb = MagicMock()
        manager._on_release_cb = cb
        manager._pressed = True
        manager._handle_release(keyboard.Key.ctrl_r)
        cb.assert_called_once()

    def test_pressed_resetado_apos_release(self, manager: HotkeyManager) -> None:
        manager._pressed = True
        manager._handle_release(keyboard.Key.ctrl_r)
        assert not manager._pressed

    def test_callback_nao_chamado_para_outra_tecla(self, manager: HotkeyManager) -> None:
        cb = MagicMock()
        manager._on_release_cb = cb
        manager._handle_release(keyboard.Key.f1)
        cb.assert_not_called()

    def test_excecao_no_callback_nao_propaga(self, manager: HotkeyManager) -> None:
        manager._on_release_cb = MagicMock(side_effect=RuntimeError("boom"))
        manager._pressed = True
        manager._handle_release(keyboard.Key.ctrl_r)


class TestPressReleaseFlow:
    def test_fluxo_press_release_completo(self, manager: HotkeyManager) -> None:
        press_cb = MagicMock()
        release_cb = MagicMock()
        manager._on_press_cb = press_cb
        manager._on_release_cb = release_cb

        manager._handle_press(keyboard.Key.ctrl_r)
        manager._handle_release(keyboard.Key.ctrl_r)
        manager._handle_press(keyboard.Key.ctrl_r)

        assert press_cb.call_count == 2
        assert release_cb.call_count == 1


class TestAvailableHotkeys:
    def test_retorna_lista_com_ctrl_r(self) -> None:
        keys = HotkeyManager.available_hotkeys()
        assert "ctrl_r" in keys
        assert "f9" in keys

    def test_retorna_lista_nao_vazia(self) -> None:
        assert len(HotkeyManager.available_hotkeys()) > 0


class TestResolveKey:
    def test_resolve_todas_as_chaves_do_mapa(self) -> None:
        for name, expected_key in _KEY_MAP.items():
            assert HotkeyManager._resolve_key(name) == expected_key

    def test_chave_invalida_retorna_ctrl_r(self) -> None:
        assert HotkeyManager._resolve_key("nao_existe") == keyboard.Key.ctrl_r
