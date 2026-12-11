// Generators › Distribution: como as leituras de um eixo se espalham em todas as versões ao mesmo tempo.
// Cartões: mistura de vereditos, um enxame por métrica (cada ponto é um item; passar o mouse liga o mesmo
// item em todas as versões), mapa de calor item × versão, cruzamento com outro eixo e, quando a API manda,
// curvas por frequência. Clicar num item abre o inspetor com o item em todas as versões.
// Tudo vem do contrato: eixos, métricas, limites, rótulos de versões e itens; nenhum nome de domínio aqui.
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { get, imageUrl } from "../api";
import { STATUS_DOT, STATUS_FILL, fmt } from "../charts/num";
import { getContractToken, useContract } from "../contract/client";
import { metricText, ticks } from "../contract/format";
import type { Item, ItemsResponse, MetricDesc, Schema, SpreadCurves, SpreadPayload, StatusKey, VersionInfo } from "../contract/types";
import { cohortSeries } from "../dataset/cohort";
import type { Route } from "../route";
import { Seg } from "../ui/Seg";
import { GeneratorTabs } from "./GeneratorTabs";
import {
  allItems,
  crossTable,
  divergingFill,
  logPath,
  rowOrder,
  statusCounts,
  swarmColumns,
  type VersionItems,
} from "./spreadData";
import "./spread.css";

interface PageProps {
  route: Route;
  onRoute: (patch: Partial<Route>) => void;
}

// ---------------------------------------------------------------- estado compartilhado de foco

interface Focus {
  /** Item under the pointer (any chart). */
  hover: string | null;
  /** Item opened in the inspector (kept in the route). */
  pinned: string | null;
  /** Items picked from a verdict segment or a cross-table cell. */
  picked: Set<string> | null;
  setHover: (id: string | null) => void;
  pin: (id: string) => void;
  pick: (ids: string[] | null) => void;
  tip: (e: React.MouseEvent, body: ReactNode) => void;
  untip: () => void;
}

/** Whether an item is dimmed: something is focused and it is not that thing. */
function dimmed(f: Focus, id: string): boolean {
  if (f.hover) return f.hover !== id;
  if (f.picked) return !f.picked.has(id);
  return false;
}

function Tip({ at }: { at: { x: number; y: number; body: ReactNode } | null }) {
  if (!at) return null;
  const left = Math.min(at.x + 14, (typeof window !== "undefined" ? window.innerWidth : 1600) - 280);
  return (
    <div className="sp-tip" style={{ left, top: at.y + 14 }} role="tooltip">
      {at.body}
    </div>
  );
}

function StatusChip({ schema, status }: { schema: Schema; status: StatusKey }) {
  const label = schema.statuses.find(s => s.key === status)?.label ?? status;
  return (
    <span className="sp-chip" style={{ background: STATUS_FILL[status] }}>
      <i style={{ background: STATUS_DOT[status] }} aria-hidden="true" />
      {label}
    </span>
  );
}

function Help({ text }: { text?: string | null }) {
  if (!text) return null;
  return (
    <details className="cohort-help">
      <summary>How to read this chart</summary>
      <p>{text}</p>
    </details>
  );
}

// ---------------------------------------------------------------- mistura de vereditos

function VerdictMix({ schema, axis, versions, focus, current, onVersion }: {
  schema: Schema;
  axis: string;
  versions: VersionItems[];
  focus: Focus;
  current?: string;
  onVersion: (name: string) => void;
}) {
  const noun = schema.dataset.item;
  const axisLabel = schema.axes.find(a => a.key === axis)?.label ?? axis;
  return (
    <section className="card sp-card sp-mix">
      <header>
        <h3>{axisLabel} verdicts per version</h3>
        <span className="sub">click a segment to pick its {noun.plural} in every chart</span>
      </header>
      {versions.map(v => {
        const counts = statusCounts(v.items, axis, schema);
        const total = v.items.length || 1;
        return (
          <div key={v.name} className={v.name === current ? "sp-mrow on" : "sp-mrow"}>
            <button type="button" className="sp-vname" onClick={() => onVersion(v.name)} title="Show this version first">
              {v.label}
            </button>
            <div className="sp-mbar" role="img" aria-label={counts.map(c => `${c.status} ${c.count}`).join(", ")}>
              {counts.filter(c => c.count > 0).map(c => {
                const label = schema.statuses.find(s => s.key === c.status)?.label ?? c.status;
                const on = focus.picked && c.ids.every(id => focus.picked!.has(id)) && c.ids.length === focus.picked.size;
                return (
                  <button
                    type="button"
                    key={c.status}
                    className={on ? "sp-seg on" : "sp-seg"}
                    style={{ flex: c.count / total, background: STATUS_DOT[c.status] }}
                    onClick={() => focus.pick(on ? null : c.ids)}
                    onMouseMove={e => focus.tip(e, <><b>{v.label}</b><br />{label}: {c.count} of {v.items.length} {noun.plural}</>)}
                    onMouseLeave={focus.untip}
                  >
                    {c.count / total >= 0.08 ? c.count : ""}
                  </button>
                );
              })}
            </div>
          </div>
        );
      })}
    </section>
  );
}

// ---------------------------------------------------------------- enxame por métrica

const SW = 940, SH = 250, SPL = 46, SPR = 12, SPT = 10, SPB = 34;

function Swarm({ schema, metric, versions, focus, current }: {
  schema: Schema;
  metric: MetricDesc;
  versions: VersionItems[];
  focus: Focus;
  current?: string;
}) {
  const columns = useMemo(() => swarmColumns(versions, metric), [versions, metric]);
  const shared = useMemo(() => cohortSeries(allItems(versions), metric, schema), [versions, metric, schema]);
  const [lo, hi] = shared.domain;
  const n = Math.max(1, columns.length);
  const cw = (SW - SPL - SPR) / n;
  const CX = (i: number) => SPL + cw * (i + 0.5);
  const Y = (v: number) => SPT + (1 - (Math.min(hi, Math.max(lo, v)) - lo) / (hi - lo || 1)) * (SH - SPT - SPB);
  const yTicks = ticks(lo, hi, 5).filter(v => v >= lo && v <= hi);
  const total = columns.reduce((k, c) => k + c.points.length, 0);
  const r = total > 400 ? 2.4 : 3.4;
  const trail = focus.hover
    ? columns.flatMap((c, i) => {
        const p = c.points.find(q => q.id === focus.hover);
        return p ? [`${CX(i) + p.jitter * cw * 0.26},${Y(p.y)}`] : [];
      })
    : [];
  return (
    <section className="card sp-card">
      <header>
        <h3>{metric.label}</h3>
        <span className="sub">{metric.display === "z" ? `z (${metric.unit})` : metric.unit}</span>
      </header>
      <Help text={metric.description} />
      <svg className="spec sp-swarm" viewBox={`0 0 ${SW} ${SH}`} onMouseLeave={() => focus.setHover(null)}>
        <title>{`${metric.label} in every version`}</title>
        {shared.bands.map((b, i) => (
          <rect key={i} x={SPL} width={SW - SPL - SPR} y={Y(b.to)} height={Math.max(0, Y(b.from) - Y(b.to))} fill={STATUS_FILL[b.status]} />
        ))}
        {columns.map((c, i) =>
          c.name === current ? <rect key={`on-${c.name}`} className="sp-colon" x={CX(i) - cw / 2} width={cw} y={SPT} height={SH - SPT - SPB} /> : null,
        )}
        {yTicks.map(v => (
          <text key={v} x={SPL - 6} y={Y(v) + 3} className="ax" textAnchor="end">{fmt(v)}</text>
        ))}
        {lo < 0 && hi > 0 && <line className="zero" x1={SPL} x2={SW - SPR} y1={Y(0)} y2={Y(0)} />}
        {columns.map((c, i) => (
          <g key={c.name}>
            {c.stats && (
              <g className="sp-box">
                <rect x={CX(i) - cw * 0.33} width={cw * 0.66} y={Y(c.stats.p75)} height={Math.max(1, Y(c.stats.p25) - Y(c.stats.p75))} />
                <line x1={CX(i) - cw * 0.33} x2={CX(i) + cw * 0.33} y1={Y(c.stats.median)} y2={Y(c.stats.median)} />
              </g>
            )}
            <text x={CX(i)} y={SH - 14} className="lab" textAnchor="middle">{c.label}</text>
            <text x={CX(i)} y={SH - 2} className="ax" textAnchor="middle">
              {c.stats ? `median ${fmt(Number(c.stats.median.toFixed(metric.decimals)))}` : "no reading"}
              {c.missing ? ` · ${c.missing} unread` : ""}
            </text>
          </g>
        ))}
        {trail.length > 1 && <polyline className="sp-trail" points={trail.join(" ")} />}
        {columns.map((c, i) =>
          c.points.map(p => {
            const it = versions[i].items.find(x => x.id === p.id);
            const on = focus.hover === p.id || focus.pinned === p.id;
            return (
              <circle
                key={`${c.name}-${p.id}`}
                className={`pt${on ? " focus" : ""}${dimmed(focus, p.id) ? " dim" : ""}`}
                cx={CX(i) + p.jitter * cw * 0.26}
                cy={Y(p.y)}
                r={on ? r * 1.9 : r}
                fill={STATUS_DOT[p.status]}
                onMouseEnter={() => focus.setHover(p.id)}
                onMouseMove={e =>
                  focus.tip(e, (
                    <>
                      <b>{p.label}</b>
                      {p.group && <span className="sub"> · {p.group}</span>}
                      <br />
                      {c.label}: {metricText(metric, it?.metrics[metric.key])}
                      <br />
                      <StatusChip schema={schema} status={p.status} />
                      <div className="sp-tip-hint">click to inspect in every version</div>
                    </>
                  ))
                }
                onMouseLeave={focus.untip}
                onClick={() => focus.pin(p.id)}
              />
            );
          }),
        )}
      </svg>
    </section>
  );
}

// ---------------------------------------------------------------- mapa de calor item × versão

function Heatmap({ schema, metrics, versions, focus }: {
  schema: Schema;
  metrics: MetricDesc[];
  versions: VersionItems[];
  focus: Focus;
}) {
  const [key, setKey] = useState(metrics[0]?.key ?? "");
  const metric = metrics.find(m => m.key === key) ?? metrics[0];
  if (!metric) return null;
  const rows = rowOrder(versions[0]?.items ?? []);
  const lookup = versions.map(v => new Map(v.items.map(it => [it.id, it])));
  const limit = (metric.limits?.reject ?? metric.limits?.review ?? 1) * 1.5;
  const W = 940, LW = 230, TOP = 34, RH = rows.length > 80 ? 9 : 15;
  const cw = (W - LW - 10) / Math.max(1, versions.length);
  const H = TOP + rows.length * RH + 8;
  const groupLabel = schema.dataset.group_by?.label;
  return (
    <section className="card sp-card">
      <header>
        <h3>{schema.dataset.item.singular[0].toUpperCase() + schema.dataset.item.singular.slice(1)} by version</h3>
        {metrics.length > 1 && (
          <Seg<string> small label="Heatmap metric" value={metric.key} onChange={setKey} options={metrics.map(m => ({ value: m.key, label: m.label }))} />
        )}
      </header>
      <p className="sp-desc">
        One row per {schema.dataset.item.singular}{groupLabel ? `, grouped by ${groupLabel.toLowerCase()}` : ""}; one column per version.
        Warm cells are above the original, cool cells below, and pale cells are close to it. A whole warm or cool row means the{" "}
        {schema.dataset.item.singular} is hard for every version; a whole column means it is how that version behaves.
      </p>
      <svg className="spec sp-heat" viewBox={`0 0 ${W} ${H}`} onMouseLeave={() => focus.setHover(null)}>
        <title>{`${metric.label} by ${schema.dataset.item.singular} and version`}</title>
        {versions.map((v, j) => (
          <text key={v.name} x={LW + cw * (j + 0.5)} y={TOP - 10} className="lab" textAnchor="middle">{v.label}</text>
        ))}
        {rows.map((row, i) => {
          const y = TOP + i * RH;
          const newGroup = i > 0 && rows[i - 1].group !== row.group;
          const on = focus.hover === row.id || focus.pinned === row.id;
          return (
            <g key={row.id} className={dimmed(focus, row.id) ? "dim" : ""}>
              {newGroup && <line className="sp-gline" x1={8} x2={W - 10} y1={y} y2={y} />}
              <text x={LW - 8} y={y + RH * 0.72} className={on ? "ax on" : "ax"} textAnchor="end">
                {row.group ? `${row.group} · ${row.label}` : row.label}
              </text>
              {versions.map((v, j) => {
                const it = lookup[j].get(row.id);
                const mv = it?.metrics[metric.key];
                const value = mv && mv.available !== false ? (metric.display === "z" ? mv.z : mv.value) : null;
                return (
                  <rect
                    key={v.name}
                    className={on ? "sp-cell on" : "sp-cell"}
                    x={LW + cw * j + 1}
                    y={y + 1}
                    width={cw - 2}
                    height={RH - 2}
                    rx={3}
                    fill={divergingFill(value, limit)}
                    onMouseEnter={() => focus.setHover(row.id)}
                    onMouseMove={e =>
                      focus.tip(e, (
                        <>
                          <b>{row.label}</b>
                          {row.group && <span className="sub"> · {row.group}</span>}
                          <br />
                          {v.label}: {metricText(metric, mv)}
                          {mv && <><br /><StatusChip schema={schema} status={mv.status} /></>}
                        </>
                      ))
                    }
                    onMouseLeave={focus.untip}
                    onClick={() => focus.pin(row.id)}
                  />
                );
              })}
            </g>
          );
        })}
      </svg>
      <div className="sp-scale" aria-hidden="true">
        <span>below the original</span>
        <i style={{ background: `linear-gradient(90deg, ${divergingFill(-limit, limit)}, ${divergingFill(0, limit)}, ${divergingFill(limit, limit)})` }} />
        <span>above the original</span>
        <span className="sub">full colour at ±{fmt(limit)} {metric.display === "z" ? metric.unit : ""}</span>
      </div>
    </section>
  );
}

// ---------------------------------------------------------------- cruzamento com outro eixo

function Cross({ schema, axis, versions, focus }: { schema: Schema; axis: string; versions: VersionItems[]; focus: Focus }) {
  const others = schema.axes.filter(a => a.key !== axis);
  const [other, setOther] = useState(others[0]?.key ?? "");
  if (!others.length) return null;
  const otherKey = others.some(a => a.key === other) ? other : others[0].key;
  const here = schema.axes.find(a => a.key === axis)?.label ?? axis;
  const there = schema.axes.find(a => a.key === otherKey)?.label ?? otherKey;
  const noun = schema.dataset.item;
  const label = (k: StatusKey) => schema.statuses.find(s => s.key === k)?.label ?? k;
  const pool = versions.flatMap(v => v.items);
  return (
    <section className="card sp-card">
      <header>
        <h3>{here} against another axis</h3>
        <Seg<string> small label="Axis to cross with" value={otherKey} onChange={setOther} options={others.map(a => ({ value: a.key, label: a.label }))} />
      </header>
      <p className="sp-desc">
        Each grid crosses the verdicts of the same {noun.plural}: rows are {here}, columns are {there}. The outlined cell holds the{" "}
        {noun.plural} that {there} approves but {here} rejects, which is what {here} adds. If that cell stays empty in every version,{" "}
        {here} only repeats {there}. Click a cell to pick its {noun.plural} in every chart.
      </p>
      <div className="sp-xgrid">
        {versions.map(v => {
          const t = crossTable(v.items, axis, otherKey, schema, pool);
          const max = Math.max(1, ...t.cells.map(c => c.ids.length));
          return (
            <div key={v.name} className="sp-xcard">
              <div className="sp-xhead">
                <b>{v.label}</b>
                <span className={t.onlyHere.length ? "sp-flag" : "sub"}>
                  {t.onlyHere.length} only {here.toLowerCase()} · {t.onlyThere.length} only {there.toLowerCase()}
                </span>
              </div>
              <div className="sp-xm" style={{ gridTemplateColumns: `auto repeat(${t.cols.length}, 1fr)` }}>
                <span />
                {t.cols.map(c => (
                  <span key={c} className="sp-xl" title={`${there}: ${label(c)}`}><i style={{ background: STATUS_DOT[c] }} />{label(c)}</span>
                ))}
                {t.rows.map(row => (
                  <FragmentRow key={row} row={row} label={label(row)} cells={t.cells.filter(c => c.row === row)} max={max}
                    focus={focus} items={v.items} here={here} there={there} labelOf={label} schema={schema}
                    key2={t.onlyHere} />
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}

function FragmentRow({ row, label, cells, max, focus, items, here, there, labelOf, key2 }: {
  row: StatusKey;
  label: string;
  cells: { row: StatusKey; col: StatusKey; ids: string[] }[];
  max: number;
  focus: Focus;
  items: Item[];
  here: string;
  there: string;
  labelOf: (k: StatusKey) => string;
  schema: Schema;
  key2: string[];
}) {
  const names = new Map(items.map(it => [it.id, it.label]));
  return (
    <>
      <span className="sp-xl row" title={`${here}: ${label}`}><i style={{ background: STATUS_DOT[row] }} />{label}</span>
      {cells.map(c => {
        const n = c.ids.length;
        const key = n > 0 && c.ids === key2;
        const on = focus.picked && n > 0 && c.ids.length === focus.picked.size && c.ids.every(id => focus.picked!.has(id));
        return (
          <button
            type="button"
            key={c.col}
            className={`sp-xc${key ? " key" : ""}${on ? " on" : ""}${n ? "" : " nil"}`}
            style={{ background: n ? `color-mix(in srgb, ${STATUS_DOT[c.row]} ${Math.round(18 + 60 * (n / max))}%, white)` : undefined }}
            disabled={!n}
            onClick={() => focus.pick(on ? null : c.ids)}
            onMouseMove={e =>
              focus.tip(e, (
                <>
                  <b>{n}</b> · {here} {labelOf(c.row).toLowerCase()}, {there} {labelOf(c.col).toLowerCase()}
                  {n > 0 && (
                    <ul className="sp-tip-list">
                      {c.ids.slice(0, 10).map(id => <li key={id}>{names.get(id) ?? id}</li>)}
                      {n > 10 && <li>… {n - 10} more</li>}
                    </ul>
                  )}
                </>
              ))
            }
            onMouseLeave={focus.untip}
          >
            {n}
          </button>
        );
      })}
    </>
  );
}

// ---------------------------------------------------------------- curvas por frequência

const CW = 300, CH = 200, CPL = 38, CPR = 8, CPT = 10, CPB = 30;

function CurvePanel({ curves, series, focus, labels }: {
  curves: SpreadCurves;
  series: SpreadCurves["series"][number];
  focus: Focus;
  labels: Map<string, string>;
}) {
  const xs = curves.x.values;
  const x0 = xs[0], x1 = xs[xs.length - 1];
  const { min, max } = curves.y;
  const X = (x: number) => CPL + ((x - x0) / (x1 - x0 || 1)) * (CW - CPL - CPR);
  const Y = (y: number) => {
    const t = (Math.log(Math.min(max, Math.max(min, y))) - Math.log(min)) / (Math.log(max) - Math.log(min));
    return CPT + (1 - t) * (CH - CPT - CPB);
  };
  const band =
    series.p25.length && series.p75.length
      ? (() => {
          const top = xs.map((x, i) => (series.p75[i] ? `${X(x)},${Y(series.p75[i]!)}` : null)).filter(Boolean);
          const bottom = xs.map((x, i) => (series.p25[i] ? `${X(x)},${Y(series.p25[i]!)}` : null)).filter(Boolean).reverse();
          return [...top, ...bottom].join(" ");
        })()
      : "";
  const hovered = focus.hover ? series.items.find(c => c.id === focus.hover) : undefined;
  return (
    <div className="sp-cpanel">
      <div className="sp-ctitle"><b>{series.label}</b><span className="sub">{series.n} read</span></div>
      <svg className="spec sp-curves" viewBox={`0 0 ${CW} ${CH}`}>
        <title>{`${curves.y.label} for ${series.label}`}</title>
        {curves.shade.map((s, i) => (
          <rect key={i} className="band" x={X(Math.max(x0, s.from))} width={X(Math.min(x1, s.to)) - X(Math.max(x0, s.from))} y={CPT} height={CH - CPT - CPB} />
        ))}
        {curves.y.ticks.map(t => (
          <g key={t}>
            <line className="grid" x1={CPL} x2={CW - CPR} y1={Y(t)} y2={Y(t)} />
            <text x={CPL - 5} y={Y(t) + 3} className="ax" textAnchor="end">{`${fmt(t)}×`}</text>
          </g>
        ))}
        {curves.markers.map(m => (
          <line key={m.x} className="nyq" x1={X(m.x)} x2={X(m.x)} y1={CPT} y2={CH - CPB} />
        ))}
        <line className="sp-ref" x1={CPL} x2={CW - CPR} y1={Y(curves.y.reference)} y2={Y(curves.y.reference)} />
        {ticks(x0, x1, 4).filter(t => t >= x0 && t <= x1).map(t => (
          <text key={t} x={X(t)} y={CH - CPB + 13} className="ax" textAnchor="middle">{fmt(Number(t.toFixed(2)))}</text>
        ))}
        {series.items.map(c => (
          <path key={c.id} className={`sp-icurve${dimmed(focus, c.id) && (focus.hover || focus.picked) ? " dim" : ""}${focus.picked?.has(c.id) ? " picked" : ""}`} d={logPath(xs, c.y, X, Y)} />
        ))}
        {band && <polygon className="sp-cband" points={band} />}
        <path className="sp-cmed" d={logPath(xs, series.median, X, Y)} />
        {hovered && <path className="sp-chover" d={logPath(xs, hovered.y, X, Y)} />}
        {series.items.map(c => (
          <path
            key={`hit-${c.id}`}
            className="sp-chit"
            d={logPath(xs, c.y, X, Y)}
            onMouseEnter={() => focus.setHover(c.id)}
            onMouseMove={e => focus.tip(e, <><b>{labels.get(c.id) ?? c.id}</b><br />{series.label}<div className="sp-tip-hint">click to inspect in every version</div></>)}
            onMouseLeave={() => {
              focus.setHover(null);
              focus.untip();
            }}
            onClick={() => focus.pin(c.id)}
          />
        ))}
      </svg>
    </div>
  );
}

function Curves({ curves, focus, labels }: { curves: SpreadCurves; focus: Focus; labels: Map<string, string> }) {
  return (
    <section className="card sp-card">
      <header>
        <h3>{curves.title}</h3>
        <span className="sub">{curves.y.label} · {curves.x.label}</span>
      </header>
      <p className="sp-desc">{curves.hint}</p>
      <div className="sp-legend">
        {curves.shade.map(s => <span key={s.label}><i className="sh" />{s.label}</span>)}
        {curves.markers.map(m => <span key={m.label}><i className="mk" />{m.label}</span>)}
        <span><i className="md" />median of the version</span>
        <span><i className="it" />one line per item</span>
      </div>
      <div className="sp-cgrid">
        {curves.series.map(s => (
          <CurvePanel key={s.version} curves={curves} series={s} focus={focus} labels={labels} />
        ))}
      </div>
    </section>
  );
}

// ---------------------------------------------------------------- inspetor do item em todas as versões

function Inspector({ schema, axis, id, versions, onClose, onOpen }: {
  schema: Schema;
  axis: string;
  id: string;
  versions: VersionItems[];
  onClose: () => void;
  onOpen: (version: string) => void;
}) {
  const metrics = schema.metrics.filter(m => m.axis === axis);
  const first = versions.find(v => v.items.some(it => it.id === id));
  const base = first?.items.find(it => it.id === id);
  if (!first || !base) return null;
  const dataset = schema.dataset.key;
  return (
    <section className="card sp-card sp-insp">
      <header>
        <div>
          <div className="eyebrow">{schema.dataset.item.singular} in every version</div>
          <h3>{base.label}{base.group ? <span className="sub"> · {base.group}</span> : null}</h3>
        </div>
        <button type="button" className="sp-x" onClick={onClose} aria-label="Close inspector">×</button>
      </header>
      <p className="sp-desc">Same display window in every image (the original's). Values are this axis's readings; click a version to open it in Dataset.</p>
      <div className="sp-strip">
        <figure>
          <img src={imageUrl(first.name, id, "real", 260, true, dataset)} alt={`${base.label}, original`} loading="lazy" />
          <figcaption><b>Original</b></figcaption>
        </figure>
        {versions.map(v => {
          const it = v.items.find(x => x.id === id);
          if (!it) return null;
          return (
            <figure key={v.name}>
              <button type="button" onClick={() => onOpen(v.name)} title="Open in Dataset">
                <img src={imageUrl(v.name, id, "synthetic", 260, true, dataset)} alt={`${it.label}, ${v.label}`} loading="lazy" />
              </button>
              <figcaption>
                <b>{v.label}</b>
                <StatusChip schema={schema} status={it.verdicts[axis] ?? "inconclusive"} />
                {metrics.map(m => (
                  <span key={m.key} className="sp-mv">
                    <i style={{ background: STATUS_DOT[it.metrics[m.key]?.status ?? "inconclusive"] }} />
                    {m.label}: {metricText(m, it.metrics[m.key])}
                  </span>
                ))}
              </figcaption>
            </figure>
          );
        })}
      </div>
    </section>
  );
}

// ---------------------------------------------------------------- página

export interface SpreadProps extends PageProps {
  schema: Schema;
  versions: VersionItems[];
  axis: string;
  curves: SpreadCurves | null;
  curvesLoading?: boolean;
}

export function Spread({ schema, versions, axis, curves, curvesLoading = false, route, onRoute }: SpreadProps) {
  const ds = schema.dataset;
  const [hover, setHover] = useState<string | null>(null);
  const [picked, setPicked] = useState<Set<string> | null>(null);
  const [tipAt, setTipAt] = useState<{ x: number; y: number; body: ReactNode } | null>(null);
  const pinned = route.item && versions.some(v => v.items.some(it => it.id === route.item)) ? route.item : null;
  const focus: Focus = {
    hover,
    pinned,
    picked,
    setHover,
    pin: id => onRoute({ item: id }),
    pick: ids => setPicked(ids && ids.length ? new Set(ids) : null),
    tip: (e, body) => setTipAt({ x: e.clientX, y: e.clientY, body }),
    untip: () => setTipAt(null),
  };
  const metrics = schema.metrics.filter(m => m.axis === axis);
  const axisDesc = schema.axes.find(a => a.key === axis);
  const labels = useMemo(() => new Map(versions.flatMap(v => v.items.map(it => [it.id, it.label] as const))), [versions]);
  const ordered = route.version && versions.some(v => v.name === route.version)
    ? [...versions].sort((a, b) => (a.name === route.version ? -1 : b.name === route.version ? 1 : 0))
    : versions;
  const nItems = versions[0]?.items.length ?? 0;

  return (
    <div className="gb sp">
      <div className="head">
        <div>
          <div className="eyebrow">Generators · across versions</div>
          <h1>Distribution</h1>
          <div className="sub">{`Dataset ${ds.key} · ${ds.label} · ${nItems} ${ds.item.plural} · ${versions.length} versions · ${axisDesc?.label ?? axis}`}</div>
        </div>
        <div className="head-right">
          <GeneratorTabs active="spread" addons={schema.addons} onSelect={tab => tab !== "spread" && onRoute({ tab })} />
          {schema.datasets.length > 1 && (
            <div className="dsw">
              <Seg<string>
                small
                label="Dataset"
                value={ds.key}
                onChange={key => onRoute({ dataset: key, version: undefined, baseline: undefined, axis: undefined, item: undefined, items: undefined })}
                options={schema.datasets.map(d => ({ value: d.key, label: d.label }))}
              />
            </div>
          )}
        </div>
      </div>

      <div className="sp-bar">
        <Seg<string> label="Axis" value={axis} onChange={a => onRoute({ axis: a })} options={schema.axes.map(a => ({ value: a.key, label: a.label }))} />
        {picked && (
          <button type="button" className="sp-clear" onClick={() => setPicked(null)}>
            {picked.size} {picked.size === 1 ? ds.item.singular : ds.item.plural} picked · clear
          </button>
        )}
      </div>
      <p className="gb-guide">
        Every version side by side, one {ds.item.singular} per point. Hover a point, cell or line to follow the same {ds.item.singular} in every
        chart; click it to see that {ds.item.singular} in every version.
        {axisDesc?.guide ? ` ${axisDesc.guide}` : ""}
      </p>

      {pinned && (
        <Inspector schema={schema} axis={axis} id={pinned} versions={ordered} onClose={() => onRoute({ item: undefined })}
          onOpen={version => onRoute({ section: "dataset", tab: "item", item: pinned, version })} />
      )}

      <div className="sp-stack">
        <VerdictMix schema={schema} axis={axis} versions={ordered} focus={focus} current={route.version} onVersion={name => onRoute({ version: name })} />
        {metrics.map(m => (
          <Swarm key={m.key} schema={schema} metric={m} versions={ordered} focus={focus} current={route.version} />
        ))}
        {curves ? (
          <Curves curves={{ ...curves, series: ordered.map(v => curves.series.find(s => s.version === v.name)).filter(Boolean) as SpreadCurves["series"] }} focus={focus} labels={labels} />
        ) : curvesLoading ? (
          <section className="card sp-card"><p className="sub">Measuring the curves of every version… the first time takes a few seconds.</p></section>
        ) : null}
        <Heatmap schema={schema} metrics={metrics} versions={ordered} focus={focus} />
        <Cross schema={schema} axis={axis} versions={ordered} focus={focus} />
      </div>
      <Tip at={tipAt} />
    </div>
  );
}

// ---------------------------------------------------------------- ligação com a API

function useAllItems(dataset: string, versions: VersionInfo[] | undefined): { data: VersionItems[] | null; error: string | null } {
  const [state, setState] = useState<{ key: string; data: VersionItems[] | null; error: string | null }>({ key: "", data: null, error: null });
  const key = versions ? `${dataset}|${getContractToken() ?? ""}|${versions.map(v => v.name).join(",")}` : "";
  useEffect(() => {
    if (!versions) return;
    let alive = true;
    Promise.all(versions.map(v => get<ItemsResponse>("/api/items", { dataset, version: v.name })))
      .then(all => {
        if (alive) setState({ key, data: all.map((r, i) => ({ name: versions[i].name, label: versions[i].label, items: r.items })), error: null });
      })
      .catch(e => alive && setState({ key, data: null, error: e instanceof Error ? e.message : String(e) }));
    return () => {
      alive = false;
    };
    // a chave resume dataset, token e versões
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return state.key === key ? state : { data: null, error: null };
}

function Message({ text, error }: { text: string; error?: boolean }) {
  return <p className={error ? "error" : "sub"}>{text}</p>;
}

function WithItems({ schema, versions, route, onRoute }: { schema: Schema; versions: VersionInfo[] } & PageProps) {
  const dataset = schema.dataset.key;
  const fallback = schema.addons.spread_axis && schema.axes.some(a => a.key === schema.addons.spread_axis) ? schema.addons.spread_axis : schema.axes[0]?.key ?? "";
  const axis = route.axis && schema.axes.some(a => a.key === route.axis) ? route.axis : fallback;
  const items = useAllItems(dataset, versions);
  const spread = useContract<SpreadPayload>("/api/spread", { dataset, axis });
  if (items.error) return <Message error text={items.error} />;
  if (!items.data) return <Message text="Loading every version…" />;
  return (
    <Spread schema={schema} versions={items.data} axis={axis} curves={spread.data?.curves ?? null}
      curvesLoading={!spread.data && !spread.error} route={route} onRoute={onRoute} />
  );
}

/** Distribution wired to the API: versions, then items of every version and the per-frequency curves. */
export function GeneratorSpread({ schema, route, onRoute }: { schema: Schema } & PageProps) {
  const versions = useContract<VersionInfo[]>("/api/versions", { dataset: schema.dataset.key });
  if (versions.error) return <Message error text={versions.error} />;
  if (!versions.data) return <Message text="Loading…" />;
  if (versions.data.length < 1) return <Message text="No versions in this dataset yet." />;
  return <WithItems schema={schema} versions={versions.data} route={route} onRoute={onRoute} />;
}
