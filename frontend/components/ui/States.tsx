import { Card } from "./Card";
import { Button } from "./Button";

export function LoadingCard({ label = "Loading…" }: { label?: string }) {
  return (
    <Card aria-busy="true">
      <p className="text-ink-2">{label}</p>
    </Card>
  );
}

export function ErrorCard({ error, onRetry }: { error: Error; onRetry?: () => void }) {
  return (
    <Card role="alert" className="border-bad/60">
      <p className="font-medium text-bad-soft">Couldn’t reach the backend</p>
      <p className="mt-1 text-sm text-ink-2">{error.message}</p>
      {onRetry && (
        <Button variant="outline" className="mt-3 min-h-11 text-base" onClick={onRetry}>
          Try again
        </Button>
      )}
    </Card>
  );
}

export function EmptyCard({ title, hint }: { title: string; hint?: string }) {
  return (
    <Card>
      <p className="font-display text-xl text-ink">{title}</p>
      {hint && <p className="mt-1 text-sm text-ink-2">{hint}</p>}
    </Card>
  );
}
