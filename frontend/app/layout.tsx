import type { Metadata } from "next";
import Link from "next/link";
import AuthHeader from "@/components/AuthHeader";
import AuthProvider from "@/components/AuthProvider";
import "./globals.css";

export const metadata: Metadata = {
  title: "Isometric → MTO Generator",
  description:
    "Upload a piping isometric drawing and generate a Material Take-Off (MTO) with CSV export.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="min-h-screen flex flex-col">
        <AuthProvider>
          <header className="border-b border-slate-200 bg-white">
            <div className="mx-auto max-w-6xl px-4 py-3 flex items-center justify-between">
              <Link href="/" className="flex items-center gap-2">
                <span className="inline-flex h-8 w-8 items-center justify-center rounded bg-brand text-white font-bold">
                  M
                </span>
                <span className="font-semibold text-slate-900">
                  Isometric → MTO Generator
                </span>
              </Link>
              <div className="flex items-center gap-4">
                <a
                  href={`${process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"}/docs`}
                  target="_blank"
                  rel="noreferrer"
                  className="text-sm text-brand hover:underline"
                >
                  API docs
                </a>
                <AuthHeader />
              </div>
            </div>
          </header>

          <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8">{children}</main>

          <footer className="border-t border-slate-200 bg-white">
            <div className="mx-auto max-w-6xl px-4 py-4 text-xs text-slate-500">
              Piping isometric → Material Take-Off. Runs a Gemini vision pipeline
              with a labelled mock fallback when no API key is configured.
            </div>
          </footer>
        </AuthProvider>
      </body>
    </html>
  );
}
