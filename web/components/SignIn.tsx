/** Clerk sign-in around the site (spec-122 R1, T1.2). Only the publishable key reaches the browser. A build
 * without a Clerk key (the private tester app, decision 39) runs without sign-in: Vercel's login guards it. */
import { ClerkProvider } from "@clerk/nextjs";
import type { ReactNode } from "react";

export function clerkEnabled(env: Record<string, string | undefined> = process.env): boolean {
  return Boolean(env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY);
}

export function SignIn({ children }: { children: ReactNode }) {
  return clerkEnabled() ? <ClerkProvider>{children}</ClerkProvider> : <>{children}</>;
}
