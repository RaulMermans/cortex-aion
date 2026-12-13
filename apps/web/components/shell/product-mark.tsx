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
      className="shrink-0 rounded-full bg-black"
    />
  );
}
