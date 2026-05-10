"""Tkinter desktop application for Audio Aprimorado."""

from __future__ import annotations

from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .processing import PRESETS, default_output_path, enhance_file


class AudioAprimoradoApp(tk.Tk):
    """Small desktop UI for local podcast-style audio enhancement."""

    def __init__(self) -> None:
        super().__init__()
        self.title("Audio Aprimorado")
        self.geometry("680x420")
        self.minsize(620, 380)

        self.input_path = tk.StringVar()
        self.output_path = tk.StringVar()
        self.preset = tk.StringVar(value="podcast")
        self.status = tk.StringVar(value="Selecione um WAV para começar.")
        self.progress = tk.DoubleVar(value=0)
        self._messages: queue.Queue[tuple[str, str]] = queue.Queue()

        self._build_ui()
        self.after(100, self._poll_messages)

    def _build_ui(self) -> None:
        root = ttk.Frame(self, padding=24)
        root.pack(fill="both", expand=True)
        root.columnconfigure(1, weight=1)

        title = ttk.Label(root, text="Audio Aprimorado", font=("TkDefaultFont", 22, "bold"))
        title.grid(row=0, column=0, columnspan=3, sticky="w")

        subtitle = ttk.Label(
            root,
            text=(
                "Tratamento local para voz: redução de ruído, compressão, "
                "presença, de-esser e normalização."
            ),
            wraplength=600,
        )
        subtitle.grid(row=1, column=0, columnspan=3, sticky="w", pady=(8, 24))

        ttk.Label(root, text="Entrada WAV").grid(row=2, column=0, sticky="w")
        ttk.Entry(root, textvariable=self.input_path).grid(
            row=2, column=1, sticky="ew", padx=8
        )
        ttk.Button(root, text="Escolher...", command=self._choose_input).grid(
            row=2, column=2, sticky="e"
        )

        ttk.Label(root, text="Saída WAV").grid(row=3, column=0, sticky="w", pady=(12, 0))
        ttk.Entry(root, textvariable=self.output_path).grid(
            row=3, column=1, sticky="ew", padx=8, pady=(12, 0)
        )
        ttk.Button(root, text="Salvar como...", command=self._choose_output).grid(
            row=3, column=2, sticky="e", pady=(12, 0)
        )

        ttk.Label(root, text="Preset").grid(row=4, column=0, sticky="w", pady=(18, 0))
        preset_box = ttk.Combobox(
            root,
            textvariable=self.preset,
            values=sorted(PRESETS),
            state="readonly",
        )
        preset_box.grid(row=4, column=1, sticky="w", padx=8, pady=(18, 0))

        help_text = ttk.Label(
            root,
            text=(
                "Leve preserva naturalidade, Podcast equilibra voz e ruído, "
                "Forte prioriza impacto em gravações problemáticas."
            ),
            wraplength=560,
        )
        help_text.grid(row=5, column=0, columnspan=3, sticky="w", pady=(10, 0))

        self.process_button = ttk.Button(
            root, text="Aprimorar áudio", command=self._start_processing
        )
        self.process_button.grid(row=6, column=0, columnspan=3, pady=(30, 10))

        self.progressbar = ttk.Progressbar(root, variable=self.progress, mode="indeterminate")
        self.progressbar.grid(
            row=7, column=0, columnspan=3, sticky="ew", pady=(4, 8)
        )
        ttk.Label(root, textvariable=self.status).grid(
            row=8, column=0, columnspan=3, sticky="w"
        )

        footer = ttk.Label(
            root,
            text="Dica: para MP3/M4A, converta para WAV antes de processar.",
            foreground="#555555",
        )
        footer.grid(row=9, column=0, columnspan=3, sticky="w", pady=(24, 0))

    def _choose_input(self) -> None:
        filename = filedialog.askopenfilename(
            title="Escolha um arquivo WAV",
            filetypes=[("Arquivos WAV", "*.wav"), ("Todos os arquivos", "*.*")],
        )
        if not filename:
            return
        self.input_path.set(filename)
        if not self.output_path.get():
            self.output_path.set(str(default_output_path(filename)))

    def _choose_output(self) -> None:
        filename = filedialog.asksaveasfilename(
            title="Salvar áudio aprimorado",
            defaultextension=".wav",
            filetypes=[("Arquivos WAV", "*.wav")],
        )
        if filename:
            self.output_path.set(filename)

    def _start_processing(self) -> None:
        input_name = self.input_path.get().strip()
        output_name = self.output_path.get().strip()
        if not input_name:
            messagebox.showwarning("Entrada obrigatória", "Escolha um arquivo WAV.")
            return
        if not output_name:
            output_name = str(default_output_path(input_name))
            self.output_path.set(output_name)

        self.process_button.configure(state="disabled")
        self.progress.set(0)
        self.status.set("Processando áudio localmente...")
        self.progressbar.start(12)

        thread = threading.Thread(
            target=self._process_worker,
            args=(Path(input_name), Path(output_name), self.preset.get()),
            daemon=True,
        )
        thread.start()

    def _process_worker(self, input_path: Path, output_path: Path, preset: str) -> None:
        try:
            enhance_file(input_path, output_path, PRESETS[preset])
        except Exception as exc:  # noqa: BLE001 - show desktop-friendly error message.
            self._messages.put(("error", str(exc)))
            return
        self._messages.put(("done", str(output_path)))

    def _poll_messages(self) -> None:
        try:
            kind, payload = self._messages.get_nowait()
        except queue.Empty:
            self.after(100, self._poll_messages)
            return

        self.progressbar.stop()
        self.process_button.configure(state="normal")
        if kind == "done":
            self.status.set(f"Concluído: {payload}")
            messagebox.showinfo("Áudio aprimorado", f"Arquivo salvo em:\n{payload}")
        else:
            self.status.set("Não foi possível processar o arquivo.")
            messagebox.showerror("Erro no processamento", payload)
        self.after(100, self._poll_messages)


def main() -> None:
    app = AudioAprimoradoApp()
    app.mainloop()


if __name__ == "__main__":
    main()
