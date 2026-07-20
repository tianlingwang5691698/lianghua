"use client";

import {
  CandlestickSeries,
  ColorType,
  HistogramSeries,
  LineSeries,
  createChart,
  createSeriesMarkers,
  type IChartApi,
  type Time,
} from "lightweight-charts";
import { useEffect, useMemo, useRef, useState, type MouseEvent, type ReactNode } from "react";

type Bar = {
  symbol: string;
  trade_date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  amount?: number | null;
  source?: string;
};

type SignalMarker = {
  time: string;
  side: "buy" | "sell";
  text: string;
  detail?: string;
  kind?: "main_wave" | "rebound" | "ma_cross" | "active";
  maWindow?: number;
};

type TradingChartProps = {
  bars: Bar[];
  markers: SignalMarker[];
  maWindows: number[];
  indicators: string[];
  controls?: ReactNode;
  initialVisibleBars?: number;
};

const maColors = ["#d9a441", "#5aa9ff", "#d975ff", "#8df0b2", "#ff9a8d"];
const markerHoverRadiusBars = 8;
const rangeOptions = [
  { id: "recent", label: "最近" },
  { id: "all", label: "全部" },
  { id: "3m", label: "近三月" },
  { id: "1y", label: "近一年" },
] as const;
const chartModeOptions = [
  { id: "k", label: "纯K" },
  { id: "k-volume", label: "K+量" },
  { id: "k-indicator", label: "K+指标" },
  { id: "k-volume-indicator", label: "K+量+指标" },
] as const;
type RangeMode = (typeof rangeOptions)[number]["id"];
type ChartMode = (typeof chartModeOptions)[number]["id"];
type ChartBar = ReturnType<typeof toChartBar>;
type HoverReadout = ChartBar & {
  amount: number;
  amountEstimated: boolean;
  previousClose: number;
  change: number;
  changePct: number;
  amplitudePct: number;
  maValues: { windowSize: number; value: number; color: string }[];
  boll?: { upper: number; middle: number; lower: number };
  macd?: { dif: number; dea: number; hist: number };
};
type CursorPrice = { x: number; y: number; price: number };
type PreservedViewport = {
  firstTime: string;
  logicalRange: { from: number; to: number } | null;
  timeRange: { from: Time; to: Time } | null;
  viewKey: string;
};

export function TradingChart({ bars, markers, maWindows, indicators, controls, initialVisibleBars }: TradingChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const preservedViewportRef = useRef<PreservedViewport | null>(null);
  const chartData = useMemo(() => normalizeChartData(bars.map(toChartBar)), [bars]);
  const viewKey = useMemo(() => chartViewKey(bars, chartData), [bars, chartData]);
  const candleData = useMemo(() => visibleCandleData(chartData), [chartData]);
  const chartDataByTime = useMemo(() => new Map(chartData.map((bar) => [String(bar.time), bar])), [chartData]);
  const chartIndexByTime = useMemo(() => new Map(chartData.map((bar, index) => [String(bar.time), index])), [chartData]);
  const indexedMarkers = useMemo(() => markers.flatMap((marker) => {
    const index = chartIndexByTime.get(String(toTime(marker.time)));
    return index == null ? [] : [{ index, marker }];
  }), [chartIndexByTime, markers]);
  const readoutByTime = useMemo(() => buildReadoutByTime(chartData, maWindows), [chartData, maWindows]);
  const [hoverBar, setHoverBar] = useState<HoverReadout | null>(null);
  const [hoverMarkers, setHoverMarkers] = useState<SignalMarker[]>([]);
  const [rangeMode, setRangeMode] = useState<RangeMode>(initialVisibleBars ? "recent" : "all");
  const [maximized, setMaximized] = useState(false);
  const [showReadout, setShowReadout] = useState(true);
  const [showDataWindow, setShowDataWindow] = useState(true);
  const [chartMode, setChartMode] = useState<ChartMode>("k-volume-indicator");
  const [wheelZoomActive, setWheelZoomActive] = useState(false);
  const [cursorPrice, setCursorPrice] = useState<CursorPrice | null>(null);
  const visibleIndicators = useMemo(() => chartModeIndicators(indicators, chartMode), [chartMode, indicators]);
  const activeModeLabel = chartModeOptions.find((option) => option.id === chartMode)?.label ?? "当前组合";
  const canShowVolume = indicators.includes("volume");
  const canShowMacd = indicators.includes("macd");
  const maLines = useMemo(
    () => maWindows.map((windowSize, index) => ({
      color: maColors[index % maColors.length],
      data: movingAverage(chartData, windowSize),
      key: `${windowSize}-${index}`,
      windowSize,
    })),
    [chartData, maWindows],
  );
  const signalHoverBar = hoverMarkers[0]
    ? readoutByTime.get(String(toTime(hoverMarkers[0].time))) ?? null
    : null;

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
      handleScroll: { mouseWheel: false, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: true },
      handleScale: { mouseWheel: false, pinch: true, axisPressedMouseMove: true },
    });
    chartRef.current = chart;

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: "#f05a4f",
      downColor: "#28b57b",
      borderUpColor: "#f05a4f",
      borderDownColor: "#28b57b",
      wickUpColor: "#f05a4f",
      wickDownColor: "#28b57b",
    });
    candleSeries.setData(candleData);

    if (visibleIndicators.has("ma")) {
      for (const line of maLines) {
        chart.addSeries(LineSeries, { color: line.color, lineWidth: 1, priceLineVisible: false }).setData(line.data);
      }
    }

    if (visibleIndicators.has("boll")) {
      const boll = bollingerBands(chartData);
      chart.addSeries(LineSeries, { color: "#d9a441", lineWidth: 1, priceLineVisible: false }).setData(boll.upper);
      chart.addSeries(LineSeries, { color: "#8c96a3", lineWidth: 1, priceLineVisible: false }).setData(boll.middle);
      chart.addSeries(LineSeries, { color: "#d9a441", lineWidth: 1, priceLineVisible: false }).setData(boll.lower);
    }

    let nextPane = 1;
    if (visibleIndicators.has("volume")) {
      const volumePane = nextPane;
      nextPane += 1;
      const volumeSeries = chart.addSeries(
        HistogramSeries,
        { priceFormat: { type: "volume" }, priceScaleId: "volume", priceLineVisible: false },
        volumePane,
      );
      volumeSeries.setData(
        chartData.map((bar) => ({
          time: bar.time,
          value: bar.volume,
          color: bar.close >= bar.open ? "rgba(240, 90, 79, 0.55)" : "rgba(40, 181, 123, 0.55)",
        })),
      );
      volumeSeries.priceScale().applyOptions({ scaleMargins: { top: 0.14, bottom: 0.04 } });
    }

    if (visibleIndicators.has("macd")) {
      const macdPane = nextPane;
      const macd = macdRows(chartData);
      const macdSeries = chart.addSeries(HistogramSeries, { priceScaleId: "macd", priceLineVisible: false }, macdPane);
      macdSeries.setData(macd.map((row) => ({
        time: row.time,
        value: row.hist,
        color: row.hist >= 0 ? "rgba(240, 90, 79, 0.6)" : "rgba(40, 181, 123, 0.6)",
      })));
      chart.addSeries(LineSeries, { color: "#d9a441", lineWidth: 1, priceScaleId: "macd", priceLineVisible: false }, macdPane)
        .setData(macd.map((row) => ({ time: row.time, value: row.dif })));
      chart.addSeries(LineSeries, { color: "#5aa9ff", lineWidth: 1, priceScaleId: "macd", priceLineVisible: false }, macdPane)
        .setData(macd.map((row) => ({ time: row.time, value: row.dea })));
      macdSeries.priceScale().applyOptions({ scaleMargins: { top: 0.12, bottom: 0.12 } });
    }

    if (markers.length > 0) {
      createSeriesMarkers(
        candleSeries,
        markers.map((marker) => ({
          time: toTime(marker.time),
          position: marker.side === "buy" ? "belowBar" : "aboveBar",
          color: markerColor(marker, maWindows),
          shape: marker.side === "buy" ? "arrowUp" : "arrowDown",
          text: marker.kind === "ma_cross" ? "" : marker.text,
        })),
      );
    }

    const latest = chartData.at(-1);
    setHoverBar(latest ? readoutByTime.get(String(latest.time)) ?? null : null);
    setHoverMarkers([]);
    chart.subscribeCrosshairMove((param) => {
      if (!param.point || !param.time) {
        setCursorPrice(null);
        setHoverMarkers([]);
        return;
      }
      const price = candleSeries.coordinateToPrice(param.point.y);
      setCursorPrice(typeof price === "number" ? { x: param.point.x, y: param.point.y, price } : null);
      const cachedRow = chartDataByTime.get(String(param.time));
      if (cachedRow) setHoverBar(readoutByTime.get(String(cachedRow.time)) ?? null);
      const hoverIndex = chartIndexByTime.get(String(param.time));
      if (hoverIndex != null) {
        const nearby = indexedMarkers
          .map((row) => ({ ...row, distance: Math.abs(row.index - hoverIndex) }))
          .filter((row) => row.distance <= markerHoverRadiusBars)
          .sort((left, right) => left.distance - right.distance);
        const nearestDistance = nearby[0]?.distance;
        setHoverMarkers(nearestDistance == null ? [] : nearby.filter((row) => row.distance === nearestDistance).map((row) => row.marker));
      } else setHoverMarkers([]);
    });

    restoreVisibleRange(chart, chartData, viewKey, preservedViewportRef.current, rangeMode, initialVisibleBars);
    window.requestAnimationFrame(() => resizePanes(chart, visibleIndicators, maximized, showReadout, showDataWindow, chartMode));
    return () => {
      preservedViewportRef.current = {
        firstTime: String(chartData[0]?.time ?? ""),
        logicalRange: chart.timeScale().getVisibleLogicalRange(),
        timeRange: chart.timeScale().getVisibleRange(),
        viewKey,
      };
      chartRef.current = null;
      chart.remove();
    };
  }, [candleData, chartData, chartDataByTime, chartIndexByTime, chartMode, indexedMarkers, initialVisibleBars, maLines, markers, maximized, rangeMode, readoutByTime, showDataWindow, showReadout, viewKey, visibleIndicators]);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    function handleWheel(event: WheelEvent) {
      if (!wheelZoomActive || !chartRef.current) return;
      event.preventDefault();
      zoomVisibleRange(chartRef.current, chartData.length, event.deltaY < 0 ? 0.68 : 1.45);
    }
    container.addEventListener("wheel", handleWheel, { passive: false });
    return () => container.removeEventListener("wheel", handleWheel);
  }, [chartData.length, wheelZoomActive]);

  useEffect(() => {
    function deactivateWheelZoom(event: PointerEvent) {
      if (!containerRef.current?.contains(event.target as Node)) setWheelZoomActive(false);
    }
    function clearHoverOutsideChart(event: PointerEvent) {
      if (containerRef.current?.contains(event.target as Node)) return;
      setCursorPrice((current) => current === null ? current : null);
      setHoverMarkers((current) => current.length === 0 ? current : []);
    }
    document.addEventListener("pointerdown", deactivateWheelZoom);
    document.addEventListener("pointermove", clearHoverOutsideChart);
    return () => {
      document.removeEventListener("pointerdown", deactivateWheelZoom);
      document.removeEventListener("pointermove", clearHoverOutsideChart);
    };
  }, []);

  function changeRange(nextRange: RangeMode) {
    setRangeMode(nextRange);
    if (chartRef.current) applyVisibleRange(chartRef.current, chartData, nextRange, initialVisibleBars);
  }

  function handleChartDoubleClick(event: MouseEvent<HTMLDivElement>) {
    const pane = paneFromDoubleClick(event, visibleIndicators, chartMode);
    if (pane === "volume") {
      setChartMode(chartMode === "k-volume" && canShowMacd ? "k-volume-indicator" : "k-volume");
    }
    if (pane === "macd") {
      setChartMode(chartMode === "k-indicator" && canShowVolume ? "k-volume-indicator" : "k-indicator");
    }
  }

  return (
    <div className={`tvChartWrap ${maximized ? "chartMaximized" : ""}`}>
      {showReadout && <div className="ohlcTape quoteReadout">
        <div className="readoutHead">
          <strong>十字光标</strong>
          <span>{hoverBar ? formatTimeLabel(hoverBar.time) : "--"}</span>
        </div>
        <ReadoutCell label="开" value={hoverBar ? formatNumber(hoverBar.open) : "--"} />
        <ReadoutCell label="高" value={hoverBar ? formatNumber(hoverBar.high) : "--"} />
        <ReadoutCell label="低" value={hoverBar ? formatNumber(hoverBar.low) : "--"} />
        <ReadoutCell label="收" value={hoverBar ? formatNumber(hoverBar.close) : "--"} emphasized className={hoverBar ? valueClass(hoverBar.change) : ""} />
        <ReadoutCell label="涨跌" value={hoverBar ? signedNumber(hoverBar.change) : "--"} className={hoverBar ? valueClass(hoverBar.change) : ""} />
        <ReadoutCell label="涨幅" value={hoverBar ? signedPercent(hoverBar.changePct) : "--"} className={hoverBar ? valueClass(hoverBar.changePct) : ""} />
        <ReadoutCell label="成交量" value={hoverBar ? formatVolume(hoverBar.volume) : "--"} />
        <ReadoutCell label={hoverBar?.amountEstimated ? "成交额估" : "成交额"} value={hoverBar ? formatAmount(hoverBar.amount) : "--"} />
        <div className="readoutIndicators">
          {visibleIndicators.has("ma") && hoverBar?.maValues.map((row, index) => <span key={`${row.windowSize}-${index}`} style={{ color: row.color }}>MA{row.windowSize} {formatNumber(row.value)}</span>)}
          {visibleIndicators.has("boll") && hoverBar?.boll ? <span>BOLL {formatNumber(hoverBar.boll.upper)} / {formatNumber(hoverBar.boll.middle)} / {formatNumber(hoverBar.boll.lower)}</span> : null}
          {visibleIndicators.has("macd") && hoverBar?.macd ? <span>MACD {formatNumber(hoverBar.macd.dif)} / {formatNumber(hoverBar.macd.dea)} / {formatNumber(hoverBar.macd.hist)}</span> : null}
        </div>
      </div>}
      <div className="chartWindowBar">
        <div className="chartEmbeddedControls">
          {controls}
          <div className="chartRangeControls">
            {rangeOptions.map((option) => (
              <button key={option.id} type="button" className={rangeMode === option.id ? "active" : ""} onClick={() => changeRange(option.id)}>
                {option.label}
              </button>
            ))}
          </div>
          <div className="chartModeControls">
            {chartModeOptions.map((option) => (
              <button key={option.id} type="button" className={chartMode === option.id ? "active" : ""} onClick={() => setChartMode(option.id)}>
                {option.label}
              </button>
            ))}
          </div>
        </div>
        <div className="chartWindowActions">
          <button type="button" title="缩小K线" aria-label="缩小K线" onClick={() => chartRef.current && zoomVisibleRange(chartRef.current, chartData.length, 1.45)}>−</button>
          <button type="button" title="放大K线" aria-label="放大K线" onClick={() => chartRef.current && zoomVisibleRange(chartRef.current, chartData.length, 0.68)}>+</button>
          <button type="button" className={showReadout ? "active" : ""} onClick={() => setShowReadout((value) => !value)}>顶栏</button>
          <button type="button" className={showDataWindow ? "active" : ""} onClick={() => setShowDataWindow((value) => !value)}>数据窗</button>
          <button type="button" className="chartMaxButton" onClick={() => setMaximized((value) => !value)}>
            {maximized ? `还原${activeModeLabel}` : `最大化${activeModeLabel}`}
          </button>
        </div>
      </div>
      <div className="chartStage" onMouseLeave={() => {
        setCursorPrice(null);
        setHoverMarkers([]);
      }}>
        <div
          ref={containerRef}
          className={`tvChart ${wheelZoomActive ? "wheelZoomActive" : ""}`}
          onClick={() => setWheelZoomActive((value) => !value)}
          onDoubleClick={handleChartDoubleClick}
          title="点击图表切换滚轮缩放；关闭后滚轮恢复页面滚动"
        />
        {cursorPrice && (
          <div className="cursorPriceMarker" style={{ left: cursorPrice.x, top: cursorPrice.y }}>
            <i />
            <b>{formatNumber(cursorPrice.price)}</b>
            {visibleIndicators.has("ma") && hoverBar?.maValues.length ? (
              <span className="cursorMaValues">
                {hoverBar.maValues.map((row, index) => (
                  <em key={`${row.windowSize}-${index}`} style={{ color: row.color }}>MA{row.windowSize} {formatNumber(row.value)}</em>
                ))}
              </span>
            ) : null}
          </div>
        )}
        {hoverMarkers.length > 0 && signalHoverBar && (
          <div className="signalHoverCard">
            {hoverMarkers.map((marker, index) => (
              <div key={`${marker.time}-${marker.side}-${index}`} className={marker.side === "buy" ? "breakout" : "breakdown"} style={{ borderLeftColor: markerColor(marker, maWindows) }}>
                <span className="signalArrowKey" style={{ color: markerColor(marker, maWindows) }}>{marker.side === "buy" ? "↑" : "↓"} {marker.maWindow ? `MA${marker.maWindow}` : "信号"} · 附近箭头</span>
                <strong>{marker.detail ?? marker.text}</strong>
                <span>{formatTimeLabel(signalHoverBar.time)}</span>
                <span>开 {formatNumber(signalHoverBar.open)}　高 {formatNumber(signalHoverBar.high)}</span>
                <span>低 {formatNumber(signalHoverBar.low)}　收 {formatNumber(signalHoverBar.close)}</span>
                {signalHoverBar.maValues.map((row, maIndex) => (
                  <em key={`${row.windowSize}-${maIndex}`} style={{ color: row.color }}>MA{row.windowSize} {formatNumber(row.value)}</em>
                ))}
              </div>
            ))}
          </div>
        )}
      </div>
      <div className="chartLegend">
        {visibleIndicators.has("ma") && maLines.map((line) => <span key={line.key} style={{ color: line.color }}>MA{line.windowSize}</span>)}
        {visibleIndicators.has("boll") && <span>BOLL</span>}
        {visibleIndicators.has("macd") && <span>MACD</span>}
        {visibleIndicators.has("volume") && <span>成交量</span>}
        {markers.some((marker) => marker.kind === "main_wave") && <span className="mainWaveLegend">主升浪</span>}
        {markers.some((marker) => marker.kind === "rebound") && <span className="reboundLegend">反弹</span>}
        {markers.some((marker) => marker.kind === "ma_cross") && <span>均线箭头：附近8根K线悬浮查详情</span>}
      </div>
      {showDataWindow && <DataWindow bar={hoverBar} visibleIndicators={visibleIndicators} />}
      {(visibleIndicators.has("volume") || visibleIndicators.has("macd")) && (
        <div className="chartPaneHint">{wheelZoomActive ? "滚轮缩放 ON；再点图表关闭" : "标记前后8根K线均可显示详情；点图表切到缩放"}</div>
      )}
    </div>
  );
}

function markerColor(marker: SignalMarker, maWindows: number[] = []): string {
  if (marker.kind === "ma_cross" && marker.maWindow != null) {
    const index = maWindows.indexOf(marker.maWindow);
    if (index >= 0) return maColors[index % maColors.length];
  }
  if (marker.kind === "main_wave") return marker.side === "buy" ? "#ffcc4d" : "#ff8f8f";
  if (marker.kind === "rebound") return marker.side === "buy" ? "#5aa9ff" : "#9f7aea";
  return marker.side === "buy" ? "#f05a4f" : "#28b57b";
}

function chartModeIndicators(indicators: string[], chartMode: ChartMode) {
  const next = new Set(indicators.filter((item) => item !== "volume" && item !== "macd"));
  if (chartMode === "k-volume" || chartMode === "k-volume-indicator") next.add("volume");
  if (chartMode === "k-indicator" || chartMode === "k-volume-indicator") next.add("macd");
  return next;
}

function resizePanes(chart: IChartApi, visibleIndicators: Set<string>, maximized: boolean, showReadout: boolean, showDataWindow: boolean, chartMode: ChartMode) {
  const panes = chart.panes();
  const chromeHeight = (showReadout ? 58 : 0) + (showDataWindow ? 54 : 0) + 56;
  const totalHeight = maximized ? Math.max(640, window.innerHeight - chromeHeight) : 650;
  const indicatorCount = Number(visibleIndicators.has("volume")) + Number(visibleIndicators.has("macd"));
  const mainRatio = chartModeMainRatio(chartMode);
  const mainHeight = Math.max(220, Math.round(totalHeight * (indicatorCount > 0 ? mainRatio : 1)));
  const indicatorHeight = indicatorCount > 0 ? Math.max(72, Math.round((totalHeight - mainHeight) / indicatorCount)) : 0;
  panes[0]?.setHeight(mainHeight);
  for (let index = 1; index < panes.length; index += 1) panes[index]?.setHeight(indicatorHeight);
}

function chartModeMainRatio(chartMode: ChartMode) {
  if (chartMode === "k") return 1;
  if (chartMode === "k-volume") return 0.84;
  if (chartMode === "k-indicator") return 0.78;
  return 0.74;
}

function paneFromDoubleClick(event: MouseEvent<HTMLDivElement>, visibleIndicators: Set<string>, chartMode: ChartMode): "volume" | "macd" | null {
  const indicatorCount = Number(visibleIndicators.has("volume")) + Number(visibleIndicators.has("macd"));
  if (indicatorCount === 0) return null;
  const rect = event.currentTarget.getBoundingClientRect();
  const y = event.clientY - rect.top;
  const mainHeight = rect.height * chartModeMainRatio(chartMode);
  if (y <= mainHeight) return null;
  const paneHeight = (rect.height - mainHeight) / indicatorCount;
  const paneIndex = Math.min(indicatorCount - 1, Math.max(0, Math.floor((y - mainHeight) / paneHeight)));
  const panes: ("volume" | "macd")[] = [];
  if (visibleIndicators.has("volume")) panes.push("volume");
  if (visibleIndicators.has("macd")) panes.push("macd");
  return panes[paneIndex] ?? null;
}

function applyVisibleRange(chart: IChartApi, data: ChartBar[], mode: RangeMode, initialVisibleBars?: number) {
  if (data.length === 0) return;
  if (mode === "recent") {
    const configuredBars = Math.max(20, initialVisibleBars ?? 80);
    const visibleBars = window.innerWidth <= 640 ? Math.min(48, configuredBars) : configuredBars;
    const lastIndex = data.length - 1;
    chart.timeScale().setVisibleLogicalRange({
      from: Math.max(0, data.length - visibleBars),
      to: lastIndex + Math.min(4, Math.max(1, Math.round(visibleBars * 0.04))),
    });
    return;
  }
  if (mode === "all") {
    chart.timeScale().fitContent();
    return;
  }
  const lastIndex = data.length - 1;
  const lastDate = dateFromTime(data[lastIndex].time);
  const threshold = new Date(lastDate);
  threshold.setMonth(threshold.getMonth() - (mode === "1y" ? 12 : 3));
  const firstIndex = Math.max(0, data.findIndex((row) => dateFromTime(row.time) >= threshold));
  chart.timeScale().setVisibleRange({ from: data[firstIndex].time, to: data[lastIndex].time });
}

function restoreVisibleRange(
  chart: IChartApi,
  data: ChartBar[],
  viewKey: string,
  preserved: PreservedViewport | null,
  mode: RangeMode,
  initialVisibleBars?: number,
) {
  if (preserved?.viewKey === viewKey) {
    if (preserved.firstTime === String(data[0]?.time ?? "") && preserved.logicalRange) {
      chart.timeScale().setVisibleLogicalRange(preserved.logicalRange);
      return;
    }
    if (preserved.timeRange) {
      chart.timeScale().setVisibleRange(preserved.timeRange);
      return;
    }
  }
  applyVisibleRange(chart, data, mode, initialVisibleBars);
}

function zoomVisibleRange(chart: IChartApi, dataLength: number, factor: number) {
  const range = chart.timeScale().getVisibleLogicalRange();
  if (!range) return;
  const center = (range.from + range.to) / 2;
  const currentSpan = Math.max(1, range.to - range.from);
  const nextSpan = Math.min(Math.max(12, currentSpan * factor), Math.max(20, dataLength + 8));
  chart.timeScale().setVisibleLogicalRange({
    from: center - nextSpan / 2,
    to: center + nextSpan / 2,
  });
}

function chartViewKey(bars: Bar[], data: ChartBar[]): string {
  const first = data[0]?.time;
  const second = data[1]?.time;
  const interval = first == null || second == null ? 0 : timeSortValue(second) - timeSortValue(first);
  return `${bars[0]?.symbol ?? ""}|${interval}`;
}

function dateFromTime(value: Time): Date {
  if (typeof value === "number") return new Date(value * 1000);
  if (typeof value === "string") return new Date(value.includes(" ") ? value.replace(" ", "T") : value);
  return new Date(Date.UTC(value.year, value.month - 1, value.day));
}

function ReadoutCell({ label, value, className = "", emphasized = false }: { label: string; value: string; className?: string; emphasized?: boolean }) {
  return <span className={`readoutCell ${emphasized ? "emphasized" : ""} ${className}`}><em>{label}</em><b>{value}</b></span>;
}

function DataWindow({ bar, visibleIndicators }: { bar: HoverReadout | null; visibleIndicators: Set<string> }) {
  const maText = bar?.maValues.length ? bar.maValues.map((row) => `MA${row.windowSize} ${formatNumber(row.value)}`).join("  ") : "--";
  const bollText = bar?.boll ? `${formatNumber(bar.boll.upper)} / ${formatNumber(bar.boll.middle)} / ${formatNumber(bar.boll.lower)}` : "--";
  const macdText = bar?.macd ? `DIF ${formatNumber(bar.macd.dif)}  DEA ${formatNumber(bar.macd.dea)}  MACD ${formatNumber(bar.macd.hist)}` : "--";
  return (
    <div className="chartDataWindow">
      <span><em>日期</em><b>{bar ? formatTimeLabel(bar.time) : "--"}</b></span>
      <span><em>前收</em><b>{bar ? formatNumber(bar.previousClose) : "--"}</b></span>
      <span><em>开高低收</em><b>{bar ? `${formatNumber(bar.open)} / ${formatNumber(bar.high)} / ${formatNumber(bar.low)} / ${formatNumber(bar.close)}` : "--"}</b></span>
      <span><em>涨跌幅</em><b className={bar ? valueClass(bar.changePct) : ""}>{bar ? `${signedNumber(bar.change)} / ${signedPercent(bar.changePct)}` : "--"}</b></span>
      <span><em>振幅</em><b>{bar ? signedPercent(bar.amplitudePct) : "--"}</b></span>
      <span><em>量额</em><b>{bar ? `${formatVolume(bar.volume)} / ${formatAmount(bar.amount)}${bar.amountEstimated ? "估" : ""}` : "--"}</b></span>
      {visibleIndicators.has("ma") && <span className="wide"><em>均线</em><b>{maText}</b></span>}
      {visibleIndicators.has("boll") && <span className="wide"><em>BOLL</em><b>{bollText}</b></span>}
      {visibleIndicators.has("macd") && <span className="wide"><em>MACD</em><b>{macdText}</b></span>}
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
    amount: bar.amount,
  };
}

function normalizeChartData(data: ChartBar[]): ChartBar[] {
  const latestByTime = new Map<string, ChartBar>();
  for (const bar of data) latestByTime.set(String(bar.time), bar);
  return [...latestByTime.values()].sort((left, right) => timeSortValue(left.time) - timeSortValue(right.time));
}

function timeSortValue(value: Time): number {
  if (typeof value === "number") return value;
  return Date.parse(String(value));
}

function visibleCandleData(data: ChartBar[]) {
  return data.map((bar, index) => {
    if (bar.high !== bar.low || bar.open !== bar.close) return bar;
    const previousClose = data[index - 1]?.close ?? bar.close;
    const direction = bar.close >= previousClose ? 1 : -1;
    const tick = Math.max(0.01, Math.abs(bar.close) * 0.001);
    return {
      ...bar,
      open: bar.close - direction * tick * 0.35,
      close: bar.close + direction * tick * 0.35,
      high: bar.close + tick,
      low: bar.close - tick,
    };
  });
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

function bollingerBands(data: ReturnType<typeof toChartBar>[], windowSize = 20) {
  const rows = bollingerRows(data, windowSize);
  return {
    upper: rows.map((row) => ({ time: row.time, value: row.upper })),
    middle: rows.map((row) => ({ time: row.time, value: row.middle })),
    lower: rows.map((row) => ({ time: row.time, value: row.lower })),
  };
}

function bollingerRows(data: ChartBar[], windowSize = 20) {
  return data
    .map((bar, index) => {
      if (index + 1 < windowSize) return null;
      const slice = data.slice(index + 1 - windowSize, index + 1);
      const middle = slice.reduce((total, row) => total + row.close, 0) / windowSize;
      const variance = slice.reduce((total, row) => total + (row.close - middle) ** 2, 0) / windowSize;
      const band = Math.sqrt(variance) * 2;
      return { time: bar.time, upper: middle + band, middle, lower: middle - band };
    })
    .filter((row): row is { time: Time; upper: number; middle: number; lower: number } => row !== null);
}

function macdRows(data: ChartBar[]) {
  const closes = data.map((row) => row.close);
  const ema12 = ema(closes, 12);
  const ema26 = ema(closes, 26);
  const dif = ema12.map((value, index) => value - ema26[index]);
  const dea = ema(dif, 9);
  return data.map((bar, index) => ({
    time: bar.time,
    dif: dif[index],
    dea: dea[index],
    hist: (dif[index] - dea[index]) * 2,
  }));
}

function buildReadoutByTime(data: ChartBar[], maWindows: number[]): Map<string, HoverReadout> {
  const maMaps = maWindows.map((windowSize, index) => ({
    color: maColors[index % maColors.length],
    rows: new Map(movingAverage(data, windowSize).map((row) => [String(row.time), row.value])),
    windowSize,
  }));
  const bollMap = new Map(bollingerRows(data).map((row) => [String(row.time), row]));
  const macdMap = new Map(macdRows(data).map((row) => [String(row.time), row]));
  return new Map(data.map((bar, index) => {
    const previousClose = data[index - 1]?.close ?? bar.open;
    const change = bar.close - previousClose;
    const changePct = previousClose ? change / previousClose : 0;
    const timeKey = String(bar.time);
    return [timeKey, {
      ...bar,
      amount: bar.amount ?? bar.close * bar.volume,
      amountEstimated: bar.amount === null || bar.amount === undefined,
      previousClose,
      change,
      changePct,
      amplitudePct: previousClose ? (bar.high - bar.low) / previousClose : 0,
      maValues: maMaps
        .map((row) => {
          const value = row.rows.get(timeKey);
          return value === undefined ? null : { windowSize: row.windowSize, value, color: row.color };
        })
        .filter((row): row is { windowSize: number; value: number; color: string } => row !== null),
      boll: bollMap.get(timeKey),
      macd: macdMap.get(timeKey),
    }];
  }));
}

function ema(values: number[], period: number) {
  const multiplier = 2 / (period + 1);
  return values.reduce<number[]>((rows, value, index) => {
    rows.push(index === 0 ? value : value * multiplier + rows[index - 1] * (1 - multiplier));
    return rows;
  }, []);
}

function formatNumber(value: number) {
  return value.toFixed(2);
}

function formatVolume(value: number) {
  if (value >= 100000000) return `${(value / 100000000).toFixed(2)}亿`;
  if (value >= 10000) return `${(value / 10000).toFixed(1)}万`;
  return String(value);
}

function formatAmount(value: number) {
  if (value >= 100000000) return `${(value / 100000000).toFixed(2)}亿`;
  if (value >= 10000) return `${(value / 10000).toFixed(1)}万`;
  return value.toFixed(0);
}

function signedNumber(value: number) {
  const sign = value > 0 ? "+" : "";
  return `${sign}${formatNumber(value)}`;
}

function signedPercent(value: number) {
  const sign = value > 0 ? "+" : "";
  return `${sign}${(value * 100).toFixed(2)}%`;
}

function valueClass(value: number) {
  if (value > 0) return "upText";
  if (value < 0) return "downText";
  return "mutedText";
}

function formatTimeLabel(value: Time) {
  if (typeof value === "string") return value.length >= 16 ? value.slice(0, 16) : value;
  if (typeof value !== "number") return `${value.year}-${padTime(value.month)}-${padTime(value.day)}`;
  const date = new Date(value * 1000);
  return `${date.getFullYear()}-${padTime(date.getMonth() + 1)}-${padTime(date.getDate())} ${padTime(date.getHours())}:${padTime(date.getMinutes())}`;
}

function padTime(value: number) {
  return String(value).padStart(2, "0");
}
