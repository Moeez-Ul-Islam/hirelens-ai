import type { Config } from "tailwindcss";
const config: Config = {
  darkMode: "class",
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#0f1f1d",
        muted: "#5b6b68",
        line: "#e3ebe9",
        mist: "#f6f9f8",
        accent: { DEFAULT: "#0f766e", dark: "#115e59", soft: "#ccfbf1", faint: "#f0fdfa" },
      },
      fontFamily: { sans: ["Inter", "ui-sans-system", "system-ui", "sans-serif"] },
      boxShadow: { soft: "0 1px 2px rgba(15,31,29,.04), 0 12px 32px -16px rgba(15,31,29,.12)" },
      borderRadius: { xl2: "1rem" },
    },
  },
  plugins: [],
};
export default config;
