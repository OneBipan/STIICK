import S from "./styles.json";
import type { StyleId } from "../engine/types";
export type Tokens = (typeof S)["B1"] & Record<string, any>;
export const tokens = (id: StyleId): Tokens => ({ ...((S as any)[id] || (S as any).B1), id: (S as any)[id] ? id : "B1" }) as Tokens;
export const SAFE = (S as any).portrait.safe as { left: number; right: number; top: number; bottom: number };
// a palette name ("accent", "navy", ...) or a literal css colour
export const col = (t: Tokens, c: string | undefined, fallback?: string): string => {
  if (!c) return fallback ?? t.ink;
  if (c === "ink") return t.ink;
  if (c === "paper") return t.paper;
  return (t.palette as any)[c] ?? c;
};
