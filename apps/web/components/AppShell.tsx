"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BrainCircuit,
  Camera,
  Compass,
  FlaskConical,
  Globe,
  LayoutDashboard,
  Map,
  Menu,
  Mic,
  Moon,
  RefreshCw,
  ShieldAlert,
  Sun,
  UserCircle2,
  X,
} from "lucide-react";
import { useYatraStore } from "@/lib/store";

const NAV_ITEMS = [
  { href: "/", label: "Explorer", icon: Globe },
  { href: "/command", label: "Command", icon: LayoutDashboard },
  { href: "/intelligence", label: "Decision IQ", icon: BrainCircuit },
  { href: "/recovery", label: "Recovery", icon: ShieldAlert },
  { href: "/capture", label: "Smart Capture", icon: Camera },
  { href: "/planner", label: "Trip Architect", icon: Map },
  { href: "/explore", label: "Tourism", icon: Compass },
  { href: "/assistant", label: "YatraSaathi", icon: Mic },
  { href: "/trips", label: "My Trips", icon: UserCircle2 },
  { href: "/lab", label: "Intel Lab", icon: FlaskConical },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [dark, setDark] = useState(true);
  const [drawerOpen, setDrawerOpen] = useState(false);

  const {
    journeys,
    activeJourneyId,
    setActiveJourneyId,
    loadJourneys,
    resetDemo,
    offlineCached,
    toast,
    setToast,
  } = useYatraStore();

  useEffect(() => {
    loadJourneys();
    // Apply initial dark theme
    document.documentElement.classList.add("dark");
  }, [loadJourneys]);

  const toggleTheme = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
  };

  return (
    <div className="min-h-screen flex flex-col">
      {/* Sticky Top Header */}
      <header className="sticky top-0 z-40 border-b border-[var(--border)] bg-[var(--surface)]/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-[1440px] items-center justify-between gap-3 px-4">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setDrawerOpen(true)}
              className="rounded-lg border border-[var(--border)] p-2 lg:hidden"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <Link href="/" className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-glacier to-electric text-navy font-black text-sm shadow">
                YI
              </div>
              <div className="leading-tight">
                <div className="text-sm font-bold tracking-tight">
                  YatraIQ <span className="text-glacier">5.0</span>
                </div>
                <div className="hidden text-[10px] text-slate-500 dark:text-mist/75 sm:block">
                  Global Travel Recovery Intelligence
                </div>
              </div>
            </Link>
          </div>

          {/* Desktop nav pills */}
          <nav className="hidden items-center gap-1 xl:flex">
            {NAV_ITEMS.slice(0, 8).map((item) => {
              const Icon = item.icon;
              const active = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium transition ${
                    active
                      ? "bg-electric/15 text-electric dark:text-frost"
                      : "text-slate-600 hover:bg-slate-200/60 dark:text-mist dark:hover:bg-white/5"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {item.label}
                </Link>
              );
            })}
            <Link
              href="/trips"
              className={`rounded-lg px-2.5 py-1.5 text-xs font-medium ${
                pathname === "/trips" ? "bg-electric/15 text-frost" : "text-slate-600 dark:text-mist hover:bg-white/5"
              }`}
            >
              Trips
            </Link>
            <Link
              href="/lab"
              className={`rounded-lg px-2.5 py-1.5 text-xs font-medium ${
                pathname === "/lab" ? "bg-electric/15 text-frost" : "text-slate-600 dark:text-mist hover:bg-white/5"
              }`}
            >
              Lab
            </Link>
          </nav>

          {/* Right controls */}
          <div className="flex items-center gap-2">
            {journeys.length > 0 && (
              <select
                value={activeJourneyId}
                onChange={(e) => setActiveJourneyId(e.target.value)}
                aria-label="Active journey"
                className="hidden max-w-[200px] truncate rounded-lg border border-[var(--border)] bg-[var(--bg)] px-2.5 py-1.5 text-xs font-medium md:block"
              >
                {journeys.map((j) => (
                  <option key={j.id} value={j.id}>
                    {j.name}
                  </option>
                ))}
              </select>
            )}
            <button
              onClick={resetDemo}
              title="Reset deterministic demo journeys"
              className="hidden items-center gap-1 rounded-lg border border-[var(--border)] px-2.5 py-1.5 text-xs font-medium hover:bg-slate-200/50 dark:hover:bg-white/5 sm:flex"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Reset
            </button>
            <button
              onClick={toggleTheme}
              aria-label="Toggle color theme"
              className="rounded-lg border border-[var(--border)] p-2 hover:bg-slate-200/50 dark:hover:bg-white/5"
            >
              {dark ? <Sun className="h-4 w-4 text-amberwarn" /> : <Moon className="h-4 w-4 text-ocean" />}
            </button>
          </div>
        </div>

        {/* Tablet/lg horizontal compact nav */}
        <div className="hidden overflow-x-auto border-t border-[var(--border)] px-4 py-1.5 lg:flex xl:hidden">
          <div className="flex gap-1">
            {NAV_ITEMS.map((item) => {
              const active = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`whitespace-nowrap rounded-md px-2.5 py-1 text-xs font-medium ${
                    active ? "bg-electric/15 text-frost" : "text-mist hover:bg-white/5"
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
          </div>
        </div>
      </header>

      {/* Offline Shield banner */}
      {offlineCached && (
        <div className="border-b border-amberwarn/40 bg-amberwarn/15 px-4 py-2 text-center text-xs font-medium text-amber-800 dark:text-amberwarn">
          Offline Journey Shield active — showing last cached snapshot. Live cloud monitoring is paused.
        </div>
      )}

      {/* Mobile Drawer */}
      {drawerOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/60" onClick={() => setDrawerOpen(false)} />
          <aside className="relative z-10 flex w-72 flex-col gap-2 bg-[var(--surface)] p-4 shadow-2xl">
            <div className="mb-3 flex items-center justify-between">
              <span className="font-bold">YatraIQ 5.0</span>
              <button onClick={() => setDrawerOpen(false)} aria-label="Close menu">
                <X className="h-5 w-5" />
              </button>
            </div>
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={() => setDrawerOpen(false)}
                  className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium ${
                    active ? "bg-electric/15 text-electric dark:text-frost" : "hover:bg-white/5"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {item.label}
                </Link>
              );
            })}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 pb-24 lg:pb-10">
        {children}
      </main>

      {/* Mobile Bottom Navigation */}
      <nav className="fixed bottom-0 left-0 right-0 z-30 flex items-center justify-around border-t border-[var(--border)] bg-[var(--surface)]/95 px-2 py-2 backdrop-blur lg:hidden">
        {[NAV_ITEMS[0], NAV_ITEMS[1], NAV_ITEMS[2], NAV_ITEMS[4], NAV_ITEMS[7]].map((item) => {
          const Icon = item.icon;
          const active = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex flex-col items-center gap-0.5 text-[10px] font-medium ${
                active ? "text-glacier" : "text-slate-500 dark:text-mist"
              }`}
            >
              <Icon className="h-4 w-4" />
              {item.label}
            </Link>
          );
        })}
      </nav>

      {/* Toast */}
      {toast && (
        <div
          className={`fixed bottom-20 right-4 z-50 flex items-center gap-3 rounded-xl border px-4 py-3 text-sm font-medium shadow-xl lg:bottom-6 ${
            toast.type === "error"
              ? "border-coralrisk/50 bg-red-950/95 text-coralrisk"
              : toast.type === "success"
                ? "border-glacier/50 bg-teal-950/95 text-glacier"
                : toast.type === "warn"
                  ? "border-amberwarn/50 bg-amber-950/95 text-amberwarn"
                  : "border-electric/50 bg-ocean text-frostwhite"
          }`}
        >
          <span>{toast.message}</span>
          <button onClick={() => setToast(null)} className="opacity-70 hover:opacity-100">
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Footer */}
      <footer className="hidden border-t border-[var(--border)] py-4 text-center text-xs text-slate-500 dark:text-mist/60 lg:block">
        YatraIQ 5.0 · Every journey. Every connection. One intelligent travel companion. · Demo schedules are explicitly marked <span className="font-mono">SIMULATED</span>. Live weather powered by Open-Meteo.
      </footer>
    </div>
  );
}
