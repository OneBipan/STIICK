"""Test 1: toon-story-studio look + OneTake-style camera.
Shot A (0-3.6 s): one smooth Blender camera move through the kitchen (plate rendered per frame, dealt over machines);
  Dad at the stove talks, Grandma waves from behind the table, Max walks in. Characters are 2D puppets placed in the 3D world,
  so they stay locked to the floor while the camera moves.
Shot B (3.6-5.6 s): cut to a still plate with a slow 2D push-in on Max's surprised face."""
import math
from film import *

A_END = 3.6
END = 5.6

def mouth(t, a, b, rate=11.0):
    if a <= t <= b:
        return cl(.35 + .45 * abs(math.sin(t * rate)) + .2 * abs(math.sin(t * rate * .37)))
    return None

def shot_a(T, t, u):
    f = Fr('mv1', f=round(t * FPS))
    # back to front: Dad at the stove, Grandma behind the table, Max walking in
    stand(f, 'papa', T, 0.95, 0.85, poses(t, [(0, dict(expr='smile', yaw=-22, talk=mouth(t, .2, 2.0))),
                                             (1.0, dict(expr='grin', yaw=-28, aR=(70, 20), bR=-1, hR='open', talk=mouth(t, .2, 2.0)), .35, 'b')]))
    wave = 18 * math.sin(t * 9)
    stand(f, 'mamie_ch', T, -0.9, 0.55, dict(expr='joy', yaw=18, aR=(62 + wave, -96), bR=-1, hR='open'))
    go(f, 'hero', T, t, (1.35, -0.50), (-0.05, 0.30), 0.15, 2.6, dict(expr='smile'), stopface=dict(expr='smile', yaw=12))
    return f

def shot_b(T, t, u):
    f = Fr('cuis_mid_d', zoom=kf(t, [(0, 1.0), (END - A_END, 1.16)], 's'), at=(.36, .40))
    stand(f, 'papa', T, 0.95, 0.85, dict(expr='grin', yaw=-25, talk=mouth(t, .5, 1.6)))
    stand(f, 'hero', T, .35, .35, poses(t, [(0, dict(expr='smile', yaw=5)), (.35, dict(expr='shock', yaw=14, aL=(-60, -30), aR=(60, -30), hL='open', hR='open'), .25, 'b')]))
    return f

SHOTS = [(0.0, A_END, shot_a), (A_END, END, shot_b)]
