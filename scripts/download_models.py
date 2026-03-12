"""Pré-download do modelo Whisper antes de rodar o app.

Uso:
    poetry run python scripts/download_models.py
    poetry run python scripts/download_models.py --model small
"""

import argparse
import logging
import sys
from pathlib import Path

# Garante que o root do projeto está no path
sys.path.insert(0, str(Path(__file__).parent.parent))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

MODELS = ["tiny", "base", "small", "medium", "large-v2", "large-v3"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Baixa modelos Whisper localmente.")
    parser.add_argument(
        "--model",
        default="base",
        choices=MODELS,
        help="Modelo a baixar (padrão: base)",
    )
    args = parser.parse_args()

    logger.info("Baixando modelo Whisper '%s'...", args.model)
    logger.info("Isso pode levar alguns minutos na primeira vez.")

    try:
        from faster_whisper import WhisperModel
        WhisperModel(args.model, device="cpu", compute_type="int8")
        logger.info("Modelo '%s' baixado e pronto para uso.", args.model)
    except Exception as e:
        logger.error("Falha ao baixar modelo: %s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
