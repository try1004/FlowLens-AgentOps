"use client";

import { createContext, useContext } from "react";

import type { DiagnosticsSource } from "./source";

const DiagnosticsSourceContext = createContext<DiagnosticsSource | null>(null);

export function DiagnosticsSourceProvider({
  source,
  children,
}: Readonly<{
  source: DiagnosticsSource;
  children: React.ReactNode;
}>) {
  return (
    <DiagnosticsSourceContext.Provider value={source}>
      {children}
    </DiagnosticsSourceContext.Provider>
  );
}

export function useDiagnosticsSource(): DiagnosticsSource {
  const source = useContext(DiagnosticsSourceContext);
  if (!source) {
    throw new Error(
      "useDiagnosticsSource must be used within DiagnosticsSourceProvider",
    );
  }
  return source;
}
