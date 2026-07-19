"use client";

import { ClerkProvider } from "@clerk/nextjs";
import { clerkEnabled } from "@/lib/clerk";

/**
 * Wraps the app in ClerkProvider only when a publishable key is configured.
 * Without a key the app renders normally (no auth), matching the backend's
 * dev-bypass mode — so the project stays runnable with zero external setup.
 */
export default function AuthProvider({ children }: { children: React.ReactNode }) {
  if (!clerkEnabled) return <>{children}</>;
  return <ClerkProvider>{children}</ClerkProvider>;
}
