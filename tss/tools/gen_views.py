"""Builds the Blender view files for one plate shard.
OneTake-style camera: one smooth spline move (Catmull-Rom through the keys, one global ease, no stop at the middle key),
written as one single-frame view per film frame so the frames can be dealt like cards over N machines.
usage: python gen_views.py <project> <shard> <shards>   -> <project>/views/shard_<k>.json"""
import json, sys, os, math
R, K, N = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
P = json.load(open(os.path.join(R, 'plan.json')))
def cr(p0, p1, p2, p3, t):
    return [0.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (-a + 3 * b - 3 * c + d) * t ** 3) for a, b, c, d in zip(p0, p1, p2, p3)]
def path(keys, u):
    # keys: [[pos, tgt, lens], ...] evenly spaced in u; spline on pos/tgt/lens
    pts = [k[0] + k[1] + [k[2]] for k in keys]; pts = [pts[0]] + pts + [pts[-1]]
    s = u * (len(keys) - 1); i = min(int(s), len(keys) - 2); t = s - i
    v = cr(pts[i], pts[i + 1], pts[i + 2], pts[i + 3], t); return v[:3], v[3:6], v[6]
def ease(u, a=.18):                      # gentle start and end, constant speed in the middle
    if u < a: return (u * u / a) / (2 - a) if a else u
    if u > 1 - a: return 1 - ((1 - u) ** 2 / a) / (2 - a)
    return (2 * u - a) / (2 - a)
views = []
for mv in P['moving']:
    n = mv['n']
    for f in range(K, n, N):                # card dealing: shard k takes frames k, k+N, k+2N ...
        pos, tgt, lens = path(mv['keys'], ease(f / (n - 1), mv.get('ease', .18)))
        views.append(dict(id='%sX%04d' % (mv['id'], f), set=mv['set'], light=mv['light'], state=mv.get('state', {}), cam=[[0, pos, tgt, lens]], n=1,
                          w=mv.get('w', 2560), h=mv.get('h', 1440), samples=mv.get('samples', 32), ease=False))
for i, st in enumerate(P['stills']):        # still views dealt the same way
    if i % N == K: views.append(st)
os.makedirs(os.path.join(R, 'views'), exist_ok=True)
json.dump(dict(views=views), open(os.path.join(R, 'views', 'shard_%d.json' % K), 'w'), indent=1)
print('shard', K, 'of', N, ':', len(views), 'views', [v['id'] for v in views])
