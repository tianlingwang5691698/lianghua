"use client";

import {
  CandlestickSeries,
  ColorType,
  HistogramSeries,
  LineSeries,
  createChart,
  createSeriesMarkers,
  type Time,
} from "lightweight-charts";
import { useEffect, useMemo, useRef } from "react";

type Bar = {
  symbol: string;
  trade_date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
};

type SignalMarker = {
  time: string;
  side: "buy" | "sell";
  text: string;
};

type TradingChartProps = {
  bars: Bar[];
  markers: SignalMarker[];
  maWindows: number[];
};

const maColors = ["#d9a441", "#5aa9ff", "#d975ff", "#8df0b2", "#ff9a8d"];

export function TradingChart({ bars, markers, maWindows }: TradingChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartData = useMemo(() => bars.map(toChartBar), [bars]);
  const maLines = useMemo(
    () => maWindows.map((windowSize, index) => ({
      color: maColors[index % maColors.length],
      data: movingAverage(chartData, windowSize),
      windowSize,
    })),
    [chartData, maWindows],
  );

  useEffect(() => {
    if (!containerRef.current) return;
    const chart = createChart(containerRef.current, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "#0a0f0d" },
        textColor: "#9aa690",
      },
      grid: {
        horzLines: { color: "rgba(238, 244, 219, 0.06)" },
        vertLines: { color: "rgba(238, 244, 219, 0.06)" },
      },
      rightPriceScale: { borderColor: "rgba(238, 244, 219, 0.16)" },
      timeScale: { borderColor: "rgba(238, 244, 219, 0.16)", timeVisible: true },
      crosshair: { mode: 0 },
    });

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: "#f05a4f",
      downColor: "#28b57b",
      borderUpColor: "#f05a4f",
      borderDownColor: "#28b57b",
      wickUpColor: "#f05a4f",
      wickDownColor: "#28b57b",
    });
    candleSeries.setData(chartData);

    for (const line of maLines) {
      chart.addSeries(LineSeries, { color: line.color, lineWidth: 1, priceLineVisible: false }).setData(line.data);
    }

    const volumeSeries = chart.addSeries(
      HistogramSeries,
      { priceFormat: { type: "volume" }, priceScaleId: "volume", priceLineVisible: false },
      1,
    );
    volumeSeries.setData(
      chartData.map((bar) => ({
        time: bar.time,
        value: bar.volume,
        color: bar.close >= bar.open ? "rgba(240, 90, 79, 0.55)" : "rgba(40, 181, 123, 0.55)",
      })),
    );
    volumeSeries.priceScale().applyOptions({ scaleMargins: { top: 0.78, bottom: 0 } });

    if (markers.length > 0) {
      createSeriesMarkers(
        candleSeries,
        markers.map((marker) => ({
          time: toTime(marker.time),
          position: marker.side === "buy" ? "belowBar" : "aboveBar",
          color: marker.side === "buy" ? "#f05a4f" : "#28b57b",
          shape: marker.side === "buy" ? "arrowUp" : "arrowDown",
          text: marker.text,
        })),
      );
    }

    chart.timeScale().fitContent();
    return () => chart.remove();
  }, [chartData, maLines, markers]);

  return (
    <div className="tvChartWrap">
      <div ref={containerRef} className="tvChart" />
      <div className="chartLegend">
        {maLines.map((line) => <span key={line.windowSize} style={{ color: line.color }}>MA{line.windowSize}</span>)}
        <span>成交量</span>
      </div>
    </div>
  );
}

function toChartBar(bar: Bar) {
  return {
    time: toTime(bar.trade_date),
    open: bar.open,
    high: bar.high,
    low: bar.low,
    close: bar.close,
    volume: bar.volume,
  };
}

function toTime(value: string): Time {
  if (value.includes(" ")) {
    return Math.floor(new Date(value.replace(" ", "T")).getTime() / 1000) as Time;
  }
  return value as Time;
}

function movingAverage(data: ReturnType<typeof toChartBar>[], windowSize: number) {
  return data
    .map((bar, index) => {
      if (index + 1 < windowSize) return null;
      const slice = data.slice(index + 1 - windowSize, index + 1);
      return {
        time: bar.time,
        value: slice.reduce((total, row) => total + row.close, 0) / windowSize,
      };
    })
    .filter((row): row is { time: Time; value: number } => row !== null);
}
