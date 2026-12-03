export function kes(value: string | number | null | undefined) {
  const n = Number(value ?? 0);
  return `KES ${n.toLocaleString("en-KE", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export function kg(value: string | number | null | undefined) {
  return `${Number(value ?? 0).toLocaleString("en-KE", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} kg`;
}

export function label(slug: string | null | undefined) {
  if (!slug) return "";
  return slug.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

const tz = "Africa/Nairobi";

export function dateTime(iso: string | null | undefined) {
  if (!iso) return "";
  return new Date(iso).toLocaleString("en-KE", { timeZone: tz, day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
}

export function date(iso: string | null | undefined) {
  if (!iso) return "";
  const d = iso.length === 10 ? new Date(`${iso}T12:00:00+03:00`) : new Date(iso);
  return d.toLocaleDateString("en-KE", { timeZone: tz, day: "2-digit", month: "short", year: "numeric" });
}

/** Today's date in Nairobi as YYYY-MM-DD. */
export function today(offsetDays = 0) {
  const d = new Date(Date.now() + offsetDays * 86400000);
  return new Intl.DateTimeFormat("en-CA", { timeZone: tz }).format(d);
}

/** Current Nairobi wall-clock time for a datetime-local input. */
export function nowLocalInput() {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: tz, year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false,
  }).formatToParts(new Date());
  const get = (t: string) => parts.find((p) => p.type === t)?.value ?? "";
  return `${get("year")}-${get("month")}-${get("day")}T${get("hour").replace("24", "00")}:${get("minute")}`;
}

/** datetime-local value (Nairobi wall clock) to ISO with +03:00. */
export function localInputToIso(value: string) {
  return `${value}:00+03:00`;
}

export function uuid() {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    return (c === "x" ? r : (r & 0x3) | 0x8).toString(16);
  });
}
