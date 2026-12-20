# Word timings for a narration wav with faster-whisper (word_timestamps) -> words.json [{w,s,e}],
# plus a check that the heard words match the script (prints the mismatch count).
#   python scripts/words.py --wav voice/voice.wav --script projects/<name>/script.txt [--out voice/words.json] [--model small.en] [--lang en]
import argparse, difflib, json, re
ap = argparse.ArgumentParser()
ap.add_argument("--wav", default="voice/voice.wav")
ap.add_argument("--script", default="")
ap.add_argument("--out", default="")
ap.add_argument("--model", default="small.en")
ap.add_argument("--lang", default="en")
a = ap.parse_args()
from faster_whisper import WhisperModel
m = WhisperModel(a.model, device="cpu", compute_type="int8")
segs, _ = m.transcribe(a.wav, word_timestamps=True, language=a.lang, beam_size=5)
W = [dict(w=w.word.strip(), s=round(w.start, 3), e=round(w.end, 3)) for s in segs for w in s.words]
out = a.out or a.wav.rsplit("/", 1)[0] + "/words.json"
json.dump(W, open(out, "w"), indent=0)
if a.script:
    raw = open(a.script, encoding="utf-8").read()
    if re.search(r"^---\s*$", raw, re.M):
        raw = re.split(r"^---\s*$", raw, maxsplit=1, flags=re.M)[1]
    txt = " ".join(l for l in raw.splitlines() if l.strip() and not l.strip().startswith("#"))
    norm = lambda s: re.sub(r"[^a-z0-9 ]", "", s.lower().replace("-", " ")).split()
    ref, hyp = norm(txt), norm(" ".join(w["w"] for w in W))
    sm = difflib.SequenceMatcher(None, ref, hyp)
    bad = [(op, " ".join(ref[i:j]), " ".join(hyp[k:l])) for op, i, j, k, l in sm.get_opcodes() if op != "equal"]
    print("words heard", len(hyp), "script", len(ref), "mismatches", len(bad)); [print(b) for b in bad]
print("wrote", out, len(W), "words")
