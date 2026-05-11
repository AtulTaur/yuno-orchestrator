/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        display: ['"Space Grotesk"', "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "monospace"],
        body: ['"Inter"', "system-ui", "sans-serif"],
      },
      colors: {
        ink: {
          950: "#0a0a0b",
          900: "#111114",
          800: "#1a1a1f",
          700: "#2a2a32",
          600: "#3a3a45",
          500: "#5a5a68",
          400: "#8a8a98",
          300: "#b8b8c5",
          200: "#dcdce4",
          100: "#f0f0f4",
        },
        accent: {
          DEFAULT: "#d4ff3a",
          muted: "#9fc02c",
        },
      },
    },
  },
  plugins: [],
};
