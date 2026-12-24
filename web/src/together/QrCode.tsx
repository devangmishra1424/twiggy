import { useEffect, useState } from "react";

const MARGIN = 4; // squares of white around it, or a camera can't find it

/** For the phone of someone who sits at the same table. Its library comes only when it is needed. */
export function QrCode({ text, className }: { text: string; className?: string }) {
  const [code, setCode] = useState<{ size: number; path: string } | null>(null);
  useEffect(() => {
    let isCurrent = true;
    import("uqr")
      .then(({ encode }) => {
        const { size, data } = encode(text, { ecc: "M", border: 0 });
        const path = data.flatMap((row, y) =>
          row.map((isDark, x) => (isDark ? `M${x} ${y}h1v1h-1z` : "")),
        );
        if (isCurrent) setCode({ size, path: path.join("") });
      })
      .catch(() => {}); // the link stands next to it
    return () => {
      isCurrent = false;
    };
  }, [text]);

  if (!code) return <div className={`loading ${className}`} />;
  const side = code.size + 2 * MARGIN;
  return (
    <svg
      viewBox={`${-MARGIN} ${-MARGIN} ${side} ${side}`}
      role="img"
      aria-label="QR code of the link"
      shapeRendering="crispEdges"
      className={`bg-white text-leaf-950 ${className}`}
    >
      <path d={code.path} fill="currentColor" />
    </svg>
  );
}
