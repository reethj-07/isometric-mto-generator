import { FlatCompat } from "@eslint/eslintrc";

// Next.js ships its ESLint rules as a legacy "extends" config; FlatCompat bridges
// it into ESLint 9's flat config so `eslint .` runs non-interactively (no more
// deprecated `next lint` prompt).
const compat = new FlatCompat({ baseDirectory: import.meta.dirname });

const config = [
  ...compat.extends("next/core-web-vitals", "next/typescript"),
  { ignores: [".next/**", "node_modules/**", "next-env.d.ts"] },
];

export default config;
