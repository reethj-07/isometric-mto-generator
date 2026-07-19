import { SignIn } from "@clerk/nextjs";

// Rendered at request time (Clerk needs runtime context), never prerendered.
export const dynamic = "force-dynamic";

export default function SignInPage() {
  return (
    <div className="flex justify-center py-8">
      <SignIn />
    </div>
  );
}
