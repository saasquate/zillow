# 🎙️ Zillow

Alternativa local e gratuita ao Willow AI. Pressione uma tecla, fale, e o texto aparece onde seu cursor estiver — tudo processado localmente, sem APIs pagas.

## ✨ Funcionalidades

- **Hotkey global** — aciona o microfone de qualquer janela (Control direito)
- **Transcrição local** com Whisper (via faster-whisper)
- **Pós-processamento** com Ollama (LLM local) — desativado por padrão
- **Injeção automática** de texto no cursor ativo
- **System tray** com ícone e menu de configurações
- **100% offline** — nenhum dado sai da sua máquina

---

## 🖥️ Pré-requisitos

- Windows 10/11
- **Python 3.12.x** instalado no Windows
- **Poetry** instalado no Windows
- [Ollama](https://ollama.com/download) instalado no Windows (opcional — pós-processamento desativado por padrão)
- Microfone funcionando
- ~500 MB de espaço em disco (modelo Whisper `base`)
- 8 GB RAM mínimo (16 GB recomendado)

---

## 🚀 Instalação

### 1. Instalar Python 3.12

Baixe em [python.org](https://www.python.org/downloads/) e marque **"Add Python to PATH"** durante a instalação.

### 2. Instalar Poetry

```powershell
(Invoke-WebRequest -Uri https://install.python-poetry.org -UseBasicParsing).Content | python -
```

Reinicie o PowerShell após a instalação.

### 3. Entrar na pasta do projeto

```powershell
cd C:\caminho\para\zillow
```

### 4. Instalar dependências

```powershell
poetry install
```

### 5. Baixar modelo Whisper

```powershell
poetry run python scripts/download_models.py
```

### 6. Executar

```powershell
poetry run python main.py
```

---

## ⚙️ Configuração

O arquivo `config.json` é criado automaticamente na primeira execução em `%USERPROFILE%\.config\zillow\config.json`.

Valores padrão:

```json
{
  "hotkey": "ctrl_r",
  "audio": {
    "sample_rate": 16000,
    "channels": 1,
    "silence_threshold": 500,
    "silence_duration": 1.5
  },
  "whisper": {
    "model": "base",
    "language": null,
    "device": "auto",
    "compute_type": "auto"
  },
  "ollama": {
    "enabled": false,
    "base_url": "http://localhost:11434",
    "model": "llama3"
  },
  "injector": {
    "method": "clipboard"
  }
}
```

### Modelos Whisper disponíveis

| Modelo   | Tamanho | Qualidade  | Velocidade  |
|----------|---------|------------|-------------|
| `tiny`   | ~75 MB  | ⭐⭐        | ⚡⚡⚡⚡      |
| `base`   | ~145 MB | ⭐⭐⭐       | ⚡⚡⚡        |
| `small`  | ~480 MB | ⭐⭐⭐⭐      | ⚡⚡          |
| `medium` | ~1.5 GB | ⭐⭐⭐⭐⭐     | ⚡            |

> Recomendado para começar: `base`

---

## 🗂️ Estrutura do Projeto

```
zillow/
├── main.py                        # Ponto de entrada
├── pyproject.toml                 # Dependências e config do Poetry
├── poetry.toml                    # .venv dentro do projeto
├── CLAUDE.md                      # Instruções para o Claude Code
├── README.md
├── src/
│   ├── audio/
│   │   └── recorder.py            # Captura de áudio via microfone
│   ├── transcription/
│   │   └── whisper_engine.py      # Wrapper do faster-whisper
│   ├── llm/
│   │   └── ollama_client.py       # Comunicação com Ollama
│   ├── ui/
│   │   └── tray.py                # Ícone na system tray
│   └── utils/
│       ├── config.py              # Gerenciamento de configurações
│       ├── hotkey.py              # Hotkeys globais
│       └── injector.py            # Injeção de texto no cursor
├── tests/
│   ├── test_config.py
│   └── test_recorder.py
└── scripts/
    └── download_models.py         # Pré-download dos modelos Whisper
```

---

## 🔄 Fluxo de Funcionamento

```
[Control direito pressionado]
        ↓
[AudioRecorder grava áudio do microfone]
        ↓
[Silêncio detectado → gravação encerrada]
        ↓
[WhisperEngine transcreve localmente]
        ↓
[TextInjector cola o texto no cursor ativo]
```

---

## 🧩 Estado do Desenvolvimento

| Módulo | Status |
|--------|--------|
| `src/utils/config.py` | ✅ Implementado e testado |
| `src/audio/recorder.py` | ✅ Implementado e testado |
| `src/transcription/whisper_engine.py` | 🔲 Pendente |
| `src/utils/hotkey.py` | 🔲 Pendente |
| `src/utils/injector.py` | 🔲 Pendente |
| `src/ui/tray.py` | 🔲 Pendente |
| `main.py` | 🔲 Pendente |

---

## 🛠️ Desenvolvimento

```powershell
# Rodar testes
poetry run pytest

# Verificar estilo de código
poetry run ruff check .

# Verificar tipos
poetry run mypy src/
```

---

## 🐛 Troubleshooting

**Microfone não detectado**
```powershell
poetry run python -c "import sounddevice; print(sounddevice.query_devices())"
```

**Erro ao instalar dependências no Windows**

Algumas libs (como `pyautogui`) podem precisar do Visual C++ Redistributable. Baixe em [aka.ms/vs/17/release/vc_redist.x64.exe](https://aka.ms/vs/17/release/vc_redist.x64.exe).

**Ollama não conecta**
```powershell
curl http://localhost:11434/api/tags
```

---

## 📄 Licença

MIT License
