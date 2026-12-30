# StudyLoop

**Lecture recording + slides + board photos → structured notes, todos and flashcards.**

录音 + 课件 PDF + 板书照片 → 结构化笔记 + 待办 + Anki 复习卡。
录音在本地转写（faster-whisper），不出电脑；只有转写文本送大模型纠错结构化。

## Why / 为什么
Free transcription tools stop at text. Students need the *study artifacts*:
notes organized by topic, homework/deadlines caught automatically, and
flashcards ready for Anki. StudyLoop closes that loop, locally and free.

免费转写工具只给文本，学生真正要的是学习产物：按知识点整理的笔记、
自动抓出的作业与截止日期、能直接导入 Anki 的复习卡。

## Download / 下载
Windows / macOS / Linux builds are on the Releases page — download and run, no unzip needed:
https://github.com/tianzhenyu516-alt/studyloop/releases/latest

三个平台的包都在发布页，下载就能开，不用解压，也不用去 Actions 页找。

## Run from source / 源码运行
```bash
pip install -r requirements.txt
python app.py          # desktop GUI
# or CLI:
export LLM_API_KEY=...            # any OpenAI-compatible endpoint
export LLM_BASE_URL=https://api.deepseek.com/v1
export LLM_MODEL=deepseek-chat
python studyloop.py lecture.m4a --slides week3.pdf --board board1.jpg --title "PID 控制"
```

Output: `notes.md`, `flashcards.tsv` (Anki), `transcript.txt`.

## Privacy / 隐私
Audio never leaves your machine. Only transcript text (and board photos you
choose) go to the LLM endpoint *you* configure.

## License
MIT
