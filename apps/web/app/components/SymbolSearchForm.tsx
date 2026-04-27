"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

type SymbolSearchFormProps = {
  symbol: string;
};

export function SymbolSearchForm({ symbol }: SymbolSearchFormProps) {
  const router = useRouter();
  const [value, setValue] = useState(symbol);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextSymbol = normalizeSymbol(value);
    if (!nextSymbol) return;
    router.push(`/trading?symbol=${encodeURIComponent(nextSymbol)}`);
  }

  return (
    <form className="symbolSearch" onSubmit={submit}>
      <label>
        切换标的
        <input value={value} onChange={(event) => setValue(event.target.value)} placeholder="000001.SZ" />
      </label>
      <button type="submit">加载K线</button>
    </form>
  );
}

function normalizeSymbol(value: string): string {
  const text = value.trim().toUpperCase();
  if (!text) return "";
  if (text.includes(".")) return text;
  if (/^[69]/.test(text)) return `${text}.SH`;
  return `${text}.SZ`;
}
