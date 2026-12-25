#!/usr/bin/env python3
"""StudyLoop desktop app: recording + slides + board photos -> notes/todos/flashcards."""
import json, os, threading, tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

import studyloop as core

CONFIG = Path.home() / ".studyloop.json"

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("StudyLoop — 录音变笔记")
        self.geometry("860x640")
        self.audio = tk.StringVar(); self.slides = tk.StringVar()
        self.title_var = tk.StringVar(value="课堂笔记")
        self.model_var = tk.StringVar(value="small")
        cfg = json.loads(CONFIG.read_text()) if CONFIG.exists() else {}
        self.api_key = tk.StringVar(value=cfg.get("api_key", ""))
        self.base_url = tk.StringVar(value=cfg.get("base_url", "https://api.deepseek.com/v1"))
        self.llm_model = tk.StringVar(value=cfg.get("llm_model", "deepseek-chat"))
        self.board_files = []
        self._build()

    def _row(self, label, var, cmd):
        f = ttk.Frame(self); f.pack(fill="x", padx=12, pady=4)
        ttk.Label(f, text=label, width=14).pack(side="left")
        ttk.Entry(f, textvariable=var).pack(side="left", fill="x", expand=True)
        ttk.Button(f, text="选择…", command=cmd).pack(side="left", padx=6)

    def _build(self):
        ttk.Label(self, text="录音 + 课件 + 板书 → 笔记 / 待办 / 复习卡", font=("", 14, "bold")).pack(pady=10)
        self._row("录音文件", self.audio, lambda: self._pick(self.audio, [("音频", "*.mp3 *.m4a *.wav *.flac")]))
        self._row("课件 PDF", self.slides, lambda: self._pick(self.slides, [("PDF", "*.pdf")]))
        f = ttk.Frame(self); f.pack(fill="x", padx=12, pady=4)
        ttk.Label(f, text="板书照片", width=14).pack(side="left")
        self.board_label = ttk.Label(f, text="未选择（可选）"); self.board_label.pack(side="left", fill="x", expand=True)
        ttk.Button(f, text="选择…", command=self._pick_board).pack(side="left", padx=6)
        f = ttk.Frame(self); f.pack(fill="x", padx=12, pady=4)
        ttk.Label(f, text="标题", width=14).pack(side="left")
        ttk.Entry(f, textvariable=self.title_var, width=30).pack(side="left")
        ttk.Label(f, text=" 转写模型 ").pack(side="left")
        ttk.Combobox(f, textvariable=self.model_var, values=["tiny", "base", "small", "medium", "large-v3"], width=10).pack(side="left")
        ttk.Label(self, text="大模型设置（只送转写文本，录音不出电脑）").pack(pady=(10, 2))
        for label, var, show in [("API Key", self.api_key, "*"), ("接口地址", self.base_url, ""), ("模型名", self.llm_model, "")]:
            f = ttk.Frame(self); f.pack(fill="x", padx=12, pady=2)
            ttk.Label(f, text=label, width=14).pack(side="left")
            ttk.Entry(f, textvariable=var, show=show).pack(side="left", fill="x", expand=True)
        self.run_btn = ttk.Button(self, text="开始生成笔记", command=self._run)
        self.run_btn.pack(pady=10)
        self.log = scrolledtext.ScrolledText(self, height=18)
        self.log.pack(fill="both", expand=True, padx=12, pady=6)

    def _pick(self, var, types):
        p = filedialog.askopenfilename(filetypes=types)
        if p: var.set(p)

    def _pick_board(self):
        ps = filedialog.askopenfilenames(filetypes=[("图片", "*.jpg *.jpeg *.png")])
        self.board_files = list(ps)
        self.board_label.config(text=f"已选 {len(ps)} 张" if ps else "未选择（可选）")

    def _say(self, msg):
        self.log.insert("end", msg + "\n"); self.log.see("end"); self.update_idletasks()

    def _run(self):
        if not self.audio.get():
            messagebox.showwarning("StudyLoop", "先选录音文件"); return
        CONFIG.write_text(json.dumps({"api_key": self.api_key.get(), "base_url": self.base_url.get(),
                                      "llm_model": self.llm_model.get()}))
        os.environ.update(LLM_API_KEY=self.api_key.get(), LLM_BASE_URL=self.base_url.get(),
                          LLM_MODEL=self.llm_model.get())
        self.run_btn.config(state="disabled")
        threading.Thread(target=self._work, daemon=True).start()

    def _work(self):
        try:
            self._say("本地转写中（首次会下载模型，请稍等）…")
            transcript = core.transcribe(Path(self.audio.get()), self.model_var.get())
            slides = core.pdf_text(Path(self.slides.get())) if self.slides.get() else ""
            prompt = (core.PROMPT.format(title=self.title_var.get())
                      + f"\n\n--- 转写文本 ---\n{transcript[:60000]}"
                      + (f"\n\n--- 课件文本 ---\n{slides[:30000]}" if slides else ""))
            self._say("大模型整理中…")
            notes = core.call_llm(prompt, [Path(p) for p in self.board_files])
            out = Path.home() / "StudyLoop输出" / self.title_var.get()
            out.mkdir(parents=True, exist_ok=True)
            (out / "transcript.txt").write_text(transcript, encoding="utf-8")
            (out / "notes.md").write_text(notes, encoding="utf-8")
            cards = core.split_flashcards(notes)
            if cards: (out / "flashcards.tsv").write_text(cards, encoding="utf-8")
            self._say(f"\n完成！文件在：{out}\n\n{notes}")
        except SystemExit as e:
            self._say(f"出错：{e}")
        except Exception as e:
            self._say(f"出错：{e}")
        finally:
            self.run_btn.config(state="normal")

if __name__ == "__main__":
    App().mainloop()
