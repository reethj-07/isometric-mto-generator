"use client";

// Clerk is *optional*: with no publishable key the app runs exactly as before
// (no sign-in, backend in dev-bypass mode). This mirrors the backend, where a
// blank CLERK_ISSUER_URL disables enforcement. `clerkEnabled` is a build-time
// constant (NEXT_PUBLIC_* is inlined), so the conditional hook below has a stable
// call order for the life of the bundle.

import { useAuth } from "@clerk/nextjs";

export const clerkEnabled = Boolean(
  process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY,
);

/** Returns a `getToken()` that yields a Clerk JWT when auth is on, else null. */
export function useApiToken(): () => Promise<string | null> {
  if (clerkEnabled) {
    // Safe: clerkEnabled never changes at runtime, so hook order is stable.
    // eslint-disable-next-line react-hooks/rules-of-hooks
    const { getToken } = useAuth();
    return getToken;
  }
  return async () => null;
}
