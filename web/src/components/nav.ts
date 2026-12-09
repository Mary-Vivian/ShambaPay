import type { Role } from "@/lib/api";

import type { IconName } from "./icons";

export interface NavItem { href: string; label: string; icon: IconName; roles: Role[] }

export const NAV_SECTIONS: { title: string; items: NavItem[] }[] = [
  {
    title: "Daily work",
    items: [
      { href: "/", label: "Dashboard", icon: "home", roles: ["owner", "accountant", "clerk"] },
      { href: "/deliveries/new", label: "Record delivery", icon: "record", roles: ["owner", "clerk"] },
      { href: "/deliveries", label: "Deliveries", icon: "deliveries", roles: ["owner", "accountant", "clerk"] },
      { href: "/farmers", label: "Farmers", icon: "farmers", roles: ["owner", "accountant", "clerk"] },
      { href: "/prices", label: "Price list", icon: "prices", roles: ["owner", "accountant", "clerk"] },
    ],
  },
  {
    title: "Money",
    items: [
      { href: "/ledger", label: "Deductions & advances", icon: "deductions", roles: ["owner", "accountant"] },
      { href: "/payruns", label: "Pay runs", icon: "payruns", roles: ["owner", "accountant"] },
      { href: "/lots", label: "Lots & sales", icon: "lots", roles: ["owner", "accountant"] },
      { href: "/buyers", label: "Buyers", icon: "buyers", roles: ["owner", "accountant"] },
    ],
  },
  {
    title: "Records",
    items: [
      { href: "/reports", label: "Reports", icon: "reports", roles: ["owner", "accountant", "clerk"] },
      { href: "/sms", label: "SMS log", icon: "sms", roles: ["owner", "accountant"] },
      { href: "/audit", label: "Audit log", icon: "audit", roles: ["owner", "accountant"] },
      { href: "/settings", label: "Settings", icon: "settings", roles: ["owner"] },
    ],
  },
];

const ALL = NAV_SECTIONS.flatMap((s) => s.items);

/** The menu item a path belongs to: the longest matching link, so /deliveries/new is not "Deliveries". */
export function navItemFor(path: string): NavItem | undefined {
  if (path === "/") return ALL[0];
  return ALL.filter((i) => i.href !== "/" && (path === i.href || path.startsWith(i.href + "/")))
    .sort((a, b) => b.href.length - a.href.length)[0];
}
