import Link from "next/link";
import { ReactNode } from "react";

import { PHOTOS, srcSet } from "@/lib/photos";

/** Full-screen farm photo behind the sign-in and sign-up forms. */
export function PhotoBackdrop() {
  return (
    <>
      <img
        src={PHOTOS.fields.src(1920)}
        srcSet={srcSet(PHOTOS.fields.src)}
        sizes="100vw"
        alt=""
        className="absolute inset-0 h-full w-full object-cover"
      />
      <div aria-hidden className="absolute inset-0 bg-gradient-to-r from-black/75 via-black/45 to-black/20" />
      <div aria-hidden className="absolute inset-0 bg-gradient-to-t from-black/50 via-transparent to-black/30" />
    </>
  );
}

export function PhotoCredit({ className = "" }: { className?: string }) {
  return (
    <a href={PHOTOS.fields.creditUrl} target="_blank" rel="noreferrer" className={`text-[11px] text-white/55 hover:text-white/80 ${className}`}>
      Photo: {PHOTOS.fields.credit} on Unsplash
    </a>
  );
}

export function AuthShell({ children, wide }: { children: ReactNode; wide?: boolean }) {
  return (
    <div className="relative min-h-screen overflow-hidden bg-leaf-900">
      <PhotoBackdrop />
      <div className="relative mx-auto flex min-h-screen max-w-6xl flex-col px-4 py-6 lg:px-10">
        <Link href="/welcome" className="flex items-center gap-2 self-start text-white">
          <span className="grid h-9 w-9 place-items-center rounded-full bg-white text-sm font-bold text-leaf-700">SP</span>
          <span className="text-lg font-semibold">ShambaPay</span>
        </Link>
        <div className="flex flex-1 flex-col items-center justify-center gap-10 py-8 lg:flex-row lg:justify-between">
          <div className="hidden max-w-md text-white lg:block">
            <h2 className="text-4xl font-medium leading-tight tracking-tight">
              Every kilo recorded. Every farmer paid on <span className="whitespace-nowrap">M-Pesa</span>.
            </h2>
            <p className="mt-4 text-white/80">
              ShambaPay runs the buying centre for produce aggregators: weights and grades at the scale, a ledger for each farmer, and pay runs
              sent straight to M-Pesa.
            </p>
          </div>
          <div className={wide ? "w-full max-w-lg" : "w-full max-w-sm"}>{children}</div>
        </div>
        <PhotoCredit className="self-end" />
      </div>
    </div>
  );
}

export function AuthBrand({ subtitle }: { subtitle: string }) {
  return (
    <div className="mb-6 flex items-center gap-2">
      <span className="grid h-9 w-9 place-items-center rounded-lg bg-leaf-600 font-bold text-white">SP</span>
      <div>
        <h1 className="text-lg font-semibold">ShambaPay</h1>
        <p className="muted text-xs">{subtitle}</p>
      </div>
    </div>
  );
}
