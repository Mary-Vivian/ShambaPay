"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ReactNode, useEffect, useState } from "react";

import { getUser, logout, Me } from "@/lib/api";

import { Icon } from "./icons";
import { NAV_SECTIONS, navItemFor } from "./nav";
import { cx } from "./ui";

function initials(name: string) {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]?.toUpperCase()).join("");
}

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
  const current = navItemFor(path);
  const sections = NAV_SECTIONS.map((s) => ({ ...s, items: s.items.filter((i) => i.roles.includes(me.role)) })).filter((s) => s.items.length);

  return (
    <div className="min-h-screen lg:flex">
      <aside
        className={cx(
          "fixed inset-y-0 left-0 z-40 w-64 shrink-0 -translate-x-full bg-gradient-to-b from-leaf-900 via-leaf-800 to-leaf-700 text-white transition lg:static lg:translate-x-0",
          open && "translate-x-0",
        )}
      >
        <div className="flex h-full flex-col lg:sticky lg:top-0 lg:h-screen">
        <Link href="/" className="flex items-center gap-3 px-5 pb-5 pt-6">
          <span className="grid h-10 w-10 place-items-center rounded-xl bg-white/15 text-lime-300 ring-1 ring-white/20">
            <Icon name="leaf" className="h-6 w-6" />
          </span>
          <span className="min-w-0">
            <span className="block text-lg font-semibold leading-tight">ShambaPay</span>
            <span className="block truncate text-xs text-white/60">{me.organization.name}</span>
          </span>
        </Link>
        <nav className="flex-1 space-y-5 overflow-y-auto px-3 pb-4">
          {sections.map((s) => (
            <div key={s.title}>
              <p className="px-3 pb-1.5 text-[11px] font-semibold uppercase tracking-wider text-white/45">{s.title}</p>
              <div className="space-y-0.5">
                {s.items.map((n) => {
                  const on = current?.href === n.href;
                  return (
                    <Link
                      key={n.href}
                      href={n.href}
                      className={cx(
                        "flex items-center gap-3 rounded-xl px-3 py-2 text-sm transition",
                        on ? "bg-white font-semibold text-leaf-800 shadow-sm" : "text-white/80 hover:bg-white/10 hover:text-white",
                      )}
                    >
                      <Icon name={n.icon} className={cx("h-[18px] w-[18px]", on ? "text-leaf-600" : "text-white/70")} />
                      {n.label}
                    </Link>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>
        <div className="m-3 rounded-2xl bg-white/10 p-3 ring-1 ring-white/10">
          <div className="flex items-center gap-3">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-lime-300 text-sm font-semibold text-leaf-900">{initials(me.name)}</span>
            <div className="min-w-0">
              <p className="truncate text-sm font-medium">{me.name}</p>
              <p className="truncate text-xs capitalize text-white/60">{me.role}{me.collection_point ? ` · ${me.collection_point.name}` : ""}</p>
            </div>
          </div>
          <button
            className="mt-3 flex w-full items-center justify-center gap-2 rounded-lg bg-white/10 px-3 py-1.5 text-xs font-medium text-white/90 hover:bg-white/20"
            onClick={() => { logout(); router.replace("/login"); }}
          >
            <Icon name="logout" className="h-4 w-4" /> Sign out
          </button>
        </div>
        </div>
      </aside>
      {open && <div className="fixed inset-0 z-30 bg-black/40 lg:hidden" onClick={() => setOpen(false)} />}
      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-20 flex items-center gap-3 bg-gradient-to-r from-leaf-900 to-leaf-700 px-4 py-3 text-white lg:hidden">
          <button onClick={() => setOpen(true)} aria-label="Menu"><Icon name="menu" className="h-6 w-6" /></button>
          <Icon name="leaf" className="h-5 w-5 text-lime-300" />
          <span className="font-semibold">ShambaPay</span>
          {current && <span className="ml-auto truncate text-sm text-white/70">{current.label}</span>}
        </header>
        <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:py-8">{children}</main>
      </div>
    </div>
  );
}
