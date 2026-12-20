// Bundled OFL fonts (public/fonts). Loaded once per tab; rendering waits for them (delayRender).
import { continueRender, delayRender, staticFile } from "remotion";
export const FONTS: Record<string, { file: string; weight: string }> = {
  "ComicNeue-Regular": { file: "fonts/ComicNeue-Regular.ttf", weight: "400" },
  "ComicNeue-Bold": { file: "fonts/ComicNeue-Bold.ttf", weight: "700" },
  Caveat: { file: "fonts/Caveat.ttf", weight: "400 700" },
  "Poppins-Bold": { file: "fonts/Poppins-Bold.ttf", weight: "700" },
  "Poppins-ExtraBold": { file: "fonts/Poppins-ExtraBold.ttf", weight: "800" },
  Nunito: { file: "fonts/Nunito.ttf", weight: "900" },
  Anton: { file: "fonts/Anton.ttf", weight: "400" },
};
let started = false;
export function loadFonts() {
  if (started || typeof document === "undefined") return;
  started = true;
  const h = delayRender("fonts");
  Promise.all(Object.entries(FONTS).map(([family, f]) =>
    new FontFace(family, `url(${staticFile(f.file)})`, { weight: f.weight }).load().then((ff) => { (document as any).fonts.add(ff); })))
    .then(() => continueRender(h))
    .catch((e) => { console.error("font load failed", e); continueRender(h); });
}
export const fam = (name: string) => `"${name}", "Comic Neue", sans-serif`;
