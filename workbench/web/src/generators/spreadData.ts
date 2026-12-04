// Lógica pura de Generators › Distribution: como as leituras de cada item se espalham em todas as versões.
// Nada aqui conhece nomes de eixos, métricas ou versões; tudo vem do esquema e de /api/items.
import { plotted } from "../dataset/cohort";
import type { Item, MetricDesc, Schema, StatusKey } from "../contract/types";

export interface VersionItems {
  name: string;
  label: string;
  items: Item[];
}

export interface Quartiles {
  p25: number;
  median: number;
  p75: number;
}

/** Linear-interpolated quartiles (numpy's default); null for an empty list. */
export function quartiles(values: number[]): Quartiles | null {
  if (!values.length) return null;
  const s = [...values].sort((a, b) => a - b);
  const at = (q: number) => {
    const pos = (s.length - 1) * q;
    const lo = Math.floor(pos);
    const hi = Math.ceil(pos);
    return s[lo] + (s[hi] - s[lo]) * (pos - lo);
  };
  return { p25: at(0.25), median: at(0.5), p75: at(0.75) };
}

export interface SwarmPoint {
  id: string;
  label: string;
  group: string | null;
  y: number;
  status: StatusKey;
  /** Horizontal offset in [-1, 1], stable for an item across versions and reloads. */
  jitter: number;
}

export interface SwarmColumn {
  name: string;
  label: string;
  points: SwarmPoint[];
  stats: Quartiles | null;
  /** Items of the version without a reading of this metric. */
  missing: number;
}

/** Stable pseudo-random offset from the item id (FNV-1a), so a point keeps its place in every column. */
export function jitterOf(id: string): number {
  let h = 0x811c9dc5;
  for (let i = 0; i < id.length; i += 1) {
    h ^= id.charCodeAt(i);
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return (h / 0xffffffff) * 2 - 1;
}

export function swarmColumns(versions: VersionItems[], metric: MetricDesc): SwarmColumn[] {
  return versions.map(v => {
    const points: SwarmPoint[] = [];
    for (const it of v.items) {
      const p = plotted(metric, it.metrics[metric.key]);
      if (!p) continue;
      points.push({ id: it.id, label: it.label, group: it.group, y: p.y, status: it.metrics[metric.key].status, jitter: jitterOf(it.id) });
    }
    return { name: v.name, label: v.label, points, stats: quartiles(points.map(p => p.y)), missing: v.items.length - points.length };
  });
}

/** Items of all versions, flattened: the shared domain and bands of a metric come from all of them. */
export function allItems(versions: VersionItems[]): Item[] {
  return versions.flatMap(v => v.items);
}

export interface StatusCount {
  status: StatusKey;
  count: number;
  ids: string[];
}

/** Verdict counts of one axis in one version, in severity order (mildest first). */
export function statusCounts(items: Item[], axis: string, schema: Schema): StatusCount[] {
  const order = [...schema.statuses].sort((a, b) => a.severity - b.severity);
  return order.map(s => {
    const ids = items.filter(it => (it.verdicts[axis] ?? "inconclusive") === s.key).map(it => it.id);
    return { status: s.key, count: ids.length, ids };
  });
}

export interface CrossCell {
  row: StatusKey;
  col: StatusKey;
  ids: string[];
}

export interface CrossTable {
  rows: StatusKey[];
  cols: StatusKey[];
  cells: CrossCell[];
  /** Items the other axis approves while this axis rejects them: what this axis adds. */
  onlyHere: string[];
  /** Items this axis approves while the other axis rejects them. */
  onlyThere: string[];
}

/** Verdict of `axis` (rows) against `other` (columns) for the same items. */
/**
 * Crosses two axes' verdicts on the same items. `pool` decides which statuses get a row/column
 * (defaults to `items`); pass every version's items so all grids share one shape.
 */
export function crossTable(items: Item[], axis: string, other: string, schema: Schema, pool: Item[] = items): CrossTable {
  const order = [...schema.statuses].sort((a, b) => a.severity - b.severity).map(s => s.key);
  const present = (key: string) => order.filter(s => pool.some(it => (it.verdicts[key] ?? "inconclusive") === s));
  const rows = present(axis);
  const cols = present(other);
  const cells: CrossCell[] = [];
  for (const row of rows) {
    for (const col of cols) {
      const ids = items
        .filter(it => (it.verdicts[axis] ?? "inconclusive") === row && (it.verdicts[other] ?? "inconclusive") === col)
        .map(it => it.id);
      cells.push({ row, col, ids });
    }
  }
  const good = schema.statuses.find(s => s.tone === "good")?.key ?? "approved";
  const bad = [...schema.statuses].sort((a, b) => b.severity - a.severity)[0]?.key ?? "rejected";
  const ids = (r: StatusKey, c: StatusKey) => cells.find(x => x.row === r && x.col === c)?.ids ?? [];
  return { rows, cols, cells, onlyHere: ids(bad, good), onlyThere: ids(good, bad) };
}

/** Diverging fill for a signed reading: cool below zero, warm above, neutral at zero; `limit` maps to full colour. */
export function divergingFill(v: number | null, limit: number): string {
  if (v === null || !Number.isFinite(v)) return "#e9e6df";
  const t = Math.max(-1, Math.min(1, v / (limit || 1)));
  const mix = (a: number[], b: number[], k: number) => a.map((x, i) => Math.round(x + (b[i] - x) * k));
  const neutral = [246, 244, 239];
  const warm = [192, 57, 43];
  const cool = [47, 111, 158];
  const [r, g, b] = t >= 0 ? mix(neutral, warm, t) : mix(neutral, cool, -t);
  return `rgb(${r}, ${g}, ${b})`;
}

/** Item ids ordered by group, then by id (code-point order), for heatmap rows. */
export function rowOrder(items: Item[]): Item[] {
  return [...items].sort((a, b) => {
    const ga = a.group ?? "";
    const gb = b.group ?? "";
    if (ga !== gb) return ga < gb ? -1 : 1;
    return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
  });
}

/** Points of a log-scaled polyline, skipping missing or non-positive values (the line breaks there). */
export function logPath(xs: number[], ys: (number | null)[], X: (x: number) => number, Y: (y: number) => number): string {
  let d = "";
  let pen = false;
  ys.forEach((y, i) => {
    if (y === null || !(y > 0) || !Number.isFinite(y)) {
      pen = false;
      return;
    }
    d += `${pen ? "L" : "M"}${X(xs[i]).toFixed(1)},${Y(y).toFixed(1)}`;
    pen = true;
  });
  return d;
}
