# How produce works

```
projects/<p>/video.json + script.json
        │
        ▼  plan job (1 machine, ~5-8 min)
tools/plan.py ─ Kokoro TTS per line ─► build/voice.wav
              ─ faster-whisper (small.en) word timings ─► build/words.json
              ─ scenes start on their first line, actions on their words ─► build/timeline.json
              ─ captions (one line, grouped at punctuation/pauses) ─► build/captions.srt
              ─ sound cues (auto SFX + sfx actions) ─► build/cues.json
audio/auto_score.py ─ procedural music bed + SFX + voice, ducking under words, LUFS target, true-peak limit ─► build/audio/mix.wav
        │  artifact plan-<p>
        ▼  render job × J (J ≤ 20, ≥ 15 frames each)
tools/remotion.mjs render --from A --to B  (src/ composition "Video", Chrome headless shell, gl=swangle)
  └ each part's frame count is checked (ffprobe nb_read_packets)
        │  artifacts part-0 … part-(J-1)
        ▼  final job
check + decode every part, sum = N frames → concat → setpts=N/(fps·TB) re-time → x264
mux mix.wav (AAC 192k, padded/trimmed to the picture) → verify frames again → EBU R128 loudness → contact sheet
        │
        ▼  artifact final-<p>   (draft-<p> with preview=yes)
```

## CI fixes carried over from the fork (all proven on GitHub-hosted runners)
- **swangle**: Chrome runs with `gl: "swangle"` (ANGLE over SwiftShader), the only GL that works on CPU runners.
- **ffmpeg**: static BtbN build first (`.github/actions/setup-ffmpeg`), apt with a timeout as a fallback
  (one apt mirror once stalled for 27 minutes). The static build has no glob input, so stills sheets use
  numbered sequences.
- **frame counts**: every part, the joined video and the final MP4 are counted; a mismatch fails the run.
- **setpts re-time on join**: concat-copy leaves timestamp gaps at the joins, so the join re-times every
  frame to N/fps once.
- **spaCy plug-in**: `spacy-curated-transformers` (pulled by misaki) breaks on current torch at import time
  (`torch.jit.script`), so it is uninstalled after the audio requirements; kokoro only needs the small model.
- **torch CPU wheels** keep the audio install small; model downloads are cached (`~/.cache/huggingface`).

## Runs
- A dispatched run can sit "queued" for a few minutes before it starts; that is normal.
- With `jobs=20` and a 30 s video each machine renders about 45 frames; most of the wall time is machine
  setup (Node, Chrome) rather than rendering.
