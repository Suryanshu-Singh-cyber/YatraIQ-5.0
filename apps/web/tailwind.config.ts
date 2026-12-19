import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./lib/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        navy: "#06141F",
        ocean: "#0C2230",
        ink: "#07131D",
        glacier: "#5CD6CB",
        electric: "#5A93FF",
        frost: "#B7DDF1",
        frostwhite: "#F7F4ED",
        ivory: "#F3EFE7",
        mist: "#B5C4CB",
        sand: "#F2B66B",
        seafoam: "#9EE7D7",
        amberwarn: "#F3BC73",
        coralrisk: "#FF8378",
      },
      fontFamily: {
        sans: ["var(--font-sans)", "Inter", "system-ui", "-apple-system", "Segoe UI", "sans-serif"],
        display: ["var(--font-display)", "Georgia", "serif"],
      },
      boxShadow: {
        lift: "0 30px 60px -32px rgba(0, 0, 0, 0.55)",
        glow: "0 0 60px -12px rgba(92, 214, 203, 0.45)",
      },
      borderRadius: {
        "4xl": "2rem",
      },
    },
  },
  plugins: [],
};

export default config;
