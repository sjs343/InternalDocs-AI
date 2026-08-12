interface Props {
  size?: number;
}

export function Logo({ size = 28 }: Props) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className="logo-mark"
      aria-hidden="true"
    >
      <rect width="32" height="32" rx="8" fill="url(#logo-gradient)" />
      <path
        d="M10 9.5C10 8.67157 10.6716 8 11.5 8H17L22 13V22.5C22 23.3284 21.3284 24 20.5 24H11.5C10.6716 24 10 23.3284 10 22.5V9.5Z"
        fill="white"
        fillOpacity="0.92"
      />
      <path d="M17 8L22 13H18C17.4477 13 17 12.5523 17 12V8Z" fill="white" fillOpacity="0.55" />
      <rect x="12.5" y="16" width="7" height="1.4" rx="0.7" fill="#3457d5" />
      <rect x="12.5" y="19" width="7" height="1.4" rx="0.7" fill="#3457d5" />
      <rect x="12.5" y="22" width="4" height="1.4" rx="0.7" fill="#3457d5" opacity="0.6" />
      <defs>
        <linearGradient id="logo-gradient" x1="0" y1="0" x2="32" y2="32" gradientUnits="userSpaceOnUse">
          <stop stopColor="#4f6ef0" />
          <stop offset="1" stopColor="#2a46b3" />
        </linearGradient>
      </defs>
    </svg>
  );
}
