# CLAUDE.md — Instruções para o Claude Code

Este arquivo guia o Claude Code no desenvolvimento do **Zillow**.

---

## 🎯 O que é este projeto

Alternativa local ao Willow AI: o usuário pressiona uma hotkey, fala, e o texto é transcrito e injetado no cursor ativo. Tudo roda localmente — sem APIs pagas.

## 🖥️ Ambiente de Desenvolvimento

- **SO:** Windows 11
- **Pasta do projeto:** `C:\Users\<usuario>\zillow` (ou caminho escolhido)
- **Python:** 3.12.x (instalado no Windows)
- **Gerenciador de pacotes:** Poetry
- **Ambiente virtual:** `.venv` (dentro do projeto)
- **Ollama:** Roda no Windows, acessível via `http://localhost:11434`
- **Terminal:** PowerShell ou CMD (o Claude Code roda via WSL, mas os comandos do projeto rodam no Windows)

### Comandos essenciais no Windows (PowerShell)

```powershell
# Ativar o ambiente virtual
.venv\Scripts\Activate.ps1

# Rodar o app
poetry run python main.py

# Instalar uma nova dependência
poetry add <pacote>

# Instalar dependência de dev
poetry add --group dev <pacote>

# Rodar testes
poetry run pytest

# Checar estilo
poetry run ruff check .
```

> **Nota:** O Claude Code é executado via WSL, mas os comandos do projeto devem ser rodados
> no Windows (PowerShell/CMD) para que microfone, hotkeys e injeção de texto funcionem corretamente.

---

## 🏗️ Arquitetura

```
main.py → ZillowApp (classe principal)
  ├── HotkeyManager  (src/utils/hotkey.py)                — detecta hotkey global
  ├── AudioRecorder  (src/audio/recorder.py)              — captura microfone
  ├── WhisperEngine  (src/transcription/whisper_engine.py) — transcreve áudio
  ├── OllamaClient   (src/llm/ollama_client.py)           — pós-processa texto
  ├── TextInjector   (src/utils/injector.py)              — cola no cursor
  └── TrayApp        (src/ui/tray.py)                     — ícone na system tray
```

---

## 🔧 Stack

| Componente | Lib | Versão |
|---|---|---|
| Transcrição STT | `faster-whisper` | ^1.0.3 |
| LLM local | `Ollama` (API REST) | — |
| Hotkeys globais | `pynput` | ^1.7.6 |
| Captura de áudio | `sounddevice` | ^0.4.6 |
| System tray | `pystray` + `Pillow` | ^0.19.5 |
| Injeção de texto | `pyperclip` + `pyautogui` | — |
| Testes | `pytest` + `pytest-cov` | ^8.2.0 |
| Linting | `ruff` | ^0.4.4 |
| Tipos | `mypy` | ^1.10.0 |

---

## ✅ Convenções de Código

- Sempre use `logging` — nunca `print()` no código de produção
- Cada módulo tem responsabilidade única (Single Responsibility)
- Erros devem ser capturados e logados — o app **nunca** deve crashar silenciosamente
- Configurações sempre passam pelo `Config` — nunca hardcode valores
- Threads sempre como `daemon=True` para encerrar junto com o app principal
- Type hints em todas as funções públicas
- Docstrings em classes e métodos públicos

## 🚫 O que NÃO fazer

- Não chamar APIs externas (OpenAI, Anthropic, etc.) — tudo local
- Não usar `time.sleep()` em threads principais
- Não modificar `config.json` diretamente — usar `Config.set()`
- Não commitar `config.json`, `.venv/` ou modelos baixados
- Não usar `requirements.txt` — o projeto usa Poetry (`pyproject.toml`)

---

## ⚠️ Particularidades do Windows

- **Microfone:** Acessado diretamente via PortAudio/WASAPI. Verificar dispositivos com `python -c "import sounddevice; print(sounddevice.query_devices())"`.
- **Hotkeys globais:** `pynput` funciona nativamente no Windows sem configuração extra.
- **Injeção de texto:** `pyautogui` e `pyperclip` interagem diretamente com apps Windows.
- **System tray:** `pystray` funciona nativamente no Windows.
- **Ollama:** Disponível em `http://localhost:11434`.
- **Permissões:** Em alguns casos, rodar como administrador pode ser necessário para captura de hotkeys globais.

---

## 📋 Próximos passos sugeridos

1. Configurar Python 3.12 + Poetry no Windows e instalar dependências
2. Verificar acesso ao microfone: `python -c "import sounddevice; print(sounddevice.query_devices())"`
3. Testar transcrição com `scripts/download_models.py`
4. Validar conexão com Ollama: `curl http://localhost:11434/api/tags`
5. Testar injeção de texto em diferentes apps Windows
6. Implementar tela de configurações (tkinter ou webview)
7. Adicionar histórico de transcrições (SQLite)
8. Suporte a modo toggle (pressiona pra gravar, pressiona de novo pra parar)
