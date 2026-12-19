"use client";

import React from "react";
import Link from "next/link";
import { motion } from "framer-motion";
import { ArrowUpRight } from "lucide-react";

export function Reveal({
  children,
  delay = 0,
  y = 22,
  className = "",
}: {
  children: React.ReactNode;
  delay?: number;
  y?: number;
  className?: string;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, y }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "-60px" }}
      transition={{ duration: 0.55, delay, ease: [0.22, 1, 0.36, 1] }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

export function SectionHead({
  eyebrow,
  title,
  description,
  action,
  center = false,
}: {
  eyebrow?: string;
  title: React.ReactNode;
  description?: React.ReactNode;
  action?: React.ReactNode;
  center?: boolean;
}) {
  return (
    <div
      className={`flex flex-wrap items-end justify-between gap-4 ${
        center ? "flex-col items-center text-center" : ""
      }`}
    >
      <div className={center ? "max-w-2xl" : "max-w-2xl"}>
        {eyebrow && <div className="eyebrow mb-2.5">{eyebrow}</div>}
        <h2 className="font-display text-3xl leading-[1.05] tracking-tight sm:text-4xl">{title}</h2>
        {description && (
          <p className="mt-3 max-w-xl text-sm leading-relaxed text-muted">{description}</p>
        )}
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
}

export function PageIntro({
  eyebrow,
  title,
  description,
  right,
  children,
}: {
  eyebrow?: string;
  title: React.ReactNode;
  description?: React.ReactNode;
  right?: React.ReactNode;
  children?: React.ReactNode;
}) {
  return (
    <div className="relative overflow-hidden rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 shadow-lift sm:p-8">
      <div className="pointer-events-none absolute inset-0 hero-mist opacity-70" />
      <div className="pointer-events-none absolute -right-16 -top-24 h-64 w-64 rounded-full bg-glacier/15 blur-3xl" />
      <div className="relative flex flex-wrap items-end justify-between gap-4">
        <div className="max-w-3xl">
          {eyebrow && <div className="eyebrow mb-2">{eyebrow}</div>}
          <h1 className="font-display text-4xl leading-none tracking-tight sm:text-5xl">{title}</h1>
          {description && <p className="mt-3 max-w-2xl text-sm leading-relaxed text-muted">{description}</p>}
        </div>
        {right && <div className="flex flex-wrap items-center gap-2">{right}</div>}
      </div>
      {children && <div className="relative mt-6">{children}</div>}
    </div>
  );
}

export function ArrowLink({
  href,
  children,
  className = "",
}: {
  href: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <Link
      href={href}
      className={`group inline-flex items-center gap-1.5 text-xs font-bold text-glacier transition hover:gap-2.5 ${className}`}
    >
      {children}
      <ArrowUpRight className="h-3.5 w-3.5 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5" />
    </Link>
  );
}

export function Stat({ value, label }: { value: string; label: string }) {
  return (
    <div>
      <div className="font-display text-3xl leading-none text-frostwhite">{value}</div>
      <div className="mt-1.5 text-[11px] font-semibold uppercase tracking-[0.14em] text-mist/80">{label}</div>
    </div>
  );
}
