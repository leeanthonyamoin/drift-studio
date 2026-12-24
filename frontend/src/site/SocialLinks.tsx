import { Icon, SOCIAL_ICONS, socialName } from "./Icon";

/** The studio's social pages as round icon buttons, named for screen readers and on hover. */
export function SocialLinks({ social, className, size }: { social: Record<string, string>; className: string; size: number }) {
  return Object.entries(social).map(([key, url]) => (
    <a key={key} className={className} href={url} target="_blank" rel="noopener" aria-label={socialName(key)} title={socialName(key)}>
      <Icon name={SOCIAL_ICONS[key] ?? "external"} size={size} />
    </a>
  ));
}
