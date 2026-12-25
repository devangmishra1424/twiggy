/** A small brass lamp with a flame: Genie's face. */
export const Lamp = ({ className }: { className?: string }) => (
  <svg viewBox="0 0 40 40" className={className} aria-hidden>
    <circle cx="20" cy="20" r="20" fill="#114a35" />
    <path d="M31 9c3 3 2 7-1 8-3-1-4-4-2-6 1 1 2 0 3-2Z" fill="#ff9d2e" />
    <path d="M8 21h17c1-2 3-3 6-3-1 7-6 11-13 11S8 26 8 21Z" fill="#f5b82e" />
    <path d="M8 23c-4-1-4-5 0-5" fill="none" stroke="#f5b82e" strokeWidth="2" />
    <path d="M12 21c0-3 3-5 5-5s5 2 5 5Z" fill="#ffd973" />
    <circle cx="17" cy="14.5" r="1.6" fill="#f5b82e" />
    <path d="M13 32h10l-2-3h-6Z" fill="#d99a12" />
  </svg>
);

/** Rising from the lamp while Genie is at work. */
export const Smoke = () => (
  <svg viewBox="0 0 24 24" className="absolute -top-3.5 left-4 size-6" aria-hidden>
    <path className="wisp" d="M8 22c-3-4 4-5 3-9s-3-4-1-8" />
    <path className="wisp [animation-delay:-0.8s]" d="M14 22c3-3-2-6 1-9s5-3 3-9" />
  </svg>
);
