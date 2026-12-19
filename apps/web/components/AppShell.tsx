"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { AnimatePresence, motion } from "framer-motion";
import {
  ArrowUpRight,
  BrainCircuit,
  Camera,
  ChevronDown,
  Compass,
  FlaskConical,
  LayoutDashboard,
  Map,
  Menu,
  Mic,
  Moon,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Sun,
  UserCircle2,
  X,
} from "lucide-react";
import { useYatraStore } from "@/lib/store";

const PRIMARY = [
  { href: "/", label: "Home", icon: Compass },
  { href: "/explore", label: "Explore", icon: Map },
  { href: "/planner", label: "Plan", icon: Sparkles },
  { href: "/assistant", label: "Ask AI", icon: Mic },
  { href: "/trips", label: "My Trips", icon: UserCircle2 },
];

const SECONDARY = [
  { href: "/demo", label: "Guided Demo", icon: Sparkles },
  { href: "/command", label: "Command Centre", icon: LayoutDashboard },
  { href: "/intelligence", label: "Decision IQ", icon: BrainCircuit },
  { href: "/recovery", label: "Recovery", icon: ShieldAlert },
  { href: "/capture", label: "Smart Capture", icon: Camera },
  { href: "/lab", label: "Intel Lab", icon: FlaskConical },
];

const ALL_ITEMS = [...PRIMARY, ...SECONDARY];

function isActive(pathname: string, href: string) {
  return href === "/" ? pathname === "/" : pathname.startsWith(href);
}

function Logo() {
  return (
    <Link href="/" className="flex shrink-0 items-center gap-2.5" aria-label="YatraIQ home">
      <span className="relative flex h-9 w-9 items-center justify-center overflow-hidden rounded-[12px] bg-gradient-to-br from-glacier via-seafoam to-electric text-navy shadow-glow">
        <span className="font-display text-xl leading-none">Y</span>
        <span className="absolute -right-1 -top-1 h-3 w-3 rounded-full bg-sand/90 blur-[1px]" />
      </span>
      <span className="leading-tight">
        <span className="block font-display text-xl leading-none tracking-tight">YatraIQ</span>
        <span className="mt-0.5 hidden text-[9px] font-bold uppercase tracking-[0.2em] text-muted sm:block">
          Travel Intelligence
        </span>
      </span>
    </Link>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [dark, setDark] = useState(true);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [moreOpen, setMoreOpen] = useState(false);

  const {
    journeys,
    activeJourneyId,
    setActiveJourneyId,
    loadJourneys,
    resetDemo,
    offlineCached,
    lastSyncedAt,
    refreshActive,
    toast,
    setToast,
  } = useYatraStore();
  const [browserOffline, setBrowserOffline] = useState(false);

  useEffect(() => {
    loadJourneys();
    const saved = typeof window !== "undefined" ? localStorage.getItem("yatraiq_theme") : null;
    const wantDark = saved ? saved === "dark" : true;
    setDark(wantDark);
    document.documentElement.classList.toggle("dark", wantDark);
  }, [loadJourneys]);

  useEffect(() => {
    if (typeof navigator !== "undefined") setBrowserOffline(!navigator.onLine);
    const goOnline = () => {
      setBrowserOffline(false);
      refreshActive();
    };
    const goOffline = () => setBrowserOffline(true);
    window.addEventListener("online", goOnline);
    window.addEventListener("offline", goOffline);
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    }
    return () => {
      window.removeEventListener("online", goOnline);
      window.removeEventListener("offline", goOffline);
    };
  }, [refreshActive]);

  useEffect(() => {
    setDrawerOpen(false);
    setMoreOpen(false);
  }, [pathname]);

  const toggleTheme = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    try {
      localStorage.setItem("yatraiq_theme", next ? "dark" : "light");
    } catch {}
  };

  const moreActive = SECONDARY.some((s) => isActive(pathname, s.href));

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-40 px-3 pt-3 sm:px-5">
        <div className="mx-auto max-w-[1440px]">
          <div className="glass flex h-16 items-center justify-between gap-3 rounded-2xl px-3 shadow-lift sm:px-4">
            <div className="flex items-center gap-2">
              <button
                onClick={() => setDrawerOpen(true)}
                className="flex h-9 w-9 items-center justify-center rounded-xl border border-[var(--border)] text-muted transition hover:text-[var(--text)] lg:hidden"
                aria-label="Open menu"
              >
                <Menu className="h-4.5 w-4.5" />
              </button>
              <Logo />
            </div>

            <nav className="hidden items-center gap-0.5 lg:flex" aria-label="Main navigation">
              {PRIMARY.map((item) => {
                const active = isActive(pathname, item.href);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={`relative flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-semibold transition ${
                      active ? "text-[var(--text)]" : "text-muted hover:text-[var(--text)]"
                    }`}
                  >
                    {active && (
                      <motion.span
                        layoutId="nav-active"
                        className="absolute inset-0 rounded-xl border border-[var(--border)] bg-[var(--surface-alt)]"
                        transition={{ type: "spring", stiffness: 420, damping: 34 }}
                      />
                    )}
                    <item.icon className={`relative h-3.5 w-3.5 ${active ? "text-glacier" : ""}`} />
                    <span className="relative">{item.label}</span>
                  </Link>
                );
              })}
              <div className="relative">
                <button
                  onClick={() => setMoreOpen((v) => !v)}
                  aria-expanded={moreOpen}
                  className={`flex items-center gap-1 rounded-xl px-3 py-2 text-xs font-semibold transition ${
                    moreActive || moreOpen ? "bg-[var(--surface-alt)] text-[var(--text)]" : "text-muted hover:text-[var(--text)]"
                  }`}
                >
                  More <ChevronDown className={`h-3.5 w-3.5 transition ${moreOpen ? "rotate-180" : ""}`} />
                </button>
                <AnimatePresence>
                  {moreOpen && (
                    <motion.div
                      initial={{ opacity: 0, y: 6, scale: 0.98 }}
                      animate={{ opacity: 1, y: 0, scale: 1 }}
                      exit={{ opacity: 0, y: 4, scale: 0.98 }}
                      transition={{ duration: 0.16 }}
                      className="card-surface absolute right-0 top-full z-50 mt-2 w-64 rounded-2xl p-2"
                    >
                      {SECONDARY.map((item) => {
                        const active = isActive(pathname, item.href);
                        return (
                          <Link
                            key={item.href}
                            href={item.href}
                            className={`flex items-center gap-2.5 rounded-xl px-3 py-2.5 text-xs font-semibold transition ${
                              active ? "bg-glacier/12 text-glacier" : "text-muted hover:bg-[var(--surface-alt)] hover:text-[var(--text)]"
                            }`}
                          >
                            <item.icon className="h-4 w-4" /> {item.label}
                          </Link>
                        );
                      })}
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
            </nav>

            <div className="flex items-center gap-1.5 sm:gap-2">
              {journeys.length > 0 && (
                <select
                  value={activeJourneyId}
                  onChange={(e) => setActiveJourneyId(e.target.value)}
                  aria-label="Active journey"
                  className="hidden max-w-[185px] truncate rounded-xl border border-[var(--border)] bg-[var(--bg)] px-2.5 py-2 text-[11px] font-semibold text-muted outline-none transition focus:border-glacier xl:block"
                >
                  {journeys.map((j) => (
                    <option key={j.id} value={j.id}>{j.name}</option>
                  ))}
                </select>
              )}
              <button
                onClick={resetDemo}
                title="Reset demo journeys"
                aria-label="Reset demo journeys"
                className="hidden h-9 w-9 items-center justify-center rounded-xl border border-[var(--border)] text-muted transition hover:text-[var(--text)] sm:flex"
              >
                <RefreshCw className="h-3.5 w-3.5" />
              </button>
              <Link href="/assistant" className="btn btn-primary hidden px-3.5 py-2 text-xs sm:inline-flex">
                <Mic className="h-3.5 w-3.5" /> Ask AI
              </Link>
              <button
                onClick={toggleTheme}
                aria-label="Toggle color theme"
                className="flex h-9 w-9 items-center justify-center rounded-xl border border-[var(--border)] text-muted transition hover:text-[var(--text)]"
              >
                {dark ? <Sun className="h-4 w-4 text-sand" /> : <Moon className="h-4 w-4 text-ocean" />}
              </button>
            </div>
          </div>
        </div>
      </header>

      {(offlineCached || browserOffline) && (
        <div className="mx-auto mt-3 w-full max-w-[1440px] px-4">
          <div className="flex flex-wrap items-center justify-center gap-3 rounded-xl border border-amberwarn/40 bg-amberwarn/10 px-4 py-2 text-center text-xs font-semibold text-amberwarn">
            <span>
              {browserOffline ? "OFFLINE" : "CACHED"} — showing your last confirmed snapshot
              {lastSyncedAt ? ` (saved ${new Date(lastSyncedAt).toLocaleString()})` : ""}. Cached data is not current.
            </span>
            {!browserOffline && (
              <button
                onClick={() => refreshActive()}
                className="rounded-lg border border-amberwarn/50 px-2.5 py-1 text-[11px] font-bold hover:bg-amberwarn/20"
              >
                Retry sync
              </button>
            )}
          </div>
        </div>
      )}

      <AnimatePresence>
        {drawerOpen && (
          <div className="fixed inset-0 z-50 lg:hidden">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="absolute inset-0 bg-black/65 backdrop-blur-sm"
              onClick={() => setDrawerOpen(false)}
            />
            <motion.aside
              initial={{ x: "-100%" }}
              animate={{ x: 0 }}
              exit={{ x: "-100%" }}
              transition={{ type: "spring", stiffness: 320, damping: 34 }}
              className="absolute inset-y-0 left-0 flex w-[86%] max-w-sm flex-col overflow-y-auto border-r border-[var(--border)] bg-[var(--surface)] p-5 shadow-2xl"
            >
              <div className="flex items-center justify-between">
                <Logo />
                <button
                  onClick={() => setDrawerOpen(false)}
                  aria-label="Close menu"
                  className="flex h-9 w-9 items-center justify-center rounded-xl border border-[var(--border)] text-muted"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              <div className="mt-7 text-[10px] font-bold uppercase tracking-[0.2em] text-muted">Plan & explore</div>
              <div className="mt-2 space-y-1">
                {PRIMARY.map((item) => {
                  const active = isActive(pathname, item.href);
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      onClick={() => setDrawerOpen(false)}
                      className={`flex items-center gap-3 rounded-xl px-3 py-3 text-sm font-semibold transition ${
                        active ? "bg-glacier/12 text-glacier" : "text-[var(--text)] hover:bg-[var(--surface-alt)]"
                      }`}
                    >
                      <item.icon className="h-4 w-4" /> {item.label}
                    </Link>
                  );
                })}
              </div>

              <div className="mt-6 text-[10px] font-bold uppercase tracking-[0.2em] text-muted">Travel intelligence</div>
              <div className="mt-2 space-y-1">
                {SECONDARY.map((item) => {
                  const active = isActive(pathname, item.href);
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      onClick={() => setDrawerOpen(false)}
                      className={`flex items-center gap-3 rounded-xl px-3 py-3 text-sm font-semibold transition ${
                        active ? "bg-glacier/12 text-glacier" : "text-[var(--text)] hover:bg-[var(--surface-alt)]"
                      }`}
                    >
                      <item.icon className="h-4 w-4" /> {item.label}
                    </Link>
                  );
                })}
              </div>

              {journeys.length > 0 && (
                <div className="mt-6">
                  <div className="mb-1.5 text-[10px] font-bold uppercase tracking-[0.2em] text-muted">Active journey</div>
                  <select
                    value={activeJourneyId}
                    onChange={(e) => setActiveJourneyId(e.target.value)}
                    aria-label="Active journey"
                    className="field text-xs"
                  >
                    {journeys.map((j) => (
                      <option key={j.id} value={j.id}>{j.name}</option>
                    ))}
                  </select>
                </div>
              )}

              <div className="mt-auto flex items-center justify-between gap-2 border-t border-[var(--border)] pt-5">
                <button onClick={resetDemo} className="btn btn-outline px-3 py-2 text-xs">
                  <RefreshCw className="h-3.5 w-3.5" /> Reset demo
                </button>
                <button onClick={toggleTheme} className="btn btn-outline px-3 py-2 text-xs">
                  {dark ? <Sun className="h-3.5 w-3.5 text-sand" /> : <Moon className="h-3.5 w-3.5" />}
                  {dark ? "Light" : "Dark"}
                </button>
              </div>
            </motion.aside>
          </div>
        )}
      </AnimatePresence>

      <main className="relative mx-auto w-full max-w-[1440px] flex-1 px-3 pb-28 pt-5 sm:px-5 sm:pt-6 lg:pb-16">
        {children}
      </main>

      <nav className="glass fixed inset-x-3 bottom-3 z-30 grid grid-cols-5 gap-1 rounded-2xl p-1.5 shadow-lift lg:hidden" aria-label="Mobile navigation">
        {PRIMARY.slice(0, 4).map((item) => {
          const active = isActive(pathname, item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex flex-col items-center gap-0.5 rounded-xl py-1.5 text-[10px] font-bold transition ${
                active ? "bg-glacier/15 text-glacier" : "text-muted"
              }`}
            >
              <item.icon className="h-4 w-4" />
              {item.label}
            </Link>
          );
        })}
        <button
          onClick={() => setDrawerOpen(true)}
          className="flex flex-col items-center gap-0.5 rounded-xl py-1.5 text-[10px] font-bold text-muted"
        >
          <Menu className="h-4 w-4" />
          More
        </button>
      </nav>

      <Link
        href="/assistant?voice=1"
        onClick={() => {
          try {
            sessionStorage.setItem("yatraiq_autostart_mic", "1");
          } catch {}
        }}
        aria-label="Talk to YatraSaathi"
        title="Talk to YatraSaathi"
        className="fixed bottom-24 right-4 z-40 flex h-14 w-14 items-center justify-center rounded-full bg-gradient-to-br from-glacier to-electric text-navy shadow-2xl ring-4 ring-navy/30 transition hover:scale-105 active:scale-95 lg:bottom-6 lg:right-6"
      >
        <Mic className="h-6 w-6" />
      </Link>

      <AnimatePresence>
        {toast && (
          <motion.div
            initial={{ opacity: 0, y: 14, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 10, scale: 0.97 }}
            className={`fixed bottom-20 right-4 z-50 flex max-w-sm items-center gap-3 rounded-2xl border px-4 py-3 text-xs font-semibold shadow-2xl backdrop-blur-xl lg:bottom-6 ${
              toast.type === "error"
                ? "border-coralrisk/40 bg-[#2a1114]/95 text-coralrisk"
                : toast.type === "success"
                  ? "border-glacier/40 bg-[#06201f]/95 text-glacier"
                  : toast.type === "warn"
                    ? "border-amberwarn/40 bg-[#261c0c]/95 text-amberwarn"
                    : "border-electric/40 bg-ocean/95 text-frostwhite"
            }`}
          >
            <span className="h-2 w-2 shrink-0 rounded-full bg-current" />
            <span>{toast.message}</span>
            <button onClick={() => setToast(null)} className="ml-1 opacity-60 transi
tion hover:opacity-100" aria-label="Dismiss">
              <X className="h-3.5 w-3.5" />
            </button>
          </motion.div>
        )}
      </AnimatePresence>

      <footer className="border-t border-[var(--border)] px-4 py-9 sm:px-6">
        <div className="mx-auto grid max-w-[1440px] gap-8 md:grid-cols-[1.4fr_1fr_1fr]">
          <div>
            <Logo />
            <p className="mt-3 max-w-sm text-xs leading-relaxed text-muted">
              Every journey. Every connection. One intelligent travel companion.
            </p>
          </div>
          <div>
            <div className="text-[10px] font-bold uppercase tracking-[0.2em] text-muted">Plan & explore</div>
            <div className="mt-3 grid gap-2 text-xs font-semibold text-muted">
              {PRIMARY.map((item) => (
                <Link key={item.href} href={item.href} className="w-fit transition hover:text-glacier">{item.label}</Link>
              ))}
            </div>
          </div>
          <div>
            <div className="text-[10px] font-bold uppercase tracking-[0.2em] text-muted">Travel intelligence</div>
            <div className="mt-3 grid gap-2 text-xs font-semibold text-muted">
              {SECONDARY.slice(0, 4).map((item) => (
                <Link key={item.href} href={item.href} className="w-fit transition hover:text-glacier">{item.label}</Link>
              ))}
            </div>
          </div>
        </div>
        <div className="mx-auto mt-8 flex max-w-[1440px] flex-wrap items-center justify-between gap-2 border-t border-[var(--border)] pt-5 text-[11px] text-muted">
          <span>© 2026 YatraIQ 5.0 · Read-only travel guidance.</span>
          <span>Demo schedules are marked SIMULATED · Weather by Open-Meteo · Fares are estimates.</span>
        </div>
      </footer>
    </div>
  );
}
