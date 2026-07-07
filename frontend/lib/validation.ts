// Client-side upload validation (mirrors the server's rules for fast feedback).

export const MAX_UPLOAD_MB = 20;
const MAX_BYTES = MAX_UPLOAD_MB * 1024 * 1024;

const ACCEPTED_TYPES = new Set([
  "application/pdf",
  "image/png",
  "image/jpeg",
  "image/jpg",
]);
const ACCEPTED_EXT = [".pdf", ".png", ".jpg", ".jpeg"];

export function validateFile(file: File): string | null {
  const nameOk = ACCEPTED_EXT.some((ext) =>
    file.name.toLowerCase().endsWith(ext),
  );
  const typeOk = ACCEPTED_TYPES.has(file.type) || nameOk;
  if (!typeOk) {
    return "Unsupported file type. Please upload a PDF, PNG or JPG.";
  }
  if (file.size === 0) {
    return "That file is empty.";
  }
  if (file.size > MAX_BYTES) {
    return `File is too large (max ${MAX_UPLOAD_MB} MB).`;
  }
  return null;
}
