"""Command-line interface for Audio Aprimorado."""

from __future__ import annotations

import argparse
from pathlib import Path

from .processing import EnhancementSettings, PRESETS, default_output_path, enhance_file


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="audio-aprimorado",
        description="Aprimore voz em arquivos WAV com tratamento local estilo podcast.",
    )
    parser.add_argument("input", nargs="?", help="Arquivo WAV de entrada.")
    parser.add_argument("-o", "--output", help="Arquivo WAV de saída.")
    parser.add_argument(
        "--preset",
        choices=sorted(PRESETS),
        default="podcast",
        help="Intensidade do tratamento.",
    )
    parser.add_argument(
        "--target-dbfs",
        type=float,
        help="Volume RMS alvo em dBFS. Substitui o valor do preset.",
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="Abre a interface desktop em vez de processar pela CLI.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.gui:
        from .app import main as gui_main

        gui_main()
        return 0

    if not args.input:
        parser.error("informe um arquivo WAV ou use --gui")

    input_path = Path(args.input)
    output_path = Path(args.output) if args.output else default_output_path(input_path)
    preset = PRESETS[args.preset]
    settings = preset
    if args.target_dbfs is not None:
        settings = EnhancementSettings(
            noise_reduction=preset.noise_reduction,
            compression=preset.compression,
            presence=preset.presence,
            de_esser=preset.de_esser,
            target_dbfs=args.target_dbfs,
        )

    enhance_file(input_path, output_path, settings)
    print(f"Arquivo aprimorado salvo em: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
