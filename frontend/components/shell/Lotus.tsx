/** Small lotus glyph used beside the wordmark (echoes the wallpaper). */
export function Lotus({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 24" fill="none" aria-hidden="true" className={className}>
      <path d="M16 2c2.6 3.2 3.6 6.8 0 12-3.6-5.2-2.6-8.8 0-12Z" fill="currentColor" opacity=".9" />
      <path d="M8 6c3.8.8 6.2 3.4 6.4 9.4C9 14.4 6.8 11 8 6Z" fill="currentColor" opacity=".65" />
      <path d="M24 6c-1.2 5-1 8.4-6.4 9.4.2-6 2.6-8.6 6.4-9.4Z" fill="currentColor" opacity=".65" />
      <path d="M2 12c4.4-.4 8.4 1.8 11 8-5.6.4-10-2-11-8Z" fill="currentColor" opacity=".4" />
      <path d="M30 12c-1 6-5.4 8.4-11 8 2.6-6.2 6.6-8.4 11-8Z" fill="currentColor" opacity=".4" />
    </svg>
  );
}
