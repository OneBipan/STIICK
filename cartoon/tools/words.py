#!/usr/bin/env python3
"""Word timings for the narration (faster-whisper small.en, word_timestamps, no initial_prompt) -> words.json
[{w, s, e}] in upstream's format, plus a check that the heard words match the script.
  python cartoon/tools/words.py build/voice/voice.wav projects/<name>/project.json
"""
import difflib, json, os, re, sys
from faster_whisper import WhisperModel
wav, proj = sys.argv[1], sys.argv[2]
m = WhisperModel("small.en", device="cpu", compute_type="int8")
segs, _ = m.transcribe(wav, word_timestamps=True, language="en", beam_size=5)
W = [dict(w=w.word.strip(), s=round(w.start, 3), e=round(w.end, 3)) for s in segs for w in s.words]
json.dump(W, open(os.path.join(os.path.dirname(wav), "words.json"), "w"), indent=0)
norm = lambda s: re.sub(r"[^a-z0-9 ]", "", s.lower().replace("-", " ")).split()
ref = norm(" ".join(json.load(open(proj, encoding="utf-8"))["script"])); hyp = norm(" ".join(w["w"] for w in W))
bad = [(op, " ".join(ref[i:j]), " ".join(hyp[k:l])) for op, i, j, k, l in difflib.SequenceMatcher(None, ref, hyp, autojunk=False).get_opcodes() if op != "equal"]
print("words heard", len(hyp), "script", len(ref), "mismatches", len(bad))
for b in bad: print("  ", b)
