#!/usr/bin/env python3
"""StudyLoop prototype: recording + slides + board photos -> notes/todos/flashcards.

Pipeline (validation stage, CLI only):
  audio --(faster-whisper, local)--> transcript
  transcript + slides PDF text + board photos --(LLM)--> structured Markdown
  outputs: notes.md, flashcards.tsv (Anki import), transcript.txt

Privacy story: audio never leaves the machine. Only transcript text (and,
optionally, board photos) go to the LLM endpoint you configure.
No API key configured? --dry-run prints the exact prompt instead.
"""
import argparse, base64, json, os, sys, urllib.request
from pathlib import Path

PROMPT = """你是一名大学生的学习助手。下面是一堂课/一次组会的多模态材料：
- 录音转写文本（可能有识别错误，请结合课件术语纠正，不要编造没讲过的内容）
- 课件 PDF 提取文本（可能为空）
- 板书照片（随消息附上，可能没有）

请输出一份结构化 Markdown 笔记，严格按以下章节：
# {title}
## 一句话总结
## 知识点笔记（按逻辑分节，公式用 LaTeX，关键定义加粗，标注转写中不确定处为 [存疑]）
## 老师强调/考点提示（没有就写“无”）
## 待办事项（作业、截止日期、要查的资料，用 - [ ] 列表；没有就写“无”）
## 复习卡片（每行一张，格式：问题<TAB>答案，5-10 张，只出真正值得背的）

只输出 Markdown 本身，不要解释。"""

def transcribe(audio: Path, model_size: str) -> str:
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit("faster-whisper 未安装：pip install faster-whisper（或用 --transcript 直接喂文本）")
    model = WhisperModel(model_size, device="auto", compute_type="auto")
    segments, _ = model.transcribe(str(audio), language="zh", vad_filter=True)
    lines = []
    for s in segments:
        lines.append(f"[{int(s.start)//60:02d}:{int(s.start)%60:02d}] {s.text.strip()}")
    return "\n".join(lines)

def pdf_text(pdf: Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:
        print("提示：未装 pypdf，跳过课件文本（pip install pypdf）", file=sys.stderr)
        return ""
    return "\n".join((p.extract_text() or "") for p in PdfReader(str(pdf)).pages)

def call_llm(prompt: str, images: list[Path]) -> str:
    base = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1")
    key = os.environ.get("LLM_API_KEY", "")
    model = os.environ.get("LLM_MODEL", "gpt-4o-mini")
    if not key:
        sys.exit("未设置 LLM_API_KEY（任意 OpenAI 兼容接口均可，LLM_BASE_URL/LLM_MODEL 可改）")
    content = [{"type": "text", "text": prompt}]
    for img in images:
        mime = "image/png" if img.suffix.lower() == ".png" else "image/jpeg"
        b64 = base64.b64encode(img.read_bytes()).decode()
        content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": content}]}).encode()
    req = urllib.request.Request(base.rstrip("/") + "/chat/completions", data=body,
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)["choices"][0]["message"]["content"]

def split_flashcards(notes: str) -> str:
    cards, in_cards = [], False
    for line in notes.splitlines():
        if line.startswith("## 复习卡片"):
            in_cards = True; continue
        if in_cards and line.startswith("## "):
            break
        if in_cards and "\t" in line:
            cards.append(line.strip().lstrip("- "))
    return "\n".join(cards)

def main():
    ap = argparse.ArgumentParser(description="录音+课件+板书 -> 笔记/待办/复习卡")
    ap.add_argument("audio", nargs="?", help="录音文件 mp3/m4a/wav")
    ap.add_argument("--transcript", help="已有转写文本，跳过 Whisper")
    ap.add_argument("--slides", help="课件 PDF")
    ap.add_argument("--board", nargs="*", default=[], help="板书照片（可多张）")
    ap.add_argument("--title", default="课堂笔记")
    ap.add_argument("--model", default="small", help="Whisper 模型：tiny/base/small/medium/large-v3")
    ap.add_argument("--out", default="out")
    ap.add_argument("--dry-run", action="store_true", help="只打印将要发送的提示词，不调用大模型")
    a = ap.parse_args()

    if a.transcript:
        transcript = Path(a.transcript).read_text(encoding="utf-8")
    elif a.audio:
        transcript = transcribe(Path(a.audio), a.model)
    else:
        ap.error("需要录音文件或 --transcript")

    slides = pdf_text(Path(a.slides)) if a.slides else ""
    prompt = (PROMPT.format(title=a.title)
              + f"\n\n--- 转写文本 ---\n{transcript[:60000]}"
              + (f"\n\n--- 课件文本 ---\n{slides[:30000]}" if slides else ""))

    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    (out / "transcript.txt").write_text(transcript, encoding="utf-8")
    if a.dry_run:
        print(prompt); print(f"\n[dry-run] 板书照片 {len(a.board)} 张将随消息附上；转写已存 {out}/transcript.txt")
        return
    notes = call_llm(prompt, [Path(p) for p in a.board])
    (out / "notes.md").write_text(notes, encoding="utf-8")
    cards = split_flashcards(notes)
    if cards:
        (out / "flashcards.tsv").write_text(cards, encoding="utf-8")
    print(f"完成：{out}/notes.md" + (f"，复习卡 {len(cards.splitlines())} 张 -> {out}/flashcards.tsv" if cards else ""))

if __name__ == "__main__":
    main()
