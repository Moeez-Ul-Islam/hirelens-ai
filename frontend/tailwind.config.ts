import type { Config } from "tailwindcss";
const config: Config = {
  darkMode: "class",
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: { extend: {
    colors: { ink:"#0c1a17", muted:"#54665f", line:"#e0eae6", mist:"#f5f8f7",
      accent:{DEFAULT:"#0b7263",dark:"#08594d",soft:"#c9efe6",faint:"#ecf7f3"} },
    fontFamily:{sans:["var(--font-inter)","ui-sans-system","system-ui","sans-serif"]},
    boxShadow:{soft:"0 1px 2px rgba(12,26,23,.04),0 16px 40px -24px rgba(12,26,23,.18)",
      lift:"0 2px 4px rgba(12,26,23,.05),0 24px 48px -24px rgba(11,114,99,.30)",
      nav:"0 16px 44px -20px rgba(12,26,23,.25)"},
    borderRadius:{xl2:"1.25rem"},
    keyframes:{"fade-up":{from:{opacity:"0",transform:"translateY(10px)"},to:{opacity:"1",transform:"translateY(0)"}},
      "bar-slide":{"0%":{transform:"translateX(-110%)"},"100%":{transform:"translateX(320%)"}}},
    animation:{"fade-up":"fade-up .55s cubic-bezier(.22,1,.36,1) both","bar-slide":"bar-slide 1.2s ease-in-out infinite"},
  }},
  plugins:[],
};
export default config;
