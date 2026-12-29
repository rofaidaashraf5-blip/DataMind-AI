"use client";

import { useEffect, useRef } from "react";

export default function ChartView({ figure, height = 320 }: { figure: { data: unknown[]; layout: Record<string, unknown> }; height?: number }) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let cancelled = false;
    let plotly: { purge: (el: HTMLElement) => void } | null = null;
    import("plotly.js-dist-min").then((mod) => {
      const Plotly = mod.default;
      plotly = Plotly;
      if (cancelled || !ref.current) return;
      Plotly.react(
        ref.current,
        figure.data,
        { ...figure.layout, autosize: true, height, paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)" },
        { displayModeBar: false, responsive: true },
      ).catch(() => undefined);
    });
    return () => {
      cancelled = true;
      if (plotly && ref.current) {
        try {
          plotly.purge(ref.current);
        } catch {
          /* element already gone */
        }
      }
    };
  }, [figure, height]);

  return <div ref={ref} className="w-full" style={{ minHeight: height }} />;
}
