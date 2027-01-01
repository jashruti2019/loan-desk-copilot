import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { axisTicks, balanceChart, eventsOn, eventText, shortInr } from "./chart.js";
import { display, foirSplit, inr, limits, readableDates } from "./format.js";

// ---------- FOIR gauge: a half circle from 0% to 100%, with the policy limit marked ----------
// The exact figures are always written out as text next to it; the gauge only shows the picture.
export function FoirGauge({ result, onOpen }) {
  const split = foirSplit(result);
  if (!split) return null;
  const limit = limits(result.rules).maxFoir;
  const over = split.foir > limit;
  const cx = 130, cy = 150, r = 100;
  const clamp = (v) => Math.max(0, Math.min(100, v));
  const point = (v, radius) => {
    const a = Math.PI * (1 - clamp(v) / 100);
    return [cx + radius * Math.cos(a), cy - radius * Math.sin(a)];
  };
  const arc = `M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${cx + r} ${cy}`;
  const base = split.without ?? split.foir;
  const [l1, l2, lt] = [point(limit, r - 20), point(limit, r + 14), point(limit, r + 26)];
  return (
    <section className="card gauge-card" aria-labelledby="foir-title">
      <div className="card-head">
        <h2 id="foir-title">FOIR</h2>
        <span className={`limit-status ${over ? "over" : "within"}`}>
          {over ? `Over the ${limit}% limit` : `Within the ${limit}% limit`}
        </span>
      </div>
      <svg className="gauge" viewBox="0 0 260 176" role="img"
           aria-label={`FOIR ${split.foir.toFixed(2)}%${split.without != null ? `, ${split.without.toFixed(2)}% without the undeclared EMI` : ""}; limit ${limit}%.`}>
        <path d={arc} className="gauge-track" pathLength="100" />
        <path d={arc} className={`gauge-arc ${split.without == null && over ? "over" : "base"}`} pathLength="100"
              style={{ strokeDasharray: `${clamp(base)} 100` }} />
        {split.without != null && (
          <path d={arc} className="gauge-arc over extra" pathLength="100"
                style={{ strokeDasharray: `0 ${clamp(split.without)} ${clamp(split.foir) - clamp(split.without)} 100` }} />
        )}
        <line x1={l1[0]} y1={l1[1]} x2={l2[0]} y2={l2[1]} className="gauge-limit" />
        <text x={lt[0]} y={lt[1]} className="gauge-limit-label" textAnchor="middle">{limit}% limit</text>
        <text x={cx - r} y={cy + 20} className="gauge-end" textAnchor="middle">0%</text>
        <text x={cx + r} y={cy + 20} className="gauge-end" textAnchor="middle">100%</text>
      </svg>
      <div className="gauge-value">
        <button className={`fig big-fig${over ? " over" : ""}`} onClick={onOpen} aria-label={`FOIR ${split.foir.toFixed(2)}%. Show working.`}>
          {split.foir.toFixed(2)}%
        </button>
        <span className="muted small">All EMIs, including the new one, as a share of monthly income.</span>
      </div>
      {split.without != null && (
        <ul className="gauge-legend tabular">
          <li><i className="key base" aria-hidden="true" />Without the undeclared EMI: <b>{split.without.toFixed(2)}%</b></li>
          <li><i className="key over striped" aria-hidden="true" />With it: <b>{split.foir.toFixed(2)}%</b></li>
        </ul>
      )}
    </section>
  );
}

// ---------- Bank balance over the statement period ----------
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const time = (date) => Date.parse(`${date}T00:00:00Z`);

function useWidth(ref) {
  const [width, setWidth] = useState(0);
  useLayoutEffect(() => {
    if (!ref.current) return undefined;
    const measure = () => setWidth(ref.current ? ref.current.clientWidth : 0);
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(ref.current);
    return () => observer.disconnect();
  }, [ref]);
  return width;
}

export function BalanceChart({ result }) {
  const chart = balanceChart(result);
  const box = useRef(null);
  const width = useWidth(box);
  const [active, setActive] = useState(null);      // index into chart.days
  const ids = useId();
  useEffect(() => setActive(null), [result]);
  if (!chart) return null;

  const narrow = width < 560;
  const height = narrow ? 230 : 270;
  const m = { left: narrow ? 46 : 58, right: 14, top: chart.tamper ? 40 : 18, bottom: 30 };
  const innerW = Math.max(width - m.left - m.right, 10);
  const innerH = height - m.top - m.bottom;
  const t0 = time(chart.first), t1 = time(chart.last);
  const x = (date) => m.left + ((time(date) - t0) / Math.max(t1 - t0, 1)) * innerW;
  const ticks = axisTicks(chart.min, chart.max, narrow ? 3 : 4);
  const y0 = ticks[0], y1 = ticks[ticks.length - 1];
  const y = (v) => m.top + (1 - (v - y0) / (y1 - y0)) * innerH;
  const dayIndex = new Map(chart.days.map((d, i) => [d.date, i]));
  const at = (date) => chart.days[dayIndex.get(date)];
  const line = chart.days.map((d, i) => `${i ? "L" : "M"}${x(d.date).toFixed(1)},${y(d.balance).toFixed(1)}`).join(" ");
  const area = `${line} L${x(chart.last).toFixed(1)},${y(Math.max(y0, 0)).toFixed(1)} L${x(chart.first).toFixed(1)},${y(Math.max(y0, 0)).toFixed(1)} Z`;
  const monthStarts = [];
  for (let d = new Date(`${chart.first.slice(0, 7)}-01T00:00:00Z`); time(d.toISOString().slice(0, 10)) <= t1; d.setUTCMonth(d.getUTCMonth() + 1)) {
    const iso = d.toISOString().slice(0, 10);
    monthStarts.push({ iso, label: MONTHS[d.getUTCMonth()], pos: Math.max(time(iso), t0) });
  }
  const marked = [...new Set([...chart.salary, ...chart.hiddenEmis, ...chart.bounces].map((e) => e.date)
    .concat(chart.tamper?.breaks.map((b) => b.date) ?? []))].map((d) => dayIndex.get(d)).filter((i) => i != null).sort((a, b) => a - b);
  const firstLender = chart.hiddenEmis[0];
  const missing = result.rules.find((rule) => rule.rule_id === "R6" && rule.status === "FAIL");

  function pick(clientX) {
    const rect = box.current.getBoundingClientRect();
    const px = clientX - rect.left;
    let best = 0;
    chart.days.forEach((d, i) => { if (Math.abs(x(d.date) - px) < Math.abs(x(chart.days[best].date) - px)) best = i; });
    setActive(best);
  }
  function onKey(e) {
    const last = chart.days.length - 1;
    const current = active ?? -1;
    let next = null;
    if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
      const forward = e.key === "ArrowRight";
      if (e.shiftKey) {
        next = forward ? marked.find((i) => i > current) : [...marked].reverse().find((i) => i < current);
        next = next ?? current;
      } else next = Math.max(0, Math.min(last, current + (forward ? 1 : -1)));
    } else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = last;
    else if (e.key === "Escape") { setActive(null); return; }
    if (next != null && next >= 0) { e.preventDefault(); setActive(next); }
  }

  const day = active != null ? chart.days[active] : null;
  const info = day ? eventsOn(chart, day.date) : null;
  const shownLine = info?.events[0]?.source?.line_text ?? day?.source?.line_text;
  const tipLeft = day ? x(day.date) : 0;

  return (
    <section className="card chart-card" aria-labelledby={`${ids}-title`}>
      <div className="card-head">
        <h2 id={`${ids}-title`}>Bank balance over {chart.months} month{chart.months === 1 ? "" : "s"}</h2>
        <span className="muted small">End-of-day balance, from the statement</span>
      </div>
      <p id={`${ids}-summary`} className="visually-hidden">{chart.summary}</p>
      <div className="chart-box" ref={box} tabIndex={0} role="group"
           aria-label={`Bank balance chart. Use the arrow keys to move day by day; Shift with an arrow jumps to the next marked day.`}
           aria-describedby={`${ids}-summary`}
           onKeyDown={onKey} onFocus={() => active == null && setActive(marked[0] ?? 0)}
           onPointerMove={(e) => e.pointerType === "mouse" && pick(e.clientX)}
           onPointerDown={(e) => pick(e.clientX)}
           onPointerLeave={(e) => e.pointerType === "mouse" && document.activeElement !== box.current && setActive(null)}>
        {width > 0 && (
          <svg width={width} height={height} className="chart" aria-hidden="true">
            {chart.tamper && (
              <g className="tamper">
                <rect x={x(chart.tamper.from) - 3} y={m.top - 6}
                      width={Math.max(x(chart.tamper.to) - x(chart.tamper.from), 0) + 6} height={innerH + 6} />
                {chart.tamper.breaks.map((b, i) => {
                  const bx = x(b.date);
                  const right = bx + 190 < width;
                  return (
                    <g key={b.date}>
                      <line x1={bx} x2={bx} y1={m.top - 6} y2={m.top + innerH} className="tamper-line" />
                      <text x={right ? bx + 6 : bx - 6} y={m.top - 24 + i * 14} textAnchor={right ? "start" : "end"}
                            className="tamper-label">{b.label}</text>
                    </g>
                  );
                })}
              </g>
            )}
            {ticks.map((v) => (
              <g key={v}>
                <line x1={m.left} x2={width - m.right} y1={y(v)} y2={y(v)} className={v === 0 ? "zero" : "grid"} />
                <text x={m.left - 8} y={y(v) + 4} textAnchor="end" className="axis">{shortInr(v)}</text>
              </g>
            ))}
            {monthStarts.map((mo) => {
              const mx = m.left + ((mo.pos - t0) / Math.max(t1 - t0, 1)) * innerW;
              return mx <= width - m.right - 14 && (
                <text key={mo.iso} x={mx} y={height - 8} className="axis" textAnchor="start">{mo.label}</text>
              );
            })}
            <path d={area} className="balance-area" />
            <path d={line} className="balance-line" />
            {chart.salary.map((s) => {
              const d = at(s.date); if (!d) return null;
              const [px, py] = [x(s.date), y(d.balance)];
              return <path key={`s${s.date}`} className="mk salary" d={`M${px},${py - 7} L${px + 6},${py + 4} L${px - 6},${py + 4} Z`} />;
            })}
            {chart.hiddenEmis.map((e, i) => {
              const d = at(e.date); if (!d) return null;
              return <rect key={`e${e.date}${i}`} className="mk hidden-emi" x={x(e.date) - 5} y={y(d.balance) - 5} width="10" height="10" />;
            })}
            {firstLender && at(firstLender.date) && (() => {
              // Kept inside the chart: a shorter label on narrow screens, moved left if it would run off the edge.
              const label = narrow ? `${firstLender.lender}, ${inr(firstLender.amount)}`
                : `${firstLender.lender}, ${inr(firstLender.amount)} a month (not declared)`;
              const textW = label.length * 6.9;
              const px = x(firstLender.date), py = y(at(firstLender.date).balance);
              const lx = Math.max(m.left + 4, Math.min(px + 10, width - m.right - textW));
              return (
                <text x={lx} y={Math.min(py + 22, m.top + innerH - 4)} className="mk-label hidden-emi">{label}</text>
              );
            })()}
            {chart.bounces.map((b, i) => {
              const d = at(b.date); if (!d) return null;
              const [px, py] = [x(b.date), y(d.balance)];
              return <path key={`b${b.date}${i}`} className="mk bounce" d={`M${px},${py - 7} L${px + 7},${py} L${px},${py + 7} L${px - 7},${py} Z`} />;
            })}
            {day && (
              <g className="cursor">
                <line x1={x(day.date)} x2={x(day.date)} y1={m.top} y2={m.top + innerH} />
                <circle cx={x(day.date)} cy={y(day.balance)} r="5" />
              </g>
            )}
          </svg>
        )}
        {day && (
          <div className={`chart-tip ${tipLeft > width / 2 ? "left" : "right"}`}
               style={tipLeft > width / 2 ? { right: width - tipLeft + 12 } : { left: tipLeft + 12 }}>
            <div className="tip-date">{readableDates(day.date)}</div>
            <div className="tip-balance tabular">{inr(day.balance)} <span className="muted">end of day</span></div>
            {info.events.map((ev, i) => <div key={i} className={`tip-event ${ev.kind}`}>{eventText(ev)}</div>)}
            {info.breaks.map((b) => <div key={b.date} className="tip-event tamper">Balance jump: {b.label}</div>)}
            {shownLine && <code>{shownLine}</code>}
          </div>
        )}
      </div>
      <p className="visually-hidden" aria-live="polite">
        {day ? `${readableDates(day.date)}: ${inr(day.balance)}. ${info.events.map(eventText).join(". ")} ${info.breaks.map((b) => b.label).join(". ")}` : ""}
      </p>
      {missing && <p className="chart-note">Statement months: {display(missing.detail)}</p>}
      <ul className="chart-legend">
        <li><svg width="22" height="10" aria-hidden="true"><path d="M1 5h20" className="balance-line" /></svg>End-of-day balance</li>
        {chart.salary.length > 0 && <li><svg width="14" height="14" aria-hidden="true"><path className="mk salary" d="M7 1 L13 12 L1 12 Z" /></svg>Salary credit</li>}
        {chart.hiddenEmis.length > 0 && <li><svg width="14" height="14" aria-hidden="true"><rect className="mk hidden-emi" x="2" y="2" width="10" height="10" /></svg>Undeclared loan payment</li>}
        {chart.bounces.length > 0 && <li><svg width="14" height="14" aria-hidden="true"><path className="mk bounce" d="M7 0 L14 7 L7 14 L0 7 Z" /></svg>Bounced payment</li>}
        {chart.tamper && <li><i className="key tamper-key" aria-hidden="true" />Possible tampering: balance jumps with no transaction</li>}
      </ul>
    </section>
  );
}
