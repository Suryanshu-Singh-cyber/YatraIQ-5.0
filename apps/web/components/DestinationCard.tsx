"use client";

import React from "react";
import Link from "next/link";
import { ArrowUpRight, Bookmark, MapPin } from "lucide-react";
import type { Destination } from "@/lib/types";
import { destinationImage } from "@/lib/images";

export function DestinationCard({
  dest,
  saved = false,
  onSave,
  onOpen,
  tall = false,
}: {
  dest: Destination;
  saved?: boolean;
  onSave?: (id: string) => void;
  onOpen?: (id: string) => void;
  tall?: boolean;
}) {
  const image = destinationImage(dest.id);
  const body = (
    <>
      <div className={`relative overflow-hidden ${tall ? "h-80 sm:h-[430px]" : "h-56"}`}>
        <img
          src={image}
          alt={`${dest.name}, ${dest.country}`}
          loading="lazy"
          className="h-full w-full object-cover transition-transform duration-700 ease-out group-hover:scale-[1.06]"
        />
        <div className="absolute inset-0 bg-gradient-to-t from-black/85 via-black/15 to-black/20" />
        <div className="absolute left-4 top-4 flex items-center gap-1.5 rounded-full border border-white/20 bg-black/35 px-3 py-1 text-[10px] font-bold uppercase tracking-[0.14em] text-white backdrop-blur-md">
          <MapPin className="h-3 w-3 text-glacier" /> {dest.country}
        </div>
        <div className="absolute inset-x-4 bottom-4 text-white">
          <div className="text-[10px] font-bold uppercase tracking-[0.18em] text-white/70">
            {dest.best_season}
          </div>
          <h3 className={`font-display leading-none tracking-tight ${tall ? "mt-1.5 text-4xl sm:text-5xl" : "mt-1 text-2xl"}`}>
            {dest.name}
          </h3>
        </div>
      </div>
      <div className="flex flex-1 flex-col p-4 sm:p-5">
        <p className={`text-xs leading-relaxed text-muted ${tall ? "line-clamp-2 sm:text-sm" : "line-clamp-2"}`}>
          {dest.description}
        </p>
        <div className="mt-3 flex flex-wrap gap-1.5">
          {dest.categories.slice(0, tall ? 4 : 3).map((cat) => (
            <span key={cat} className="rounded-full border border-[var(--border)] px-2.5 py-0.5 text-[10px] font-semibold capitalize text-muted">
              {cat}
            </span>
          ))}
        </div>
        <div className="mt-4 flex items-center justify-between border-t border-[var(--border)] pt-3.5">
          <div>
            <div className="text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">From</div>
            <div className="text-sm font-extrabold text-glacier">₹{dest.estimated_daily_cost.INR}<span className="text-[10px] font-medium text-muted"> / day*</span></div>
          </div>
          <span className="flex h-9 w-9 items-center justify-center rounded-full border border-[var(--border)] text-muted transition group-hover:border-glacier/60 group-hover:bg-glacier group-hover:text-navy">
            <ArrowUpRight className="h-4 w-4" />
          </span>
        </div>
      </div>
    </>
  );

  return (
    <article className="group relative flex h-full flex-col overflow-hidden rounded-3xl border border-[var(--border)] bg-[var(--surface)] shadow-lift transition duration-300 hover:-translate-y-1 hover:border-glacier/40">
      {onSave && (
        <button
          type="button"
          onClick={(e) => { e.stopPropagation(); onSave(dest.id); }}
          aria-label={saved ? `Remove ${dest.name} from saved` : `Save ${dest.name}`}
          aria-pressed={saved}
          className={`absolute right-4 top-4 z-20 flex h-9 w-9 items-center justify-center rounded-full border backdrop-blur-md transition ${
            saved
              ? "border-glacier bg-glacier text-navy"
              : "border-white/25 bg-black/35 text-white hover:bg-black/60"
          }`}
        >
          <Bookmark className="h-4 w-4" fill={saved ? "currentColor" : "none"} />
        </button>
      )}
      {onOpen ? (
        <button type="button" onClick={() => onOpen(dest.id)} className="flex h-full w-full flex-col text-left">
          {body}
        </button>
      ) : (
        <Link href={`/explore?dest=${encodeURIComponent(dest.id)}`} className="flex h-full w-full flex-col">
          {body}
        </Link>
      )}
    </article>
  );
}
