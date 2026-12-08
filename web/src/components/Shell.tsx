"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ReactNode, useEffect, useState } from "react";

import { getUser, logout, Me, Role } from "@/lib/api";

import { cx } from "./ui";

const NAV: { href: string; label: string; roles: Role[] }[] = [
  { href: "/", label: "Dashboard", roles: ["owner", "accountant", "clerk"] },
  { href: "/deliveries/new", label: "Record delivery", roles: ["owner", "clerk"] },
  { href: "/deliveries", label: "Deliveries", roles: ["owner", "accountant", "clerk"] },
  { href: "/farmers", label: "Farmers", roles: ["owner", "accountant", "clerk"] },
  { href: "/prices", label: "Price list", roles: ["owner", "accountant", "clerk"] },
  { href: "/ledger", label: "Deductions & advances", roles: ["owner", "accountant"] },
  { href: "/payruns", label: "Pay runs", roles: ["owner", "accountant"] },
  { href: "/lots", label: "Lots & sales", roles: ["owner", "accountant"] },
  { href: "/buyers", label: "Buyers", roles: ["owner", "accountant"] },
  { href: "/reports", label: "Reports", roles: ["owner", "accountant", "clerk"] },
  { href: "/sms", label: "SMS log", roles: ["owner", "accountant"] },
  { href: "/audit", label: "Audit log", roles: ["owner", "accountant"] },
  { href: "/settings", label: "Settings", roles: ["owner"] },
];

export default function Shell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const path = usePathname();
  const [me, setMe] = useState<Me | null>(null);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const u = getUser();
    // Signed-out visitors to the home page see the public landing page; any other staff page asks them to sign in.
    if (!u) router.replace(path === "/" ? "/welcome" : "/login");
    else setMe(u);
  }, [router, path]);

  useEffect(() => setOpen(false), [path]);

  if (!me) return null;
  const items = NAV.filter((n) => n.roles.includes(me.role));
  const active = (href: string) => (href === "/" ? path === "/" : path === href || (path.startsWith(href + "/") && !items.some((i) => i.href !== href && i.href.startsWith(href) && path.startsWith(i.href))));

  return (
    <div className="min-h-screen lg:flex">
      <aside className={cx("panel fixed inset-y-0 left-0 z-40 w-64 -translate-x-full border-y-0 border-l-0 p-4 transition lg:static lg:translate-x-0", open && "translate-x-0")}>
        <Link href="/" className="mb-6 flex items-center gap-2 px-2">
          <span className="grid h-8 w-8 place-items-center rounded-lg bg-leaf-600 text-sm font-bold text-white">SP</span>
          <span className="font-semibold">ShambaPay</span>
        </Link>
        <nav className="space-y-0.5">
          {items.map((n) => (
            <Link key={n.href} href={n.href}
              className={cx("block rounded-lg px-3 py-2 text-sm", active(n.href) ? "bg-leaf-600 text-white" : "hover:bg-leaf-50 dark:hover:bg-white/5")}>
              {n.label}
            </Link>
          ))}
        </nav>
        <div className="line mt-6 border-t pt-4 text-sm">
          <p className="font-medium">{me.name}</p>
          <p className="muted text-xs capitalize">{me.role}{me.collection_point ? ` · ${me.collection_point.name}` : ""}</p>
          <p className="muted text-xs">{me.organization.name}</p>
          <button className="mt-3 text-xs font-medium text-leaf-600 hover:underline" onClick={() => { logout(); router.replace("/login"); }}>
            Sign out
          </button>
        </div>
      </aside>
      {open && <div className="fixed inset-0 z-30 bg-black/30 lg:hidden" onClick={() => setOpen(false)} />}
      <div className="min-w-0 flex-1">
        <header className="panel sticky top-0 z-20 flex items-center gap-3 border-x-0 border-t-0 px-4 py-3 lg:hidden">
          <button onClick={() => setOpen(true)} aria-label="Menu" className="text-xl">☰</button>
          <span className="font-semibold">ShambaPay</span>
        </header>
        <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:py-8">{children}</main>
      </div>
    </div>
  );
}
