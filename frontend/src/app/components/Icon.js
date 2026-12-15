const PATHS = {
  search: ["M11 19a8 8 0 100-16 8 8 0 000 16z", "M21 21l-4.35-4.35"],
  shield: ["M12 3l8 3v6c0 4.5-3.4 8.3-8 9-4.6-.7-8-4.5-8-9V6l8-3z", "M9 12l2 2 4-4"],
  chart: ["M4 20V10M10 20V4M16 20v-8M22 20H2"],
  flag: ["M5 21V4M5 4h11l-2 4 2 4H5"],
  alert: ["M12 3l10 18H2L12 3z", "M12 10v5M12 18v.01"],
  cart: ["M3 4h2l2.4 11h10.2l2-8H6", "M9 20h.01M17 20h.01"],
  wallet: ["M3 7a2 2 0 012-2h13v4", "M3 7v10a2 2 0 002 2h15a1 1 0 001-1v-8a1 1 0 00-1-1H5a2 2 0 01-2-2z", "M16 14h2"],
  globe: ["M12 21a9 9 0 100-18 9 9 0 000 18z", "M3 12h18", "M12 3c2.5 2.5 3.5 5.5 3.5 9S14.5 18.5 12 21c-2.5-2.5-3.5-5.5-3.5-9S9.5 5.5 12 3z"],
  phone: ["M5 4h4l2 5-2.5 1.5a11 11 0 005 5L15 13l5 2v4a2 2 0 01-2 2A16 16 0 013 6a2 2 0 012-2z"],
  store: ["M4 9l1-5h14l1 5", "M4 9a2.5 2.5 0 005 0 2.5 2.5 0 006 0 2.5 2.5 0 005 0", "M5 12v8h14v-8"],
  megaphone: ["M3 11v2a1 1 0 001 1h3l7 4V6L7 10H4a1 1 0 00-1 1z", "M18 9a4 4 0 010 6"],
    bell: ["M18 8a6 6 0 10-12 0c0 7-3 9-3 9h18s-3-2-3-9", "M13.7 21a2 2 0 01-3.4 0"],
  user: ["M12 12a4 4 0 100-8 4 4 0 000 8z", "M4 21a8 8 0 0116 0"],
  link: ["M10 14a4 4 0 005.7 0l3-3a4 4 0 00-5.7-5.7l-1 1", "M14 10a4 4 0 00-5.7 0l-3 3A4 4 0 0011 18.7l1-1"],
  check: ["M5 12l5 5L20 7"],
  x: ["M6 6l12 12M18 6L6 18"],
  arrow: ["M5 12h14M13 6l6 6-6 6"],
};

export default function Icon({ name, className = "w-6 h-6" }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      {(PATHS[name] || []).map((d, i) => (
        <path key={i} d={d} />
      ))}
    </svg>
  );
}