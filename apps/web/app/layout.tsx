import type { Metadata } from "next";
import "./globals.css";
import { AppShell } from "@/components/AppShell";

export const metadata: Metadata = {
  title: "YatraIQ 5.0 — Global Travel Recovery & Intelligence",
  description:
    "Every journey. Every connection. One intelligent travel companion. Powered by OptionDecay, SignalTrust, DecisionTwin, and YatraSaathi AI.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
