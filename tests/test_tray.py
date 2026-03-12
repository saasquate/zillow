"""Testes para o módulo TrayApp."""

import threading
from unittest.mock import MagicMock, patch, call

import pytest
from PIL import Image

from src.ui.tray import TrayApp, _build_icon


class TestBuildIcon:
    def test_retorna_imagem_pillow(self) -> None:
        img = _build_icon()
        assert isinstance(img, Image.Image)

    def test_tamanho_correto(self) -> None:
        img = _build_icon(size=64)
        assert img.size == (64, 64)

    def test_cor_azul_em_idle(self) -> None:
        img = _build_icon(size=64, recording=False).convert("RGBA")
        # Centro da imagem deve ter cor azulada
        r, g, b, a = img.getpixel((32, 32))
        assert b > r and b > g

    def test_cor_vermelha_em_gravacao(self) -> None:
        img = _build_icon(size=64, recording=True).convert("RGBA")
        r, g, b, a = img.getpixel((32, 32))
        assert r > b and r > g

    def test_tamanho_customizado(self) -> None:
        img = _build_icon(size=128)
        assert img.size == (128, 128)


class TestTrayAppInit:
    def test_nao_esta_rodando_ao_criar(self) -> None:
        app = TrayApp()
        assert not app.is_running

    def test_aceita_callback_on_quit(self) -> None:
        cb = MagicMock()
        app = TrayApp(on_quit=cb)
        assert app._on_quit is cb


class TestTrayAppStart:
    def test_start_inicia_thread(self) -> None:
        app = TrayApp()
        mock_icon = MagicMock()
        block = threading.Event()
        mock_icon.run = block.wait  # bloqueia até stop() liberar
        with patch("src.ui.tray.Icon", return_value=mock_icon):
            app.start()
            assert app._thread is not None
            assert app._thread.is_alive()
        block.set()  # libera a thread

    def test_start_duplo_e_ignorado(self) -> None:
        app = TrayApp()
        mock_icon = MagicMock()
        block = threading.Event()
        mock_icon.run = block.wait
        with patch("src.ui.tray.Icon", return_value=mock_icon):
            app.start()
            thread1 = app._thread
            app.start()  # deve ser ignorado
            assert app._thread is thread1
        block.set()

    def test_thread_e_daemon(self) -> None:
        app = TrayApp()
        mock_icon = MagicMock()
        with patch("src.ui.tray.Icon", return_value=mock_icon):
            app.start()
            assert app._thread.daemon is True
        app.stop()


class TestTrayAppStop:
    def test_stop_chama_icon_stop(self) -> None:
        app = TrayApp()
        mock_icon = MagicMock()
        with patch("src.ui.tray.Icon", return_value=mock_icon):
            app.start()
            app.stop()
            mock_icon.stop.assert_called_once()

    def test_stop_limpa_referencia_ao_icon(self) -> None:
        app = TrayApp()
        mock_icon = MagicMock()
        with patch("src.ui.tray.Icon", return_value=mock_icon):
            app.start()
            app.stop()
            assert app._icon is None

    def test_stop_sem_start_nao_falha(self) -> None:
        app = TrayApp()
        app.stop()  # não deve levantar exceção


class TestSetRecording:
    def test_atualiza_icone_para_gravando(self) -> None:
        app = TrayApp()
        mock_icon = MagicMock()
        app._icon = mock_icon
        app.set_recording(True)
        assert mock_icon.icon is not None
        assert mock_icon.title == "Zillow — Gravando..."

    def test_atualiza_icone_para_idle(self) -> None:
        app = TrayApp()
        mock_icon = MagicMock()
        app._icon = mock_icon
        app.set_recording(False)
        assert mock_icon.title == "Zillow"

    def test_atualiza_estado_interno(self) -> None:
        app = TrayApp()
        app._icon = MagicMock()
        app.set_recording(True)
        assert app._recording is True
        app.set_recording(False)
        assert app._recording is False

    def test_sem_icon_nao_falha(self) -> None:
        app = TrayApp()
        app.set_recording(True)  # _icon é None, não deve levantar exceção


class TestNotify:
    def test_chama_icon_notify(self) -> None:
        app = TrayApp()
        mock_icon = MagicMock()
        app._icon = mock_icon
        app.notify("Título", "Mensagem")
        mock_icon.notify.assert_called_once_with("Mensagem", "Título")

    def test_sem_icon_nao_falha(self) -> None:
        app = TrayApp()
        app.notify("Título", "Mensagem")  # _icon é None

    def test_excecao_em_notify_nao_propaga(self) -> None:
        app = TrayApp()
        mock_icon = MagicMock()
        mock_icon.notify.side_effect = Exception("não suportado")
        app._icon = mock_icon
        app.notify("T", "M")  # não deve levantar exceção


class TestHandleQuit:
    def test_chama_callback_on_quit(self) -> None:
        cb = MagicMock()
        app = TrayApp(on_quit=cb)
        mock_icon = MagicMock()
        app._icon = mock_icon
        app._handle_quit(mock_icon, MagicMock())
        cb.assert_called_once()

    def test_sem_callback_nao_falha(self) -> None:
        app = TrayApp(on_quit=None)
        mock_icon = MagicMock()
        app._icon = mock_icon
        app._handle_quit(mock_icon, MagicMock())

    def test_excecao_no_callback_nao_propaga(self) -> None:
        app = TrayApp(on_quit=MagicMock(side_effect=RuntimeError("boom")))
        mock_icon = MagicMock()
        app._icon = mock_icon
        app._handle_quit(mock_icon, MagicMock())
