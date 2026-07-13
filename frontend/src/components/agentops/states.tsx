import { AlertTriangle, LoaderCircle, SearchX } from "lucide-react";

export function LoadingState({ label }: { label: string }) {
  return (
    <div
      className="text-muted-foreground flex min-h-32 items-center justify-center gap-2 text-sm"
      role="status"
    >
      <LoaderCircle className="size-4 animate-spin" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}

export function EmptyState({ label }: { label: string }) {
  return (
    <div className="text-muted-foreground flex min-h-32 flex-col items-center justify-center gap-2 px-4 text-center text-sm">
      <SearchX className="size-5" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}

export function ErrorState({ label }: { label: string }) {
  return (
    <div
      className="flex min-h-32 items-center justify-center gap-2 px-4 text-center text-sm text-red-700 dark:text-red-300"
      role="alert"
    >
      <AlertTriangle className="size-4 shrink-0" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}
