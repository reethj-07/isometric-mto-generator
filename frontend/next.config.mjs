/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Enables `next build` to produce a lean standalone server for the Docker image.
  output: "standalone",
  // TypeScript type-checking stays ON (catches contract drift); ESLint is not
  // wired up in this project, so don't block builds on it.
  eslint: { ignoreDuringBuilds: true },
};

export default nextConfig;
