import type { IconName } from "./Icon";

/** The public view pages, in nav order. */
export type PageLink = {
  key: string;
  title: string;
  description: string;
  href: string;
  icon: IconName;
};

export const PAGES: PageLink[] = [
  { key: "about", title: "About", description: "How the studio started and who is behind it.", href: "/about", icon: "store" },
  { key: "classes", title: "Classes", description: "This week's schedule, coaches and prices.", href: "/classes", icon: "calendar" },
  { key: "rental", title: "Studio rental", description: "The dance hall, rates and rental rules.", href: "/rental", icon: "store" },
  { key: "contact", title: "Contact", description: "Address, phone, email and socials.", href: "/contact", icon: "pin" },
  { key: "faqs", title: "FAQs", description: "Common questions about the studio.", href: "/faqs", icon: "help" },
];

/** Linked from the footer and the forms, not the menu. */
export const LEGAL_PAGES = [
  { key: "privacy", title: "Privacy Policy", href: "/privacy" },
  { key: "terms", title: "Terms & Conditions", href: "/terms" },
];

export const PAGE: Record<string, { title: string }> = Object.fromEntries([...PAGES, ...LEGAL_PAGES].map((p) => [p.key, p]));

/** People-free photos from the owner's studio gallery, shown on the rental page, largest first. */
export const GALLERY = [
  { file: "hall-bright.jpg", width: 800, height: 600, caption: "Dance hall", alt: "The dance hall with its long mirror wall, polished concrete floor and the Drift sign." },
  { file: "hall-tall.jpg", width: 600, height: 800, caption: "Full length of the hall", alt: "Looking down the length of the dance hall towards the sign wall and the front desk." },
  { file: "hall-daylight.jpg", width: 800, height: 600, caption: "Daylight windows", alt: "Floor-to-ceiling windows letting daylight into the hall, with the mirror wall on the right." },
  { file: "sign-and-speakers.jpg", width: 800, height: 600, caption: "JBL PartyBox 320", alt: "The lit Drift Studio sign with the speakers beside the mirror wall." },
  { file: "hall-evening.jpg", width: 800, height: 600, caption: "Evening lighting", alt: "The hall in the evening with dimmed lights and spotlights on the sign." },
  { file: "sign-wall-daylight.jpg", width: 800, height: 600, caption: "Mirror wall", alt: "The 4 ft by 8 ft mirror panels along one wall, in daylight." },
  { file: "hall-wide.jpg", width: 800, height: 450, caption: "Open floor", alt: "A wide view of the open floor, pillars and the front area." },
];
