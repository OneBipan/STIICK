// Continuity: the world/ folder is the single source of truth for every character, location and the town map.
// A shot only REFERENCES ids (location + area, characters with position / pose / expression, camera, time of day);
// it can never redefine how a character looks or where a wall, window or prop is. This module (pure JS, no DOM, no
// three.js) loads the world, validates a shot against it and resolves it into what the renderer needs. It runs both in
// node (render.mjs, tools/continuity.mjs) and in the browser page.

// keys a shot may carry; anything else (look, set, setOpts, spec, colours, layout) is a continuity error
export const SHOT_KEYS = ['id', 'note', 'location', 'area', 'time_of_day', 'camera', 'cast', 'lines', 'blinks', 'frames', 'size', 'fps', 'countProps'];
export const CAST_KEYS = ['id', 'pos', 'rot_deg', 'expr', 'mouth', 'gaze', 'pose', 'note'];
export const CAMERA_KEYS = ['pos', 'target', 'fov', 'push', 'dof', 'note'];

// node loader: readJSON(relPath) -> object; list(relDir) -> filenames
export function loadWorld(readJSON, list) {
  const world = readJSON('world/world_map.json');
  const characters = {}, locations = {};
  for (const f of list('world/characters').filter(f => f.endsWith('.json')).sort()) { const c = readJSON('world/characters/' + f); characters[c.id] = c; }
  for (const f of list('world/locations').filter(f => f.endsWith('.json')).sort()) { const l = readJSON('world/locations/' + f); locations[l.id] = l; }
  return { world, characters, locations };
}

// character record -> the spec the Character builder takes (the ONLY place a record is translated)
export function characterSpec(rec) {
  const { build, ...body } = rec.body;
  return {
    rig: build, body, hem: rec.body.hem,
    ...rec.clothes,
    hair: rec.hair?.style ?? null, hairColor: rec.hair?.color, hairOpts: rec.hair?.opts, capColor: rec.hair?.cap_color,
    ...rec.accessories,
    face: rec.face || {}, shading: rec.shading || {}, outline: rec.outline || {},
  };
}

// ---------------------------------------------------------------- sun from time of day (simple solar model)
// declination from the day of year, hour angle from local solar time; returns elevation / azimuth (deg, azimuth from
// north clockwise) and the direction TO the sun in the world frame (+Y up, north = world.north).
export function sunFor(world, todName) {
  const tod = world.time_of_day[todName || world.default_time_of_day];
  if (!tod) throw new Error(`unknown time_of_day ${todName}`);
  const [hh, mm] = tod.solar_time.split(':').map(Number); const hour = hh + mm / 60;
  const mdays = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]; let doy = world.date.day; for (let i = 0; i < world.date.month - 1; i++) doy += mdays[i];
  const R = Math.PI / 180; const decl = 23.44 * Math.sin(R * (360 / 365) * (doy - 81));
  const la = world.latitude_deg * R, d = decl * R, h = 15 * (hour - 12) * R;
  const el = Math.asin(Math.sin(la) * Math.sin(d) + Math.cos(la) * Math.cos(d) * Math.cos(h));
  let az = Math.atan2(-Math.sin(h) * Math.cos(d), Math.cos(la) * Math.sin(d) - Math.sin(la) * Math.cos(d) * Math.cos(h));
  const n = world.north; const nl = Math.hypot(n[0], n[2]); const N = [n[0] / nl, n[2] / nl]; const E = [-N[1], N[0]];   // east = north turned 90 deg clockwise seen from above
  const hx = Math.sin(az) * E[0] + Math.cos(az) * N[0], hz = Math.sin(az) * E[1] + Math.cos(az) * N[1];
  return { elevation_deg: +(el / R).toFixed(2), azimuth_deg: +(((az / R) % 360 + 360) % 360).toFixed(2), dir_world: [Math.cos(el) * hx, Math.sin(el), Math.cos(el) * hz], solar_time: tod.solar_time, day_of_year: doy, time_of_day: todName || world.default_time_of_day };
}
const rotY = (v, deg) => { const r = deg * Math.PI / 180, c = Math.cos(r), s = Math.sin(r); return [c * v[0] + s * v[2], v[1], -s * v[0] + c * v[2]]; };
// world direction -> area frame (undo the lot rotation and the room rotation)
export function worldDirToArea(v, loc, areaId) {
  let d = rotY(v, -(loc.world?.rotation_deg || 0));
  const a = loc.areas[areaId]; if (a?.room) d = rotY(d, -(loc.rooms[a.room].frame?.rotation_deg || 0));
  return d;
}
// area-frame point -> location frame -> world frame (for maps)
export function areaToLocation(p, loc, areaId) {
  const a = loc.areas[areaId]; if (!a?.room) return [...p];
  const f = loc.rooms[a.room].frame; const q = rotY(p, f.rotation_deg || 0); return [q[0] + f.origin[0], q[1] + f.origin[1], q[2] + f.origin[2]];
}
export function locationToWorld(p, loc) { const q = rotY(p, loc.world?.rotation_deg || 0); const o = loc.world?.origin || [0, 0, 0]; return [q[0] + o[0], q[1] + o[1], q[2] + o[2]]; }

// ---------------------------------------------------------------- validation
export function validateShot(W, shot, file = 'shots') {
  const err = [], warn = [];
  const where = `${file}:${shot.id ?? '?'}`;
  for (const k of Object.keys(shot)) if (!SHOT_KEYS.includes(k)) err.push(`${where}: key "${k}" is not allowed in a shot (looks and layout live in world/)`);
  const loc = W.locations[shot.location];
  if (!loc) err.push(`${where}: unknown location "${shot.location}"`);
  else if (!loc.areas?.[shot.area]) err.push(`${where}: location ${shot.location} has no area "${shot.area}" (areas: ${Object.keys(loc.areas || {}).join(', ')})`);
  if (shot.time_of_day && !W.world.time_of_day[shot.time_of_day]) err.push(`${where}: unknown time_of_day "${shot.time_of_day}"`);
  if (!shot.camera?.pos || !shot.camera?.target) err.push(`${where}: camera needs pos + target`);
  for (const k of Object.keys(shot.camera || {})) if (!CAMERA_KEYS.includes(k)) err.push(`${where}: camera key "${k}" not allowed`);
  const ids = new Set();
  for (const c of shot.cast || []) {
    if (!W.characters[c.id]) err.push(`${where}: unknown character "${c.id}"`);
    if (ids.has(c.id)) err.push(`${where}: character "${c.id}" appears twice`); ids.add(c.id);
    for (const k of Object.keys(c)) if (!CAST_KEYS.includes(k)) err.push(`${where}: cast ${c.id}: key "${k}" not allowed (a character's look lives in world/characters/${c.id}.json)`);
    if (!Array.isArray(c.pos) || (c.pos.length !== 2 && c.pos.length !== 3)) err.push(`${where}: cast ${c.id}: pos must be [x, z] or [x, y, z] in the area frame`);
  }
  for (const l of shot.lines || []) if (!ids.has(l.who) && l.who !== 'narrator') err.push(`${where}: line by "${l.who}" who is not in the cast`);
  if (shot.camera?.dof?.focusOn && !ids.has(shot.camera.dof.focusOn)) err.push(`${where}: dof.focusOn "${shot.camera.dof.focusOn}" is not in the cast`);
  if (shot.size && (shot.size[0] !== 1080 || shot.size[1] !== 1920)) warn.push(`${where}: size ${shot.size} is not the 1080x1920 standard`);
  return { err, warn };
}

// ---------------------------------------------------------------- resolve (shot -> renderer input)
export function resolveShot(W, shot) {
  const { err } = validateShot(W, shot);
  if (err.length) throw new Error('continuity: ' + err.join('; '));
  const loc = W.locations[shot.location]; const area = loc.areas[shot.area];
  const lighting = JSON.parse(JSON.stringify(loc.lighting[area.lighting]));
  const sun = sunFor(W.world, shot.time_of_day);
  lighting.sun.dir = worldDirToArea(sun.dir_world, loc, shot.area);
  const floorY = 0;                                                  // area frames put the floor / lawn at y 0
  const cast = (shot.cast || []).map(c => {
    const rec = W.characters[c.id]; const d = rec.default_expression || {};
    return {
      id: c.id, name: rec.name, spec: characterSpec(rec),
      pos: c.pos.length === 3 ? c.pos : [c.pos[0], floorY, c.pos[1]], rotY: c.rot_deg ?? 0,
      expr: c.expr ?? d.expr ?? 'neutral', mouth: c.mouth !== undefined ? c.mouth : (d.mouth ?? null), gaze: c.gaze ?? d.gaze ?? [0, 0], pose: c.pose || {},
    };
  });
  const lines = (shot.lines || []).map(l => ({ ...l }));
  return {
    id: shot.id, size: shot.size || [1080, 1920], fps: shot.fps ?? 30, frames: shot.frames || [0], countProps: shot.countProps,
    location: loc, area: shot.area, lighting, sun, camera: shot.camera, dof: shot.camera.dof || null, cast, lines, blinks: shot.blinks || [],
  };
}
