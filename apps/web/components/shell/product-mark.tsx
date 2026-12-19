export function ProductMark({
  size = 32,
  alt = "",
}: {
  size?: number;
  alt?: string;
}) {
  return (
    // Brand raster from public/; sized for the compact OS chrome.
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src="/brand/cortex-aion-mark.png"
      alt={alt}
      width={size}
      height={size}
      className="shrink-0"
    />
  );
}

export function ProductWordmark() {
  return (
    <span className="min-w-0 leading-none">
      <span className="block truncate text-[11px] font-semibold tracking-[0.16em] text-[var(--text)]">CORTEX</span>
      <span className="mt-0.5 block truncate text-[11px] font-semibold tracking-[0.16em] text-[var(--accent)]">
        AION
      </span>
    </span>
  );
}
