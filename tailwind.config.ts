import type { Config } from "tailwindcss";

const makeScale = (role: string) => ({
  50: `oklch(var(--${role}-50) / <alpha-value>)`,
  100: `oklch(var(--${role}-100) / <alpha-value>)`,
  200: `oklch(var(--${role}-200) / <alpha-value>)`,
  300: `oklch(var(--${role}-300) / <alpha-value>)`,
  400: `oklch(var(--${role}-400) / <alpha-value>)`,
  500: `oklch(var(--${role}-500) / <alpha-value>)`,
  600: `oklch(var(--${role}-600) / <alpha-value>)`,
  700: `oklch(var(--${role}-700) / <alpha-value>)`,
  800: `oklch(var(--${role}-800) / <alpha-value>)`,
  900: `oklch(var(--${role}-900) / <alpha-value>)`,
  950: `oklch(var(--${role}-950) / <alpha-value>)`,
});

export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        background: makeScale("background"),
        accent: makeScale("accent"),
        primary: makeScale("primary"),
        secondary: makeScale("secondary"),
        foreground: makeScale("foreground"),
      },
      fontFamily: {
        sans: ["var(--font-body)", "ui-sans-serif", "system-ui", "sans-serif"],
        body: ["var(--font-body)", "ui-sans-serif", "system-ui", "sans-serif"],
        heading: ["var(--font-heading)", "ui-sans-serif", "system-ui", "sans-serif"],
        display: ["var(--font-heading)", "ui-sans-serif", "system-ui", "sans-serif"],
        serif: ["var(--font-heading)", "ui-sans-serif", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
} satisfies Config;