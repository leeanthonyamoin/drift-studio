import type { IconName } from "./Icon";

/** The public view pages, in nav order. Each links to the owner screen that edits it (login required). */
export type PageLink = {
  key: string;
  title: string;
  description: string;
  href: string;
  icon: IconName;
  editHref: string;
};

export const PAGES: PageLink[] = [
  { key: "classes", title: "Classes", description: "This week's schedule, coaches and prices.", href: "/classes", icon: "calendar", editHref: "/owner/classes" },
  { key: "rental", title: "Studio rental", description: "The dance hall, rates and rental rules.", href: "/rental", icon: "store", editHref: "/owner/studio" },
  { key: "contact", title: "Contact and location", description: "Address, phone, email and socials.", href: "/contact", icon: "pin", editHref: "/owner/studio" },
  { key: "faqs", title: "FAQs", description: "Answers the assistant can give.", href: "/faqs", icon: "help", editHref: "/owner/faqs" },
];

/** The two big buttons on the home page. Contact and FAQs stay in the top bar and the footer. */
export const HOME_PAGES = PAGES.filter((p) => p.key === "classes" || p.key === "rental");

export const PAGE = Object.fromEntries(PAGES.map((p) => [p.key, p])) as Record<string, PageLink>;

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
