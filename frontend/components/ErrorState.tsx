import Link from "next/link";

export default function ErrorState({
  title = "Something went wrong",
  message,
  code,
}: {
  title?: string;
  message: string;
  code?: string;
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 rounded-xl border border-red-200 bg-red-50 p-12 text-center">
      <div className="flex h-10 w-10 items-center justify-center rounded-full bg-red-100 text-red-600">
        !
      </div>
      <div>
        <p className="font-semibold text-red-800">{title}</p>
        <p className="mt-1 text-sm text-red-700">{message}</p>
        {code && <p className="mt-1 text-xs text-red-400">code: {code}</p>}
      </div>
      <Link
        href="/"
        className="mt-2 rounded-md bg-brand px-4 py-2 text-sm font-medium text-white hover:bg-brand-dark"
      >
        Upload another drawing
      </Link>
    </div>
  );
}
