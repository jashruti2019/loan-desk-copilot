// Plain SVG icons: the logo mark (a blue document with a white tick) and small line icons.
// All are decorative (aria-hidden): the words next to them carry the meaning.

export function LogoMark({ size = 30 }) {
  return (
    <svg className="logo-mark" width={size} height={size} viewBox="0 0 32 32" aria-hidden="true">
      <path d="M8 3.5h11l6.5 6.5v17a1.5 1.5 0 0 1-1.5 1.5H8A1.5 1.5 0 0 1 6.5 27V5A1.5 1.5 0 0 1 8 3.5z"
            fill="#2457D6" />
      <path d="M19 3.5V10h6.5" fill="#1B43A8" />
      <path d="M11 18.5l3.6 3.6 6.9-7.6" fill="none" stroke="#FFFFFF" strokeWidth="2.6"
            strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

const Line = ({ children, size = 20 }) => (
  <svg className="icon" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
       strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{children}</svg>
);

export const IncomeIcon = () => (      // money arriving
  <Line><rect x="3" y="6" width="18" height="13" rx="2" /><path d="M12 2.5v7M9 7l3 3 3-3" /><circle cx="12" cy="14.5" r="2" /></Line>
);
export const RepeatIcon = () => (      // monthly repayments
  <Line><rect x="3.5" y="5" width="17" height="15" rx="2" /><path d="M3.5 9.5h17M8 3v4M16 3v4" /><path d="M9 14.5h6M13 12.5l2 2-2 2" /></Line>
);
export const LoanIcon = () => (        // the new loan's EMI
  <Line><rect x="5" y="3" width="14" height="18" rx="2" /><path d="M8.5 7h7M8.5 11h1M12 11h1M15 11h.5M8.5 14.5h1M12 14.5h1M15 14.5h.5M8.5 18h1M12 18h3.5" /></Line>
);
export const BalanceIcon = () => (     // bank balance
  <Line><path d="M3 9.5 12 4l9 5.5M4.5 20.5h15M6 10.5v7M10 10.5v7M14 10.5v7M18 10.5v7" /></Line>
);
export const FileIcon = ({ kind }) => (
  <svg className="file-icon" width="34" height="40" viewBox="0 0 34 40" aria-hidden="true">
    <path d="M4 1.5h18l10 10V37a1.5 1.5 0 0 1-1.5 1.5H4A1.5 1.5 0 0 1 2.5 37V3A1.5 1.5 0 0 1 4 1.5z"
          fill="#fff" stroke="#A9B6CC" strokeWidth="1.5" />
    <path d="M22 1.5v10h10" fill="#EEF2F9" stroke="#A9B6CC" strokeWidth="1.5" strokeLinejoin="round" />
    <rect x="5" y="22" width={kind === "json" ? 22 : 20} height="10" rx="2" fill={kind === "json" ? "#2457D6" : "#1B3F9C"} />
    <text x={kind === "json" ? 16 : 15} y="29.6" textAnchor="middle" fontSize="7" fontWeight="700" fill="#fff"
          fontFamily="inherit">{kind === "json" ? "JSON" : "PDF"}</text>
  </svg>
);
export const CheckIcon = () => <Line size={16}><path d="M5 12.5l4.5 4.5L19 7.5" /></Line>;
export const ArrowLeft = () => <Line size={16}><path d="M19 12H5M11 6l-6 6 6 6" /></Line>;
