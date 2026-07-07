export default function MockBadge() {
  return (
    <span
      title="No API key configured — this is labelled sample data, not read from your drawing."
      className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-800 ring-1 ring-amber-300"
    >
      <span className="inline-block h-1.5 w-1.5 rounded-full bg-amber-500" />
      MOCK DATA
    </span>
  );
}
