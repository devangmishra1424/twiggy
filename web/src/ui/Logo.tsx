/** A twig with three leaves. The same as public/icon.svg. */
export const Logo = ({ className = "size-8" }: { className?: string }) => (
  <svg viewBox="0 0 32 32" className={className} aria-hidden>
    <path
      d="M9 28C13 22 16 16 18 6"
      fill="none"
      stroke="#ffc530"
      strokeWidth="2.6"
      strokeLinecap="round"
    />
    <path d="M18 7c1-4 5-6 10-5 0 5-4 9-10 8Z" fill="#9cc8a0" />
    <path d="M16 15C9 16 4 13 3 7c6-1 11 2 13 8Z" fill="#3b8f5a" />
    <path d="M14 20c4-6 10-7 15-4-2 6-9 8-15 4Z" fill="#63b36f" />
  </svg>
);
