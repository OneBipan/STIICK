"""Joins the dealt single-frame plates back into one moving view per camera move: <id>_<frame>.jpg, _z.png, <id>.json.
usage: python merge_plates.py <project>"""
import json, sys, os, glob, shutil
R = sys.argv[1]; P = json.load(open(os.path.join(R, 'plan.json'))); D = os.path.join(R, 'plates')
for mv in P['moving']:
    meta = []
    for f in range(mv['n']):
        s = '%sX%04d' % (mv['id'], f)
        m = json.load(open(os.path.join(D, s + '.json')))
        meta.append(m[0])
        shutil.move(os.path.join(D, s + '_0000.jpg'), os.path.join(D, '%s_%04d.jpg' % (mv['id'], f)))
        if os.path.exists(os.path.join(D, s + '_0000_z.png')):
            shutil.move(os.path.join(D, s + '_0000_z.png'), os.path.join(D, '%s_%04d_z.png' % (mv['id'], f)))
        os.remove(os.path.join(D, s + '.json'))
    json.dump(meta, open(os.path.join(D, mv['id'] + '.json'), 'w'))
    print('merged', mv['id'], mv['n'], 'frames')
missing = [st['id'] for st in P['stills'] if not os.path.exists(os.path.join(D, st['id'] + '.json'))]
assert not missing, missing
print('stills ok', [st['id'] for st in P['stills']])
