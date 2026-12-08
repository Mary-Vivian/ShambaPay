import { ReactNode } from "react";

/** Sign-in and sign-up frame: the avocado background on every screen size, with a
 *  short description of the product beside the form on wide screens. */
export function AuthShell({ children, wide }: { children: ReactNode; wide?: boolean }) {
  return (
    <div className="relative min-h-screen overflow-hidden bg-leaf-900">
      <div aria-hidden className="absolute inset-0 bg-[url('/farm-bg.svg')] bg-cover bg-left lg:bg-center" />
      <div aria-hidden className="absolute inset-0 bg-gradient-to-b from-leaf-900/30 via-transparent to-leaf-900/50" />
      <div className="relative mx-auto flex min-h-screen max-w-6xl flex-col items-center justify-center gap-10 px-4 py-10 lg:flex-row lg:justify-between lg:px-10">
        <div className="hidden max-w-md rounded-3xl bg-leaf-900/70 p-8 text-white shadow-2xl shadow-black/20 ring-1 ring-white/10 backdrop-blur-sm lg:block">
          <div className="mb-6 flex items-center gap-3">
            <span className="grid h-11 w-11 place-items-center rounded-xl bg-white/15 text-lg font-bold ring-1 ring-white/25">SP</span>
            <span className="text-2xl font-semibold tracking-tight">ShambaPay</span>
          </div>
          <h2 className="text-3xl font-semibold leading-tight">Weigh at the buying centre. Pay farmers on <span className="whitespace-nowrap">M-Pesa</span>.</h2>
          <ul className="mt-6 space-y-3 text-sm text-leaf-100">
            <li>Clerks record crates, grade and weight, even with no network.</li>
            <li>Every kilo goes to the farmer&apos;s ledger with the price of the day.</li>
            <li>Pay runs send M-Pesa payments and an SMS receipt to each farmer.</li>
          </ul>
        </div>
        <div className={wide ? "w-full max-w-lg" : "w-full max-w-sm"}>{children}</div>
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
