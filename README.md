# Audio Aprimorado

Aplicativo de computador para melhorar gravações de voz em arquivos WAV, com uma cadeia de processamento inspirada em ferramentas como o Adobe Podcast: redução de ruído, filtro passa-alta, compressão, realce de presença, de-esser, limiter e normalização de loudness.

> **Importante:** este projeto não usa serviços da Adobe nem IA na nuvem. O processamento é local e determinístico, pensado para entregar uma melhora rápida em vozes, especialmente narrações e podcasts.

## Recursos

- Interface desktop em Tkinter, sem dependências obrigatórias externas.
- CLI para automação em lote.
- Processamento local de WAV PCM mono ou estéreo.
- Presets: `podcast`, `leve` e `forte`.
- Exportação em WAV com sufixo `_aprimorado`.

## Instalação para desenvolvimento

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

## Como abrir o aplicativo desktop

```bash
python -m audio_aprimorado.app
```

Também é possível abrir pelo script instalado:

```bash
audio-aprimorado --gui
```

## Como usar pela linha de comando

```bash
audio-aprimorado entrada.wav -o saida_aprimorada.wav --preset podcast
```

Opções úteis:

```bash
audio-aprimorado entrada.wav --preset forte --target-dbfs -16
```

## Formatos suportados

A versão inicial foca em arquivos `.wav` PCM de 16, 24 ou 32 bits. Para MP3/M4A, converta antes para WAV usando uma ferramenta como FFmpeg:

```bash
ffmpeg -i voz.mp3 voz.wav
```

## O que o tratamento faz

1. Converte o áudio para ponto flutuante interno.
2. Estima o piso de ruído em janelas de baixa energia.
3. Aplica gate/expansão suave para reduzir ruído entre falas.
4. Remove graves indesejados com passa-alta.
5. Usa compressão dinâmica para voz mais presente.
6. Reduz sibilância com de-esser simples.
7. Realça presença de fala.
8. Aplica limiter e normaliza para o alvo configurado.

## Limitações conhecidas

- Não separa múltiplos falantes nem remove reverberação pesada como modelos de IA treinados para isso.
- Não processa vídeo diretamente.
- O foco inicial é voz falada; música pode soar artificial com presets fortes.
