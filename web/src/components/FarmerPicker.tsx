"use client";

import { useEffect, useState } from "react";

import { get } from "@/lib/api";

import { Input } from "./ui";

export interface FarmerLite {
  id: number;
  farmer_code: string;
  full_name: string;
  mpesa_phone: string;
}

export default function FarmerPicker({ value, onChange }: { value: FarmerLite | null; onChange: (f: FarmerLite | null) => void }) {
  const [q, setQ] = useState("");
  const [results, setResults] = useState<FarmerLite[]>([]);

  useEffect(() => {
    if (q.trim().length < 2) {
      setResults([]);
      return;
    }
    const t = setTimeout(() => {
      get<{ results: FarmerLite[] }>(`/farmers/lookup/?q=${encodeURIComponent(q.trim())}`)
        .then((r) => setResults(r.results.slice(0, 8)))
        .catch(() => setResults([]));
    }, 250);
    return () => clearTimeout(t);
  }, [q]);

  if (value) {
    return (
      <div className="line flex items-center justify-between rounded-lg border px-3 py-2 text-sm">
        <span><strong>{value.farmer_code}</strong> · {value.full_name} · <span className="muted">{value.mpesa_phone}</span></span>
        <button type="button" className="text-xs text-leaf-600 hover:underline" onClick={() => { onChange(null); setQ(""); }}>Change</button>
      </div>
    );
  }
  return (
    <div className="relative">
      <Input autoFocus placeholder="Farmer code, phone or name" value={q} onChange={(e) => setQ(e.target.value)} />
      {results.length > 0 && (
        <ul className="panel absolute z-10 mt-1 w-full overflow-hidden rounded-lg shadow-lg">
          {results.map((f) => (
            <li key={f.id}>
              <button type="button" className="w-full px-3 py-2 text-left text-sm hover:bg-leaf-50 dark:hover:bg-white/5" onClick={() => onChange(f)}>
                <strong>{f.farmer_code}</strong> · {f.full_name} <span className="muted">· {f.mpesa_phone}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
