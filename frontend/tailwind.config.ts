import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        brand: {
          DEFAULT: "#0f766e", // teal-700 — engineering / industrial feel
          dark: "#115e59",
        },
      },
    },
  },
  plugins: [],
};

export default config;
