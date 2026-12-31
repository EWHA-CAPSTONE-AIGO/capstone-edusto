import type { Route } from "next";
import Link from "next/link";

type Props = { title: string; links: { href: Route; label: string }[] };

export function SiteHeader({ title, links }: Props) {
  return (
    <header className="site-header">
      <Link href="/">EduSTO</Link>
      <span>{title}</span>
      <nav aria-label={`${title} 메뉴`}>
        {links.map((link) => (
          <Link key={link.href} href={link.href}>
            {link.label}
          </Link>
        ))}
      </nav>
    </header>
  );
}
