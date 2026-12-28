#!/usr/bin/env python3
"""StudyLoop desktop app — modern dark UI, tkinter only.
录音 + 课件 + 板书 → 笔记 / 待办 / 复习卡。录音本地转写，不出电脑。"""
import json
import os
import threading
import tkinter as tk
import urllib.request
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

import studyloop as core

VERSION = "v0.2.0"
REPO = "tianzhenyu516-alt/studyloop"
CONFIG = Path.home() / ".studyloop.json"
BG, CARD, CARD2 = "#111318", "#1B1E26", "#232733"
FG, MUTED, ACCENT = "#F2F4F8", "#9AA3B2", "#7CFC9A"
FONT = "Microsoft YaHei UI"


def label(parent, text, size=11, bold=False, color=FG, **kw):
    return tk.Label(parent, text=text, bg=kw.pop("bg", parent.cget("bg")),
                    fg=color, font=(FONT, size, "bold" if bold else "normal"), **kw)


def button(parent, text, command, primary=False, **kw):
    return tk.Button(parent, text=text, command=command, relief="flat", bd=0, highlightthickness=0,
                     cursor="hand2", padx=16, pady=8, font=(FONT, 11, "bold" if primary else "normal"),
                     bg=ACCENT if primary else CARD2, fg="#16181D" if primary else FG,
                     activebackground=ACCENT if primary else "#2C3140",
                     activeforeground="#16181D" if primary else FG, **kw)


def entry(parent, var, width=None, show=""):
    e = tk.Entry(parent, textvariable=var, show=show, relief="flat", bd=0, highlightthickness=0,
                 bg="#0D0F13", fg=FG, insertbackground=FG, font=(FONT, 11))
    if width:
        e.config(width=width)
    return e


def card(parent, title=None):
    c = tk.Frame(parent, bg=CARD, padx=18, pady=16,
                 highlightbackground="#262B38", highlightthickness=1)
    if title:
        label(c, title, 12, True).pack(anchor="w", pady=(0, 10))
    return c


def check_update(parent, status_var):
    status_var.set("正在检查更新…")

    def work():
        try:
            req = urllib.request.Request(
                f"https://api.github.com/repos/{REPO}/releases/latest",
                headers={"Accept": "application/vnd.github+json", "User-Agent": "StudyLoop"})
            with urllib.request.urlopen(req, timeout=8) as r:
                data = json.load(r)
            tag = data.get("tag_name", "")
            url = data.get("html_url", f"https://github.com/{REPO}/releases")
            if tag and tag != VERSION:
                parent.after(0, lambda: (status_var.set(f"有新版本 {tag}（当前 {VERSION}）"),
                                         messagebox.askyesno("检查更新", f"发现新版本 {tag}，打开下载页？")
                                         and webbrowser.open(url)))
            else:
                parent.after(0, lambda: status_var.set(f"已是最新版本 {VERSION}"))
        except Exception:
            parent.after(0, lambda: status_var.set("检查失败：无网络或 GitHub 暂时不可达，不影响使用"))

    threading.Thread(target=work, daemon=True).start()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"StudyLoop {VERSION} — 录音变笔记")
        self.geometry("1040x720")
        self.minsize(900, 600)
        self.configure(bg=BG)
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TCombobox", fieldbackground="#0D0F13", background=CARD2,
                        foreground=FG, arrowcolor=FG, borderwidth=0, font=(FONT, 11))
        self.audio = tk.StringVar()
        self.slides = tk.StringVar()
        self.title_var = tk.StringVar(value="课堂笔记")
        self.model_var = tk.StringVar(value="small")
        cfg = {}
        if CONFIG.exists():
            try:
                cfg = json.loads(CONFIG.read_text())
            except Exception:
                cfg = {}
        self.api_key = tk.StringVar(value=cfg.get("api_key", ""))
        self.base_url = tk.StringVar(value=cfg.get("base_url", "https://api.deepseek.com/v1"))
        self.llm_model = tk.StringVar(value=cfg.get("llm_model", "deepseek-chat"))
        self.board_files = []
        self.update_status = tk.StringVar(value=f"当前版本 {VERSION}")
        self.pages, self.nav_btns = {}, {}
        self._build()
        self.show_page("home")

    def _build(self):
        nav = tk.Frame(self, bg="#0D0F13", width=190)
        nav.pack(side="left", fill="y")
        nav.pack_propagate(False)
        label(nav, "学", 26, True, ACCENT, bg="#0D0F13").pack(pady=(26, 2))
        label(nav, "StudyLoop", 13, True, bg="#0D0F13").pack()
        label(nav, "录音变笔记", 10, color=MUTED, bg="#0D0F13").pack(pady=(2, 24))
        for key, text in [("home", "主页"), ("convert", "转换"), ("settings", "设置"), ("about", "关于")]:
            b = tk.Button(nav, text=text, command=lambda k=key: self.show_page(k),
                          relief="flat", bd=0, highlightthickness=0, cursor="hand2", anchor="w",
                          padx=22, pady=11, font=(FONT, 12), bg="#0D0F13", fg=MUTED,
                          activebackground=CARD, activeforeground=FG)
            b.pack(fill="x", padx=12, pady=2)
            self.nav_btns[key] = b
        label(nav, VERSION, 10, color=MUTED, bg="#0D0F13").pack(side="bottom", pady=16)

        self.content = tk.Frame(self, bg=BG)
        self.content.pack(side="left", fill="both", expand=True)
        for key in ("home", "convert", "settings", "about"):
            page = tk.Frame(self.content, bg=BG, padx=28, pady=24)
            page.place(relx=0, rely=0, relwidth=1, relheight=1)
            self.pages[key] = page
        self._page_home(self.pages["home"])
        self._page_convert(self.pages["convert"])
        self._page_settings(self.pages["settings"])
        self._page_about(self.pages["about"])

    def show_page(self, key):
        self.pages[key].tkraise()
        for k, b in self.nav_btns.items():
            b.config(bg=CARD if k == key else "#0D0F13",
                     fg=ACCENT if k == key else MUTED)

    def _header(self, page, title, sub):
        label(page, title, 20, True).pack(anchor="w")
        label(page, sub, 11, color=MUTED).pack(anchor="w", pady=(4, 18))

    def _page_home(self, page):
        self._header(page, "课堂录音，变成能复习的笔记",
                     "录音本地转写不出电脑，只有转写文本送大模型整理。")
        c = card(page, "流程")
        c.pack(fill="x", pady=6)
        for t in ("1. 选录音（可选课件 PDF、板书照片）",
                  "2. 本地 Whisper 转写，带时间戳",
                  "3. 大模型纠错结构化：知识点、考点、待办",
                  "4. 导出 Markdown 笔记 + Anki 复习卡 TSV"):
            label(c, t, 11, color=MUTED, bg=CARD).pack(anchor="w", pady=3)
        c2 = card(page, "隐私")
        c2.pack(fill="x", pady=6)
        label(c2, "录音只在你电脑上转写，不上传。第一次运行会下载转写模型（约 500MB），之后离线可用。",
              11, color=MUTED, bg=CARD).pack(anchor="w")
        button(page, "去转换 →", lambda: self.show_page("convert"), primary=True).pack(anchor="w", pady=16)

    def _file_row(self, parent, title, var, types):
        row = tk.Frame(parent, bg=CARD); row.pack(fill="x", pady=5)
        label(row, title, 11, bg=CARD).pack(side="left")
        entry(row, var).pack(side="left", fill="x", expand=True, padx=12, ipady=7)
        button(row, "选择…", lambda: self._pick(var, types)).pack(side="left")

    def _page_convert(self, page):
        self._header(page, "转换", "选好材料，点开始。输出到 ~/StudyLoop输出/标题/。")
        c = card(page, "材料")
        c.pack(fill="x", pady=6)
        self._file_row(c, "录音文件", self.audio,
                       [("音频", "*.mp3 *.m4a *.wav *.flac"), ("全部文件", "*.*")])
        self._file_row(c, "课件 PDF", self.slides,
                       [("PDF", "*.pdf"), ("全部文件", "*.*")])
        row = tk.Frame(c, bg=CARD); row.pack(fill="x", pady=5)
        label(row, "板书照片", 11, bg=CARD).pack(side="left")
        self.board_label = label(row, "未选择（可选，可多选）", 11, color=MUTED, bg=CARD)
        self.board_label.pack(side="left", fill="x", expand=True, padx=12)
        button(row, "选择…", self._pick_board).pack(side="left")
        row2 = tk.Frame(c, bg=CARD); row2.pack(fill="x", pady=5)
        label(row2, "标题", 11, bg=CARD).pack(side="left")
        entry(row2, self.title_var, width=26).pack(side="left", padx=12, ipady=7)
        label(row2, "转写模型", 11, bg=CARD).pack(side="left", padx=(12, 6))
        ttk.Combobox(row2, textvariable=self.model_var,
                     values=["tiny", "base", "small", "medium", "large-v3"],
                     state="readonly", width=12).pack(side="left")
        self.run_btn = button(page, "开始生成笔记", self._run, primary=True)
        self.run_btn.pack(anchor="w", pady=14)
        c2 = card(page, "日志 / 结果")
        c2.pack(fill="both", expand=True, pady=6)
        self.log = scrolledtext.ScrolledText(c2, wrap="word", relief="flat", bd=0, highlightthickness=0,
                                             bg="#0D0F13", fg=FG, insertbackground=FG,
                                             font=(FONT, 11))
        self.log.pack(fill="both", expand=True)

    def _page_settings(self, page):
        self._header(page, "设置", "大模型只接收转写文本。任意 OpenAI 兼容接口都行。")
        c = card(page, "大模型接口")
        c.pack(fill="x", pady=6)
        for text, var, show in [("API Key", self.api_key, "*"),
                                ("接口地址", self.base_url, ""),
                                ("模型名", self.llm_model, "")]:
            row = tk.Frame(c, bg=CARD); row.pack(fill="x", pady=6)
            label(row, text, 11, bg=CARD).pack(side="left")
            entry(row, var, show=show).pack(side="left", fill="x", expand=True, padx=(12, 0), ipady=7)
        label(page, "点「开始生成笔记」时自动保存到 ~/.studyloop.json。",
              10, color=MUTED).pack(anchor="w", pady=10)

    def _page_about(self, page):
        self._header(page, "关于", "StudyLoop — 录音 + 课件 + 板书 → 笔记 / 待办 / 复习卡。")
        c = card(page, "版本")
        c.pack(fill="x", pady=6)
        label(c, f"当前版本：{VERSION}", 12, bg=CARD).pack(anchor="w")
        label(c, f"开源仓库：github.com/{REPO}", 11, color=MUTED, bg=CARD).pack(anchor="w", pady=(6, 12))
        button(c, "检查更新", lambda: check_update(self, self.update_status), primary=True).pack(anchor="w")
        tk.Label(c, textvariable=self.update_status, bg=CARD, fg=MUTED,
                 font=(FONT, 11)).pack(anchor="w", pady=(10, 0))

    # ---------- actions ----------
    def _initial_dir(self):
        for p in (Path.home() / "Desktop", Path.home() / "Documents", Path.home()):
            if p.exists():
                return str(p)
        return str(Path.home())

    def _pick(self, var, types):
        p = filedialog.askopenfilename(parent=self, initialdir=self._initial_dir(), filetypes=types)
        if p:
            var.set(p)

    def _pick_board(self):
        ps = filedialog.askopenfilenames(
            parent=self, initialdir=self._initial_dir(),
            filetypes=[("图片", "*.jpg *.jpeg *.png"), ("全部文件", "*.*")])
        if ps:
            self.board_files = list(ps)
            self.board_label.config(
                text=f"已选 {len(ps)} 张：" + "、".join(Path(p).name for p in ps), fg=ACCENT)

    def _say(self, msg):
        # called from worker thread: marshal to UI thread
        self.after(0, lambda: (self.log.insert("end", msg + "\n"), self.log.see("end")))

    def _run(self):
        if not self.audio.get():
            messagebox.showwarning("StudyLoop", "先选录音文件", parent=self)
            return
        CONFIG.write_text(json.dumps({"api_key": self.api_key.get(), "base_url": self.base_url.get(),
                                      "llm_model": self.llm_model.get()}))
        os.environ.update(LLM_API_KEY=self.api_key.get(), LLM_BASE_URL=self.base_url.get(),
                          LLM_MODEL=self.llm_model.get())
        self.run_btn.config(state="disabled", text="生成中…")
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
            if cards:
                (out / "flashcards.tsv").write_text(cards, encoding="utf-8")
            self._say(f"\n完成！文件在：{out}\n\n{notes}")
        except SystemExit as e:
            self._say(f"出错：{e}")
        except Exception as e:
            self._say(f"出错：{e}")
        finally:
            self.after(0, lambda: self.run_btn.config(state="normal", text="开始生成笔记"))


if __name__ == "__main__":
    App().mainloop()
