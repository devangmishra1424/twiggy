import { ChevronLeft, ChevronRight } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";

interface Props {
  children: ReactNode;
  /** For the row itself, such as its gaps and its padding at the ends. */
  className?: string;
  /** On a dark surface the arrows have to be light. */
  isDark?: boolean;
}

/** A row that scrolls sideways. Fingers swipe it; a mouse gets arrows, which are not needed with a
 * keyboard, since moving to a card scrolls to it. */
export function Carousel({ children, className = "gap-3", isDark = false }: Props) {
  const row = useRef<HTMLDivElement>(null);
  const [more, setMore] = useState({ back: false, on: false });
  const look = useCallback(() => {
    const at = row.current;
    if (!at) return; // it can be called once more while the row is being taken away
    const back = at.scrollLeft > 4;
    const on = at.scrollLeft + at.clientWidth < at.scrollWidth - 4;
    setMore((now) => (now.back === back && now.on === on ? now : { back, on }));
  }, []);
  useEffect(look); // after every change of what is in it
  useEffect(() => {
    const sizes = new ResizeObserver(look);
    sizes.observe(row.current!);
    return () => sizes.disconnect();
  }, [look]);

  const move = (way: 1 | -1) =>
    row.current!.scrollBy({ left: way * row.current!.clientWidth * 0.8, behavior: "smooth" });
  const arrow = `absolute top-1/2 z-10 hidden size-9 -translate-y-1/2 items-center justify-center rounded-full shadow-lift pointer-fine:flex ${isDark ? "bg-surface text-ink" : "bg-surface text-ink ring-1 ring-line"}`;

  return (
    <div className="relative">
      <div ref={row} onScroll={look} className={`scroll-row flex snap-x ${className}`}>
        {children}
      </div>
      {more.back && (
        <button
          type="button"
          tabIndex={-1}
          aria-hidden
          onClick={() => move(-1)}
          className={`${arrow} left-0`}
        >
          <ChevronLeft className="size-5" />
        </button>
      )}
      {more.on && (
        <button
          type="button"
          tabIndex={-1}
          aria-hidden
          onClick={() => move(1)}
          className={`${arrow} right-0`}
        >
          <ChevronRight className="size-5" />
        </button>
      )}
    </div>
  );
}
