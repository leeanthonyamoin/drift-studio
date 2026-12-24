/** Glide to a section of the page. Visitors who ask their device for less motion get there at once. */
export function scrollToSection(id: string): void {
  const calm = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  document.getElementById(id)?.scrollIntoView({ behavior: calm ? "auto" : "smooth" });
}
