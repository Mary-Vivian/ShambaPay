import type { Metadata } from "next";
import Link from "next/link";

import { PhotoBackdrop, PhotoCredit } from "@/components/AuthShell";
import { PHOTOS, srcSet } from "@/lib/photos";

export const metadata: Metadata = {
  title: { absolute: "ShambaPay · Weigh, record and pay farmers on M-Pesa" },
  description:
    "ShambaPay records produce deliveries at the buying centre, keeps a ledger for every farmer and sends pay runs straight to M-Pesa with an SMS receipt.",
};

const STEPS = [
  {
    n: "01",
    title: "Weigh at the buying centre",
    body: "The clerk records the farmer, crop, grade, crates and weight on a phone. It works with no network and syncs later. The farmer gets a receipt on the spot.",
  },
  {
    n: "02",
    title: "Approve and keep the ledger",
    body: "The accountant approves each delivery at the price of the day. Advances, deductions and adjustments go into the same ledger, so every balance can be traced.",
  },
  {
    n: "03",
    title: "Pay on M-Pesa",
    body: "A pay run adds up what each farmer is owed. The owner approves it, and ShambaPay sends each payment to M-Pesa and an SMS to the farmer.",
  },
  {
    n: "04",
    title: "Sell with traceability",
    body: "Group deliveries into lots for a buyer, and print a sheet that shows which farms and collection points each lot came from.",
  },
];

export default function Welcome() {
  return (
    <main className="bg-[#f4f6f1] text-[#14231a]">
      <section className="relative isolate min-h-[100svh] overflow-hidden bg-leaf-900 text-white">
        <PhotoBackdrop />

        <div className="relative mx-auto flex min-h-[100svh] max-w-7xl flex-col px-4 pb-8 pt-5 sm:px-8">
          <nav className="flex items-center justify-between gap-3 rounded-full bg-white/95 py-2 pl-3 pr-2 text-[#14231a] shadow-lg shadow-black/10 backdrop-blur sm:pl-5">
            <Link href="/welcome" className="flex items-center gap-2">
              <span className="grid h-8 w-8 place-items-center rounded-full bg-leaf-600 text-xs font-bold text-white">SP</span>
              <span className="text-base font-semibold sm:text-lg">ShambaPay</span>
            </Link>
            <div className="hidden items-center gap-7 text-sm text-[#45574b] md:flex">
              <a href="#how" className="hover:text-leaf-700">How it works</a>
              <a href="#who" className="hover:text-leaf-700">Who it is for</a>
              <Link href="/portal" className="hover:text-leaf-700">Farmer statement</Link>
            </div>
            <div className="flex items-center gap-1 sm:gap-2">
              <Link href="/login" className="whitespace-nowrap rounded-full px-3 py-2 text-sm font-medium text-leaf-700 hover:bg-leaf-50 sm:px-4">Sign in</Link>
              <Link href="/signup" className="whitespace-nowrap rounded-full bg-leaf-600 px-4 py-2 text-sm font-medium text-white hover:bg-leaf-700">
                <span className="sm:hidden">Sign up</span>
                <span className="hidden sm:inline">Create account <span aria-hidden>→</span></span>
              </Link>
            </div>
          </nav>

          <div className="flex flex-1 flex-col justify-center py-14">
            <span className="w-fit rounded-full border border-white/30 bg-white/10 px-4 py-1.5 text-xs font-medium uppercase tracking-wide backdrop-blur">
              For produce aggregators in Kenya
            </span>
            <h1 className="mt-6 max-w-3xl text-4xl font-medium leading-[1.05] tracking-tight sm:text-6xl lg:text-7xl">
              Every kilo recorded.
              <br />
              Every farmer paid on <span className="whitespace-nowrap">M-Pesa</span>.
            </h1>
            <p className="mt-6 max-w-xl text-base text-white/85 sm:text-lg">
              ShambaPay records each delivery at the buying centre, keeps a ledger for every farmer, and sends pay runs straight to M-Pesa with an
              SMS receipt.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link href="/signup" className="rounded-full bg-leaf-500 px-6 py-3 text-sm font-semibold text-white shadow-lg shadow-black/20 hover:bg-leaf-600">
                Create your business account <span aria-hidden>→</span>
              </Link>
              <Link href="/login" className="rounded-full border border-white/40 bg-white/10 px-6 py-3 text-sm font-semibold text-white backdrop-blur hover:bg-white/20">
                Sign in
              </Link>
            </div>
          </div>

          <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
            <div className="flex w-full max-w-xs items-center gap-3 rounded-2xl border border-white/20 bg-white/10 p-2.5 backdrop-blur-md sm:block sm:max-w-[15rem] sm:p-3">
              <img
                src={PHOTOS.avocados.src(480)}
                srcSet={srcSet(PHOTOS.avocados.src, [240, 480, 720])}
                sizes="240px"
                alt={PHOTOS.avocados.alt}
                className="h-16 w-20 shrink-0 rounded-xl object-cover sm:h-28 sm:w-full"
              />
              <div className="sm:mt-3">
                <p className="text-sm font-semibold sm:text-base">Hass avocado season</p>
                <p className="text-xs text-white/75">Grade, crates and net kg captured at the scale</p>
              </div>
            </div>
            <div className="flex flex-col items-start gap-2 sm:items-end">
              <p className="max-w-xs text-sm text-white/80 sm:text-right">
                Farmers can check what they delivered and what they were paid, with a code sent by SMS.
              </p>
              <Link href="/portal" className="rounded-full bg-white px-5 py-2.5 text-sm font-semibold text-leaf-700 hover:bg-leaf-50">
                Farmer? Check your statement <span aria-hidden>→</span>
              </Link>
              <PhotoCredit />
            </div>
          </div>
        </div>
      </section>

      <section id="how" className="mx-auto max-w-7xl px-4 py-20 sm:px-8">
        <p className="text-xs font-semibold uppercase tracking-wide text-leaf-600">How it works</p>
        <h2 className="mt-2 max-w-2xl text-3xl font-medium tracking-tight sm:text-4xl">From the scale to the farmer&apos;s phone</h2>
        <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map((s) => (
            <div key={s.n} className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-black/5">
              <p className="text-sm font-semibold text-leaf-600">{s.n}</p>
              <h3 className="mt-3 text-lg font-semibold">{s.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-[#4d5d52]">{s.body}</p>
            </div>
          ))}
        </div>
      </section>

      <section id="who" className="mx-auto max-w-7xl px-4 pb-20 sm:px-8">
        <div className="grid gap-5 lg:grid-cols-3">
          <div className="rounded-2xl bg-leaf-900 p-8 text-white lg:col-span-2">
            <p className="text-xs font-semibold uppercase tracking-wide text-leaf-200">Who it is for</p>
            <h2 className="mt-2 text-2xl font-medium tracking-tight sm:text-3xl">Aggregators who buy from many small farms</h2>
            <p className="mt-4 max-w-2xl text-white/80">
              Avocado, mango and other produce buyers who run collection points, pay farmers in cash or M-Pesa today, and need records that
              stand up when an exporter or auditor asks where the produce came from.
            </p>
            <ul className="mt-6 grid gap-3 text-sm text-white/85 sm:grid-cols-3">
              <li className="rounded-xl bg-white/10 p-4">Owners approve prices and pay runs</li>
              <li className="rounded-xl bg-white/10 p-4">Clerks record deliveries on a phone</li>
              <li className="rounded-xl bg-white/10 p-4">Accountants keep the ledger and pay</li>
            </ul>
          </div>
          <div className="flex flex-col justify-between rounded-2xl bg-white p-8 shadow-sm ring-1 ring-black/5">
            <div>
              <h2 className="text-2xl font-medium tracking-tight">Start with your next buying day</h2>
              <p className="mt-3 text-sm text-[#4d5d52]">
                Create an account for your business, add your prices and clerks, and record the first delivery. Real M-Pesa payouts are
                switched on once ShambaPay has checked your business.
              </p>
            </div>
            <div className="mt-6 flex flex-wrap gap-3">
              <Link href="/signup" className="rounded-full bg-leaf-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-leaf-700">Create account</Link>
              <Link href="/login" className="rounded-full px-5 py-2.5 text-sm font-semibold text-leaf-700 ring-1 ring-leaf-200 hover:bg-leaf-50">Sign in</Link>
            </div>
          </div>
        </div>
      </section>

      <footer className="border-t border-black/5 py-8 text-center text-xs text-[#6b7a70]">
        ShambaPay · Farmer deliveries, ledger and M-Pesa pay runs ·{" "}
        <Link href="/portal" className="hover:text-leaf-700">Farmer statement</Link>
      </footer>
    </main>
  );
}
