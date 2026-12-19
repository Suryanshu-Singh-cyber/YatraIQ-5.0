"use client";

import React from "react";
import type { Assessment } from "@/lib/types";

const NODE_W = 190;
const NODE_H = 54;
const GAP_X = 50;
const GAP_Y = 22;

const COLORS: Record<string, string> = {
  ON_TIME: "#56C7C5",
  DELAYED: "#F2B84B",
  AT_RISK: "#F2B84B",
  MISSED_RISK: "#F07870",
  HARD_DEADLINE_BREACHED: "#F07870",
  SOFT_DEADLINE_AT_RISK: "#F2B84B",
  WITHIN_FLEXIBILITY: "#56C7C5",
  PROPOSED_RECOVERY: "#4F8CFF",
};

function order(type: string): number {
  if (type === "leg") return 0;
  if (type === "recovery") return 1;
  if (type === "commitment") return 2;
  return 3;
}

export function RippleGraph({ ripple }: { ripple: Assessment["ripple"] }) {
  const nodes = ripple?.nodes || [];
  const edges = ripple?.edges || [];
  if (nodes.length === 0) return null;

  const columns = new Map<number, typeof nodes>();
  for (const n of nodes) {
    const col = order(n.type);
    if (!columns.has(col)) columns.set(col, []);
    columns.get(col)!.push(n);
  }
  const sortedCols = Array.from(columns.keys()).sort((a, b) => a - b);
  const position = new Map<string, { x: number; y: number }>();
  let maxRows = 0;
  sortedCols.forEach((col, ci) => {
    const list = columns.get(col)!;
    maxRows = Math.max(maxRows, list.length);
    list.forEach((n, ri) => {
      position.set(n.id, { x: 16 + ci * (NODE_W + GAP_X), y: 16 + ri * (NODE_H + GAP_Y) });
    });
  });
  const width = 16 + sortedCols.length * (NODE_W + GAP_X);
  const height = 16 + maxRows * (NODE_H + GAP_Y);

  return (
    <div className="overflow-x-auto">
      <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Journey ripple graph from real assessment nodes and edges">
        <defs>
          <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M 0 0 L 10 5 L 0 10 z" fill="#94a3b8" />
          </marker>
        </defs>
        {edges.map((e, i) => {
          const from = position.get(e.from);
          const to = position.get(e.to);
          if (!from || !to) return null;
          const x1 = from.x + NODE_W;
          const y1 = from.y + NODE_H / 2;
          const x2 = to.x;
          const y2 = to.y + NODE_H / 2;
          const mid = (x1 + x2) / 2;
          return (
            <path
              key={`${e.from}-${e.to}-${i}`}
              d={`M ${x1} ${y1} C ${mid} ${y1}, ${mid} ${y2}, ${x2} ${y2}`}
              fill="none"
              stroke="#94a3b8"
              strokeOpacity="0.55"
              strokeWidth="1.5"
              markerEnd="url(#arrow)"
            />
          );
        })}
        {nodes.map((n) => {
          const pos = position.get(n.id)!;
          const color = COLORS[n.impact] || "#94a3b8";
          return (
            <g key={n.id} transform={`translate(${pos.x}, ${pos.y})`}>
              <rect width={NODE_W} height={NODE_H} rx={12} fill="rgba(15,23,42,0.55)" stroke={color} strokeWidth="1.5" />
              <text x={12} y={22} fill="#E2E8F0" fontSize="11" fontWeight="700">
                {n.label.length > 28 ? `${n.label.slice(0, 27)}…` : n.label}
              </text>
              <text x={12} y={40} fill={color} fontSize="10" fontFamily="monospace">
                {n.type.toUpperCase()} · {n.impact}
                {n.hard_deadline ? " · HARD" : ""}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}
