"""Renders a shot list (module with SHOTS = [(t0, t1, fn), ...]) with the toon-story-studio engine.
usage: python render_shots.py <engine_dir> <project_dir> <module> <out_dir> [k N]
  without k N: every frame -> <out>/video.mp4 (+ stills, timing.json)
  with k N   : card dealing, frames k, k+N, ... -> <out>/frames/f_<n>.png (joined later by join_frames.sh)"""
import os, sys, time, json, subprocess, importlib, platform
E, R, MOD, OUT = sys.argv[1:5]
K, N = (int(sys.argv[5]), int(sys.argv[6])) if len(sys.argv) > 6 else (None, None)
E, R, OUT = os.path.abspath(E), os.path.abspath(R), os.path.abspath(OUT)
os.environ['TOON_PROJECT'] = R; os.chdir(R)
sys.path[0:0] = [E, os.path.join(R, 'shots')]
t0 = time.time(); import film, numpy as np, cv2; t_imp = time.time() - t0
m = importlib.import_module(MOD); FPS = film.FPS
S = m.SHOTS; NF = int(round(S[-1][1] * FPS))
def frame(n):
    T = n / FPS
    for a, b, fn in S:
        if a <= T < b or (fn is S[-1][2] and T >= a):
            t = T - a; return fn(T, t, t / (b - a)).out()
os.makedirs(OUT, exist_ok=True)
todo = list(range(NF)) if K is None else list(range(K, NF, N))
STILL = {int(round(x * FPS)) for x in getattr(m, 'STILLS', [0.4, 1.4, 2.4, 3.4, 4.0, 5.2])}
times = []; p = None
if K is None:
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1920x1080', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'slow', '-crf', '15',
                          '-tune', 'animation', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', os.path.join(OUT, 'video.mp4')], stdin=subprocess.PIPE)
else:
    os.makedirs(os.path.join(OUT, 'frames'), exist_ok=True)
for n in todo:
    a = time.time(); im = frame(n); times.append(time.time() - a)
    if p: p.stdin.write(np.ascontiguousarray(im).tobytes())
    else: cv2.imwrite(os.path.join(OUT, 'frames', 'f_%05d.png' % n), cv2.cvtColor(im, cv2.COLOR_RGB2BGR))
    if n in STILL: cv2.imwrite(os.path.join(OUT, 'still_%05d.png' % n), cv2.cvtColor(im, cv2.COLOR_RGB2BGR))
if p: p.stdin.close(); assert p.wait() == 0
cpu = next((l.split(':', 1)[1].strip() for l in open('/proc/cpuinfo') if l.startswith('model name')), platform.processor())
info = dict(frames=len(todo), total_frames=NF, fps=FPS, import_s=round(t_imp, 2), first_frame_s=round(times[0], 2), s_per_frame=round(sum(times[1:]) / max(1, len(times) - 1), 3),
            max_frame_s=round(max(times), 2), cpu=cpu, shard=K, shards=N)
json.dump(info, open(os.path.join(OUT, 'timing.json'), 'w'), indent=1); print(json.dumps(info))
