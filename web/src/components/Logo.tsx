type Props = {
  className?: string;
  /** Show the "metrobite" wordmark next to the icon. */
  withWordmark?: boolean;
};

/** MetroBite mark: a metro-line roundel with a bite taken out of it. */
export function Logo({ className = "", withWordmark = true }: Props) {
  return (
    <span className={`inline-flex items-center gap-2 ${className}`}>
      <LogoIcon className="h-8 w-8" />
      {withWordmark && (
        <span className="text-lg font-bold tracking-tight text-stone-900">
          metro<span className="text-brand-500">bite</span>
        </span>
      )}
    </span>
  );
}

export function LogoIcon({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 64 64" className={className} aria-hidden="true">
      <defs>
        <mask id="metrobite-bite">
          <rect width="64" height="64" fill="#fff" />
          <circle cx="56" cy="10" r="10" fill="#000" />
          <circle cx="61" cy="23" r="6" fill="#000" />
        </mask>
      </defs>
      <circle cx="32" cy="32" r="28" fill="#E4572E" mask="url(#metrobite-bite)" />
      <rect x="10" y="28" width="44" height="8" rx="4" fill="#fff" />
      <circle cx="32" cy="32" r="7" fill="#fff" />
      <circle cx="32" cy="32" r="3.5" fill="#E4572E" />
    </svg>
  );
}
