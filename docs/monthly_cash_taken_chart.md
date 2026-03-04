# Monthly cash taken bar chart (Gym New Sales)

Bar chart of **cash taken** by month plus **New sales** and **New sales (trend)** lines. No CAC in this chart. Uses two queries: `monthlyCashTakenQuery` (bars) and `monthlyCacQuery` (new_sale_count only, for the two lines).

## Queries

- **Cash taken:** [../monthly_cash_taken_query.sql](../monthly_cash_taken_query.sql). Retool query: `monthlyCashTakenQuery`. Returns `month`, `cash_taken`.
- **New sales (for lines only):** Use the same query that gives new sales by month (e.g. `monthlyCacQuery`). We only use its `month` and `new_sale_count` columns; no ad spend or CAC is shown.

Trigger both on app load and when `dateRangePicker1` or `gymLocationFilter` change.

## Chart (Graph 2): Data

Three traces: **Cash taken** (bar, left axis), **New sales** (line, right axis), **New sales (trend)** (line, right axis). Merges `monthlyCashTakenQuery` and `monthlyCacQuery` by month. Replace query names if different.

```javascript
{{ (() => {
  const toDate = (v) => (v == null ? null : (typeof v === 'string' ? v : (v.toISOString && v.toISOString().slice(0, 10)) || String(v).slice(0, 10)));
  const parseRows = (raw, monthKey, valueKey) => {
    if (!raw) return { months: [], values: [] };
    const isCol = raw && typeof raw === 'object' && !Array.isArray(raw) && (Array.isArray(raw[monthKey]) || Array.isArray(raw[monthKey.toUpperCase()]));
    if (isCol) {
      const m = raw[monthKey] || raw[monthKey.toUpperCase()] || [];
      const v = raw[valueKey] || raw[valueKey.toUpperCase()] || [];
      const len = Math.min(m.length, v.length);
      return {
        months: Array.from({ length: len }, (_, i) => toDate(m[i]) ?? m[i]),
        values: Array.from({ length: len }, (_, i) => (valueKey === 'cash_taken' ? Number(v[i]) || 0 : Math.max(0, Number(v[i]) ?? 0)))
      };
    }
    const rows = Array.isArray(raw) ? raw : [];
    return {
      months: rows.map(r => toDate(r[monthKey] ?? r[monthKey.toUpperCase()]) ?? r[monthKey] ?? r[monthKey.toUpperCase()]),
      values: rows.map(r => (valueKey === 'cash_taken' ? Number(r[valueKey] ?? r[valueKey.toUpperCase()]) || 0 : Math.max(0, Number(r[valueKey] ?? r[valueKey.toUpperCase()]) ?? 0)))
    };
  };
  const cash = parseRows(monthlyCashTakenQuery?.data, 'month', 'cash_taken');
  const sales = parseRows(monthlyCacQuery?.data, 'month', 'new_sale_count');
  const monthSet = new Set([...(cash.months || []), ...(sales.months || [])]);
  const month = Array.from(monthSet).sort((a, b) => (a || '').localeCompare(b || ''));
  if (month.length === 0) {
    month.push(new Date().toISOString().slice(0, 10));
  }
  const cashMap = new Map((cash.months || []).map((m, i) => [String(m).slice(0, 10), cash.values[i]]));
  const salesMap = new Map((sales.months || []).map((m, i) => [String(m).slice(0, 10), sales.values[i]]));
  const cashTaken = month.map(m => cashMap.get(String(m).slice(0, 10)) ?? 0);
  const newSaleCount = month.map(m => salesMap.get(String(m).slice(0, 10)) ?? 0);

  function linearRegression(xNum, yArr) {
    const points = xNum.map((x, i) => ({ x, y: yArr[i] })).filter(p => p.y != null && Number.isFinite(p.y));
    const len = points.length;
    if (len < 2) { const meanY = len === 1 ? points[0].y : 0; return { slope: 0, intercept: meanY }; }
    let sumX = 0, sumY = 0, sumXY = 0, sumXX = 0;
    for (const p of points) { sumX += p.x; sumY += p.y; sumXY += p.x * p.y; sumXX += p.x * p.x; }
    const denom = len * sumXX - sumX * sumX;
    const slope = Math.abs(denom) < 1e-10 ? 0 : (len * sumXY - sumX * sumY) / denom;
    const intercept = (sumY - slope * sumX) / len;
    return { slope, intercept };
  }
  const xNum = month.map((_, i) => i);
  const { slope: m1, intercept: b1 } = linearRegression(xNum, newSaleCount);
  const newClientsTrendY = xNum.map(i => Math.max(0, m1 * i + b1));

  return [
    { x: month, y: cashTaken, name: "Cash taken ($)", type: "bar", yaxis: "y", hoverinfo: "x+y+name" },
    { x: month, y: newSaleCount, name: "New sales", type: "scatter", yaxis: "y2", hoverinfo: "x+y+name" },
    { x: month, y: newClientsTrendY, name: "New sales (trend)", type: "scatter", yaxis: "y2", hoverinfo: "skip" }
  ];
})() }}
```

## Chart (Graph 2): Layout

Dual y-axis: **left** = Cash taken ($), **right** = New sales (no labels). Replace `dateRangePicker1` if different.

```javascript
{{
  (() => {
    const start = dateRangePicker1?.value?.start;
    const end = dateRangePicker1?.value?.end;
    const startStr = start != null ? (typeof start === 'string' ? start.slice(0, 10) : (start.toISOString?.()?.slice(0, 10) || String(start).slice(0, 10))) : 'DATE 1';
    const endStr = end != null ? (typeof end === 'string' ? end.slice(0, 10) : (end.toISOString?.()?.slice(0, 10) || String(end).slice(0, 10))) : 'DATE 2';
    return {
      autosize: true,
      title: { text: "Monthly cash taken (Gym New Sales) " + startStr + " - " + endStr, font: { family: "Reckless Neue Trial, Arial, sans-serif", size: 20, color: "#333333" } },
      font: { family: "Reckless Neue Trial, Arial, sans-serif", color: "#333333" },
      plot_bgcolor: "#ffffff",
      paper_bgcolor: "#ffffff",
      hovermode: "x unified",
      margin: { t: 100, r: 60, b: 60, l: 80, pad: 10 },
      legend: { x: 0, y: 1.1, bgcolor: "rgba(255, 255, 255, 0.8)", orientation: "h", font: { family: "Reckless Neue Trial, Arial, sans-serif" } },
      xaxis: { title: { text: "Month", font: { family: "Reckless Neue Trial, Arial, sans-serif" } }, tickformat: "%b %Y", showgrid: true, gridcolor: "#e0e0e0", zeroline: false },
      yaxis: { title: { text: "Cash taken ($)", font: { family: "Reckless Neue Trial, Arial, sans-serif", color: "#2196F3" } }, tickfont: { family: "Reckless Neue Trial, Arial, sans-serif", color: "#2196F3" }, tickprefix: "$", separatethousands: true, showgrid: true, gridcolor: "#e0e0e0", zeroline: false, rangemode: "tozero" },
      yaxis2: { overlaying: "y", side: "right", showgrid: false, zeroline: false, showticklabels: false, ticks: "", showline: false, title: { text: "" } }
    };
  })()
}}
```

## Checklist

- Have both `monthlyCashTakenQuery` and `monthlyCacQuery` (or equivalent with `month` + `new_sale_count`); trigger on `dateRangePicker1` and `gymLocationFilter`.
- Chart Data = expression above; Layout = expression above.
- Chart shows: cash taken bars (left), New sales line + trend (right). No CAC.

## Single Figure binding (with top buffer)

To add a buffer above the tallest bar so the chart doesn’t sit flush to the top, use one expression that returns `{ data, layout }` and set the left y-axis range from the data. Bind this to the chart’s **Figure** or **Value** prop and leave **Data** and **Layout** empty.

The left y-axis is set to `[0, max(cash_taken) * 1.15]` (15% headroom). Replace query names and `dateRangePicker1` if different.

```javascript
{{
  (() => {
    const toDate = (v) => (v == null ? null : (typeof v === 'string' ? v : (v.toISOString && v.toISOString().slice(0, 10)) || String(v).slice(0, 10)));
    const parseRows = (raw, monthKey, valueKey) => {
      if (!raw) return { months: [], values: [] };
      const isCol = raw && typeof raw === 'object' && !Array.isArray(raw) && (Array.isArray(raw[monthKey]) || Array.isArray(raw[monthKey.toUpperCase()]));
      if (isCol) {
        const m = raw[monthKey] || raw[monthKey.toUpperCase()] || [];
        const v = raw[valueKey] || raw[valueKey.toUpperCase()] || [];
        const len = Math.min(m.length, v.length);
        return {
          months: Array.from({ length: len }, (_, i) => toDate(m[i]) ?? m[i]),
          values: Array.from({ length: len }, (_, i) => (valueKey === 'cash_taken' ? Number(v[i]) || 0 : Math.max(0, Number(v[i]) ?? 0)))
        };
      }
      const rows = Array.isArray(raw) ? raw : [];
      return {
        months: rows.map(r => toDate(r[monthKey] ?? r[monthKey.toUpperCase()]) ?? r[monthKey] ?? r[monthKey.toUpperCase()]),
        values: rows.map(r => (valueKey === 'cash_taken' ? Number(r[valueKey] ?? r[valueKey.toUpperCase()]) || 0 : Math.max(0, Number(r[valueKey] ?? r[valueKey.toUpperCase()]) ?? 0)))
      };
    };
    const cash = parseRows(monthlyCashTakenQuery?.data, 'month', 'cash_taken');
    const sales = parseRows(monthlyCacQuery?.data, 'month', 'new_sale_count');
    const monthSet = new Set([...(cash.months || []), ...(sales.months || [])]);
    const month = Array.from(monthSet).sort((a, b) => (a || '').localeCompare(b || ''));
    if (month.length === 0) month.push(new Date().toISOString().slice(0, 10));
    const cashMap = new Map((cash.months || []).map((m, i) => [String(m).slice(0, 10), cash.values[i]]));
    const salesMap = new Map((sales.months || []).map((m, i) => [String(m).slice(0, 10), sales.values[i]]));
    const cashTaken = month.map(m => cashMap.get(String(m).slice(0, 10)) ?? 0);
    const newSaleCount = month.map(m => salesMap.get(String(m).slice(0, 10)) ?? 0);

    function linearRegression(xNum, yArr) {
      const points = xNum.map((x, i) => ({ x, y: yArr[i] })).filter(p => p.y != null && Number.isFinite(p.y));
      const len = points.length;
      if (len < 2) { const meanY = len === 1 ? points[0].y : 0; return { slope: 0, intercept: meanY }; }
      let sumX = 0, sumY = 0, sumXY = 0, sumXX = 0;
      for (const p of points) { sumX += p.x; sumY += p.y; sumXY += p.x * p.y; sumXX += p.x * p.x; }
      const denom = len * sumXX - sumX * sumX;
      const slope = Math.abs(denom) < 1e-10 ? 0 : (len * sumXY - sumX * sumY) / denom;
      const intercept = (sumY - slope * sumX) / len;
      return { slope, intercept };
    }
    const xNum = month.map((_, i) => i);
    const { slope: m1, intercept: b1 } = linearRegression(xNum, newSaleCount);
    const newClientsTrendY = xNum.map(i => Math.max(0, m1 * i + b1));

    const maxCash = Math.max(1, ...cashTaken);
    const yMax = maxCash * 1.15;

    const start = dateRangePicker1?.value?.start;
    const end = dateRangePicker1?.value?.end;
    const startStr = start != null ? (typeof start === 'string' ? start.slice(0, 10) : (start.toISOString?.()?.slice(0, 10) || String(start).slice(0, 10))) : 'DATE 1';
    const endStr = end != null ? (typeof end === 'string' ? end.slice(0, 10) : (end.toISOString?.()?.slice(0, 10) || String(end).slice(0, 10))) : 'DATE 2';

    const data = [
      { x: month, y: cashTaken, name: "Cash taken ($)", type: "bar", yaxis: "y", hoverinfo: "x+y+name" },
      { x: month, y: newSaleCount, name: "New sales", type: "scatter", yaxis: "y2", hoverinfo: "x+y+name" },
      { x: month, y: newClientsTrendY, name: "New sales (trend)", type: "scatter", yaxis: "y2", hoverinfo: "skip" }
    ];
    const layout = {
      autosize: true,
      title: { text: "Monthly cash taken (Gym New Sales) " + startStr + " - " + endStr, font: { family: "Reckless Neue Trial, Arial, sans-serif", size: 20, color: "#333333" } },
      font: { family: "Reckless Neue Trial, Arial, sans-serif", color: "#333333" },
      plot_bgcolor: "#ffffff",
      paper_bgcolor: "#ffffff",
      hovermode: "x unified",
      margin: { t: 100, r: 60, b: 60, l: 80, pad: 10 },
      legend: { x: 0, y: 1.1, bgcolor: "rgba(255, 255, 255, 0.8)", orientation: "h", font: { family: "Reckless Neue Trial, Arial, sans-serif" } },
      xaxis: { title: { text: "Month", font: { family: "Reckless Neue Trial, Arial, sans-serif" } }, tickformat: "%b %Y", showgrid: true, gridcolor: "#e0e0e0", zeroline: false },
      yaxis: { title: { text: "Cash taken ($)", font: { family: "Reckless Neue Trial, Arial, sans-serif", color: "#2196F3" } }, tickfont: { family: "Reckless Neue Trial, Arial, sans-serif", color: "#2196F3" }, tickprefix: "$", separatethousands: true, showgrid: true, gridcolor: "#e0e0e0", zeroline: false, range: [0, yMax] },
      yaxis2: { overlaying: "y", side: "right", showgrid: false, zeroline: false, showticklabels: false, ticks: "", showline: false, title: { text: "" } }
    };
    return { data, layout };
  })()
}}
```
