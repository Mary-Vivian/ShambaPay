"use client";

import { usePathname } from "next/navigation";
import { ReactNode, useEffect } from "react";

import { Icon, IconName } from "./icons";
import { navItemFor } from "./nav";

export function cx(...c: (string | false | null | undefined)[]) {
  return c.filter(Boolean).join(" ");
}

export function PageHeader({ title, subtitle, actions, icon }: { title: string; subtitle?: ReactNode; actions?: ReactNode; icon?: IconName }) {
  const path = usePathname();
  const name = icon ?? navItemFor(path)?.icon;
  return (
    <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-center gap-4">
        {name && (
          <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-gradient-to-br from-leaf-500 to-leaf-800 text-white shadow-card">
            <Icon name={name} className="h-6 w-6" />
          </span>
        )}
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
          {subtitle && <p className="muted mt-0.5 text-sm">{subtitle}</p>}
        </div>
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

export type Tone = "leaf" | "amber" | "sky" | "violet" | "rose";

const toneCls: Record<Tone, string> = {
  leaf: "bg-leaf-100 text-leaf-700 dark:bg-leaf-900 dark:text-leaf-200",
  amber: "bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-200",
  sky: "bg-sky-100 text-sky-700 dark:bg-sky-900/40 dark:text-sky-200",
  violet: "bg-violet-100 text-violet-700 dark:bg-violet-900/40 dark:text-violet-200",
  rose: "bg-rose-100 text-rose-700 dark:bg-rose-900/40 dark:text-rose-200",
};

export function IconBadge({ icon, tone = "leaf", className }: { icon: IconName; tone?: Tone; className?: string }) {
  return (
    <span className={cx("grid h-10 w-10 shrink-0 place-items-center rounded-xl", toneCls[tone], className)}>
      <Icon name={icon} className="h-5 w-5" />
    </span>
  );
}

export function Card({ children, className, title, actions, icon, tone }: { children: ReactNode; className?: string; title?: string; actions?: ReactNode; icon?: IconName; tone?: Tone }) {
  return (
    <section className={cx("panel rounded-2xl p-4 shadow-card sm:p-5", className)}>
      {(title || actions) && (
        <div className="mb-4 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            {icon && <IconBadge icon={icon} tone={tone} className="h-8 w-8 rounded-lg [&_svg]:h-4 [&_svg]:w-4" />}
            {title && <h2 className="text-[15px] font-semibold">{title}</h2>}
          </div>
          {actions}
        </div>
      )}
      {children}
    </section>
  );
}

type BtnProps = React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "danger" | "ghost"; busy?: boolean };

export function Button({ variant = "primary", busy, className, children, disabled, ...rest }: BtnProps) {
  const styles = {
    primary: "bg-leaf-600 text-white shadow-sm shadow-leaf-900/20 hover:bg-leaf-700",
    secondary: "panel hover:border-leaf-500",
    danger: "bg-red-600 text-white hover:bg-red-700",
    ghost: "hover:bg-leaf-50 dark:hover:bg-white/5",
  }[variant];
  return (
    <button
      className={cx("inline-flex items-center justify-center gap-2 rounded-xl px-3.5 py-2 text-sm font-medium transition disabled:cursor-not-allowed disabled:opacity-50", styles, className)}
      disabled={disabled || busy}
      {...rest}
    >
      {busy && <span className="h-3 w-3 animate-spin rounded-full border-2 border-current border-t-transparent" />}
      {children}
    </button>
  );
}

export function Field({ label, error, hint, children, className }: { label: string; error?: string[] | string; hint?: string; children: ReactNode; className?: string }) {
  const msg = Array.isArray(error) ? error[0] : error;
  return (
    <label className={cx("block text-sm", className)}>
      <span className="mb-1 block font-medium">{label}</span>
      {children}
      {hint && !msg && <span className="muted mt-1 block text-xs">{hint}</span>}
      {msg && <span className="mt-1 block text-xs text-red-600">{msg}</span>}
    </label>
  );
}

const inputCls = "line w-full rounded-lg border px-3 py-2 text-sm outline-none focus:border-leaf-500 focus:ring-2 focus:ring-leaf-100 dark:focus:ring-leaf-900";

export function Input(props: React.InputHTMLAttributes<HTMLInputElement>) {
  return <input {...props} className={cx(inputCls, props.className)} />;
}

export function Select(props: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return <select {...props} className={cx(inputCls, props.className)} />;
}

export function Textarea(props: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea {...props} className={cx(inputCls, props.className)} />;
}

const badgeTone: Record<string, string> = {
  recorded: "bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-200",
  approved: "bg-leaf-100 text-leaf-700 dark:bg-leaf-900 dark:text-leaf-200",
  void: "bg-gray-200 text-gray-600 dark:bg-gray-800 dark:text-gray-400",
  draft: "bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-300",
  processing: "bg-sky-100 text-sky-800 dark:bg-sky-900/40 dark:text-sky-200",
  completed: "bg-leaf-100 text-leaf-700 dark:bg-leaf-900 dark:text-leaf-200",
  partially_failed: "bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-200",
  cancelled: "bg-gray-200 text-gray-600 dark:bg-gray-800 dark:text-gray-400",
  pending: "bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-300",
  queued: "bg-sky-100 text-sky-800 dark:bg-sky-900/40 dark:text-sky-200",
  sent: "bg-indigo-100 text-indigo-800 dark:bg-indigo-900/40 dark:text-indigo-200",
  success: "bg-leaf-100 text-leaf-700 dark:bg-leaf-900 dark:text-leaf-200",
  failed: "bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-200",
  open: "bg-sky-100 text-sky-800 dark:bg-sky-900/40 dark:text-sky-200",
  closed: "bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-200",
  sold: "bg-leaf-100 text-leaf-700 dark:bg-leaf-900 dark:text-leaf-200",
  active: "bg-leaf-100 text-leaf-700 dark:bg-leaf-900 dark:text-leaf-200",
  suspended: "bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-200",
  delivered: "bg-leaf-100 text-leaf-700 dark:bg-leaf-900 dark:text-leaf-200",
  skipped: "bg-gray-100 text-gray-600 dark:bg-gray-800 dark:text-gray-400",
};

export function Badge({ value, text }: { value: string; text?: string }) {
  return (
    <span className={cx("inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium", badgeTone[value] ?? "bg-gray-100 text-gray-700")}>
      <span className="h-1.5 w-1.5 rounded-full bg-current opacity-70" />
      {text ?? value.replace(/_/g, " ")}
    </span>
  );
}

export function Alert({ tone = "error", children }: { tone?: "error" | "success" | "info"; children: ReactNode }) {
  const cls = {
    error: "border-red-200 bg-red-50 text-red-800 dark:border-red-900 dark:bg-red-950/50 dark:text-red-200",
    success: "border-leaf-200 bg-leaf-50 text-leaf-700 dark:border-leaf-900 dark:bg-leaf-900/40 dark:text-leaf-100",
    info: "border-sky-200 bg-sky-50 text-sky-800 dark:border-sky-900 dark:bg-sky-950/50 dark:text-sky-200",
  }[tone];
  return <div className={cx("mb-4 rounded-lg border px-3 py-2 text-sm", cls)}>{children}</div>;
}

export function Table({ head, children, empty }: { head: ReactNode[]; children: ReactNode; empty?: boolean }) {
  return (
    <div className="-mx-4 overflow-x-auto sm:mx-0">
      <table className="w-full min-w-[640px] text-sm [&_tbody_tr]:transition-colors [&_tbody_tr:hover]:bg-leaf-50/60 dark:[&_tbody_tr:hover]:bg-white/5">
        <thead>
          <tr className="text-left">
            {head.map((h, i) => (
              <th key={i} className="whitespace-nowrap bg-leaf-50 px-3 py-2.5 text-xs font-semibold uppercase tracking-wide text-leaf-700 first:rounded-l-lg last:rounded-r-lg dark:bg-white/5 dark:text-leaf-200">{h}</th>
            ))}
          </tr>
        </thead>
        <tbody className="tabular">{children}</tbody>
      </table>
      {empty && <p className="muted px-3 py-8 text-center text-sm">Nothing here yet.</p>}
    </div>
  );
}

export function Td({ children, className, right }: { children?: ReactNode; className?: string; right?: boolean }) {
  return <td className={cx("line border-b px-3 py-2 align-top", right && "whitespace-nowrap text-right", className)}>{children}</td>;
}

export function Modal({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: ReactNode }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 p-0 sm:items-center sm:p-4" onClick={onClose}>
      <div className="panel max-h-[90vh] w-full overflow-y-auto rounded-t-2xl p-5 sm:max-w-lg sm:rounded-2xl" onClick={(e) => e.stopPropagation()}>
        <div className="mb-4 flex items-center justify-between">
          <h3 className="text-lg font-semibold">{title}</h3>
          <button onClick={onClose} className="muted text-xl leading-none" aria-label="Close">×</button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function Stat({ label, value, hint, icon, tone = "leaf" }: { label: string; value: ReactNode; hint?: ReactNode; icon?: IconName; tone?: Tone }) {
  return (
    <div className="panel flex flex-col items-start gap-3 rounded-2xl p-4 shadow-card sm:flex-row">
      {icon && <IconBadge icon={icon} tone={tone} />}
      <div className="min-w-0">
        <p className="muted text-xs font-medium">{label}</p>
        <p className="tabular mt-0.5 break-words text-xl font-semibold tracking-tight sm:text-2xl">{value}</p>
        {hint && <p className="muted mt-1 text-xs">{hint}</p>}
      </div>
    </div>
  );
}

export function Pager({ page, count, pageSize = 50, onPage }: { page: number; count: number; pageSize?: number; onPage: (p: number) => void }) {
  const pages = Math.max(1, Math.ceil(count / pageSize));
  if (pages <= 1) return null;
  return (
    <div className="mt-3 flex items-center justify-between text-sm">
      <span className="muted">{count} records · page {page} of {pages}</span>
      <div className="flex gap-2">
        <Button variant="secondary" disabled={page <= 1} onClick={() => onPage(page - 1)}>Previous</Button>
        <Button variant="secondary" disabled={page >= pages} onClick={() => onPage(page + 1)}>Next</Button>
      </div>
    </div>
  );
}
