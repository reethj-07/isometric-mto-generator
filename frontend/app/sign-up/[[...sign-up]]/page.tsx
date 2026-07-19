import { SignUp } from "@clerk/nextjs";

// Rendered at request time (Clerk needs runtime context), never prerendered.
export const dynamic = "force-dynamic";

export default function SignUpPage() {
  return (
    <div className="flex justify-center py-8">
      <SignUp />
    </div>
  );
}
