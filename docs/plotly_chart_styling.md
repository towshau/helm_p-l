# Plotly chart styling reference

Use these rules across Retool Chart components (Plotly line/bar/etc.) so all dashboards look consistent.

---

## Font, size, and colour rules

| Rule | Value |
|------|--------|
| **Font family** | `Reckless Neue Trial, Arial, sans-serif` (title, axes, legend, global `font`) |
| **Title** | `size: 20`, `color: "#333333"` |
| **Axis titles/ticks** | Same font family; use axis-specific accent colour (e.g. `#2196F3` for primary y-axis) |
| **Grid** | `showgrid: true`, `gridcolor: "#e0e0e0"` |
| **Background** | `plot_bgcolor: "#ffffff"`, `paper_bgcolor: "#ffffff"` |
| **Legend** | `x: 0`, `y: 1.1`, `bgcolor: "rgba(255, 255, 255, 0.8)"`, `orientation: "h"`, same font |
| **Hover** | `hovermode: "x unified"` |
| **Margins** | `t: 100`, `r: 100`, `b: 60`, `l: 80`, `pad: 10` |
| **Autosize** | `autosize: true` |

**Notes:** For a second y-axis (e.g. dual-metric charts), give it its own accent colour in `titlefont`/`tickfont` (e.g. `#FF6B6B` for the second series) and set `showgrid: false` on the overlay axis. Omit `range` on axes to let Plotly autoscale unless you need fixed bounds.

---

## Reusable layout snippet

Copy this into a Retool Chart’s **Layout** and replace the placeholders (title text, x/y axis titles, and any dynamic `{{ }}` bindings).

```json
{
  "title": {
    "text": "Your chart title",
    "font": {
      "family": "Reckless Neue Trial, Arial, sans-serif",
      "size": 20,
      "color": "#333333"
    }
  },
  "font": {
    "family": "Reckless Neue Trial, Arial, sans-serif"
  },
  "xaxis": {
    "title": "Date",
    "type": "date",
    "showgrid": true,
    "gridcolor": "#e0e0e0"
  },
  "yaxis": {
    "title": "Y axis label",
    "titlefont": {
      "color": "#2196F3",
      "family": "Reckless Neue Trial, Arial, sans-serif"
    },
    "tickfont": {
      "color": "#2196F3",
      "family": "Reckless Neue Trial, Arial, sans-serif"
    },
    "showgrid": true,
    "gridcolor": "#e0e0e0",
    "automargin": true
  },
  "hovermode": "x unified",
  "showlegend": true,
  "legend": {
    "x": 0,
    "y": 1.1,
    "bgcolor": "rgba(255, 255, 255, 0.8)",
    "orientation": "h",
    "font": {
      "family": "Reckless Neue Trial, Arial, sans-serif"
    }
  },
  "plot_bgcolor": "#ffffff",
  "paper_bgcolor": "#ffffff",
  "autosize": true,
  "margin": {
    "t": 100,
    "r": 100,
    "b": 60,
    "l": 80,
    "pad": 10
  }
}
```

---

## CAC line chart

CAC = Ad Spend ÷ New Client Count. This section gives you the **query**, **Data** binding, and **Layout** for a line graph of CAC by month over the dashboard date range.

### 1. Monthly CAC query (Retool SQL)

Create a Retool SQL resource query (e.g. `monthlyCacQuery`) that runs when the app loads and when `dateRangePicker1` (and optionally `gymLocationFilter`) change. Use the query below so it returns one row per month with `month`, `ad_spend`, and `new_sale_count`.

```sql
WITH months AS (
  SELECT date_trunc('month', d)::date AS month
  FROM generate_series(
    {{ dateRangePicker1.value.start }}::date,
    {{ dateRangePicker1.value.end }}::date,
    '1 month'::interval
  ) AS d
),
ad_spend_by_month AS (
  SELECT
    date_trunc('month', date)::date AS month,
    COALESCE(SUM(debit), 0) - COALESCE(SUM(credit), 0) AS ad_spend
  FROM public.fin_pandl
  WHERE category = 'Advertising'
    AND date >= {{ dateRangePicker1.value.start }}::date
    AND date <= {{ dateRangePicker1.value.end }}::date
  GROUP BY date_trunc('month', date)
),
new_sales_by_month AS (
  SELECT
    date_trunc('month', mm.start_date)::date AS month,
    COUNT(DISTINCT (mm.member_id, mm.start_date)) AS new_sale_count
  FROM public.member_memberships mm
  WHERE mm.membership_stage = 'newsale'
    AND mm.primary_membership_id IS NULL
    AND mm.start_date >= {{ dateRangePicker1.value.start }}::date
    AND mm.start_date <= {{ dateRangePicker1.value.end }}::date
    AND (
      {{ !gymLocationFilter.value || gymLocationFilter.value === '' }}
      OR LOWER(mm.gym) = LOWER({{ gymLocationFilter.value }})
    )
  GROUP BY date_trunc('month', mm.start_date)
)
SELECT
  m.month,
  COALESCE(a.ad_spend, 0) AS ad_spend,
  COALESCE(n.new_sale_count, 0) AS new_sale_count
FROM months m
LEFT JOIN ad_spend_by_month a ON a.month = m.month
LEFT JOIN new_sales_by_month n ON n.month = m.month
ORDER BY m.month;
```

Optional: to filter ad spend by gym so it matches the new-client filter, add to the `ad_spend_by_month` WHERE (if `fin_pandl` has a `gym` column):

```sql
AND (
  {{ !gymLocationFilter.value || gymLocationFilter.value === '' }}
  OR LOWER(gym) = LOWER({{ gymLocationFilter.value }})
)
```

### 2. Chart Data (Plotly trace)

In the Retool Chart component, set **Data** to a Plotly trace array. Use the query result to build one line: x = month, y = CAC (with null when there are no new clients so you don’t divide by zero).

**Data** – paste into the Chart’s Data field as a single Retool expression (one `{{ }}` wrapper). Replace `monthlyCacQuery` with your actual query name if different.

The Retool Plotly JSON chart often **resets** trace keys it doesn’t recognize (e.g. `visible` → false, and “container line/marker did not get coerced”). Use one of the options below.

**Option A – Minimal trace (recommended if Option B isn’t available)**  
Send only `x`, `y`, `name`, and `type`. Do **not** set `mode`, `line`, `marker`, or `visible` in Data. To avoid “Trace 0 got defaulted to be not visible”: (1) use only months with new clients so every `y` is a number; (2) ensure the trace is never empty—if there are no valid points, add one placeholder point so the trace has at least one; (3) format `x` as ISO date strings (e.g. `"2025-08-01"`) so the component accepts them. Style the line/markers in the chart’s **Series** or **Appearance** if needed.

```javascript
{{ (() => {
  const data = Array.isArray(monthlyCacQuery?.data) ? monthlyCacQuery.data : [];
  const valid = data.filter(r => (r.new_sale_count ?? r.NEW_SALE_COUNT ?? 0) > 0);
  const toDate = (v) => (v == null ? null : (typeof v === 'string' ? v : v.toISOString?.()?.slice(0, 10) || String(v).slice(0, 10)));
  const x = valid.map(r => toDate(r.month ?? r.MONTH) || r.month ?? r.MONTH);
  const y = valid.map(r => {
    const count = r.new_sale_count ?? r.NEW_SALE_COUNT ?? 0;
    const spend = r.ad_spend ?? r.AD_SPEND ?? 0;
    return spend / count;
  });
  if (x.length === 0 && data.length > 0) {
    x.push(toDate(data[0].month ?? data[0].MONTH) || data[0].month ?? data[0].MONTH);
    y.push(0);
  } else if (x.length === 0) {
    x.push(new Date().toISOString().slice(0, 10));
    y.push(0);
  }
  return [{ x, y, name: "CAC", type: "scatter" }];
})() }}
```

**Option B – Full Plotly figure in one binding**  
If your chart has a single prop that accepts the whole figure (e.g. **Figure**, **Value**, or **Config**), pass `{ data, layout }` there and leave **Data** / **Layout** empty. That skips per-trace coercion and keeps the trace visible with full control over line/marker. Use the same layout JSON as in section 3 below.

```javascript
{{ (() => {
  const data = Array.isArray(monthlyCacQuery?.data) ? monthlyCacQuery.data : [];
  const trace = {
    x: data.map(r => r.month ?? r.MONTH),
    y: data.map(r => {
      const count = r.new_sale_count ?? r.NEW_SALE_COUNT ?? 0;
      const spend = r.ad_spend ?? r.AD_SPEND ?? 0;
      return count > 0 ? spend / count : null;
    }),
    name: "CAC",
    type: "scatter",
    mode: "lines+markers",
    line: { color: "#2196F3", width: 2 },
    marker: { color: "#2196F3", size: 8 }
  };
  const layout = { /* paste full layout from section 3 */ };
  return { data: [trace], layout };
})() }}
```

**Option C – Table + column mapping**  
If you have a standard **Chart** (not “Plotly JSON”) with type **Line**, set **Data** to `monthlyCacQuery.data` and in the chart’s **Series** map the **X-axis** to the month column and **Y-axis** to a series that uses a formula like `currentRow.AD_SPEND / (currentRow.NEW_SALE_COUNT || 1)` (or add a computed column in a transformer). Then you avoid Plotly trace format and coercion entirely.

### 2b. Chart Data: Ad spend + New clients + CAC with lines of best fit

Use this **Data** expression when your chart has three series (Ad spend bar, New clients line, CAC line) on separate y-axes and you want **dashed trend lines** for New clients and CAC. It adds two extra traces computed with least-squares linear regression. Your **Layout** stays the same (e.g. title "Monthly Ad Spend, New Clients, and CAC", `yaxis`, `yaxis2`, `yaxis3`).

**Data shape:** The expression supports both formats Retool might use:
- **Columnar:** `monthlyCacQuery.data` is an object with array properties, e.g. `{ month: [...], ad_spend: [...], new_sale_count: [...], cac: [...] }` (when you bind `monthlyCacQuery.data.month` as x in the UI).
- **Row-based:** `monthlyCacQuery.data` is an array of rows, e.g. `[{ month, ad_spend, new_sale_count, cac }, ...]`.

Paste the following into the Chart's **Data** field as a single Retool expression. Replace `monthlyCacQuery` with your query name if different. Use only the trace keys Retool accepts (`x`, `y`, `name`, `type`, `yaxis`) to avoid "did not get coerced" / "defaulted to be not visible" errors.

```javascript
{{ (() => {
  const raw = monthlyCacQuery?.data;
  const isColumnar = raw && typeof raw === 'object' && !Array.isArray(raw) && (Array.isArray(raw.month) || Array.isArray(raw.MONTH));
  let month, adSpend, newSaleCount, cac;
  if (isColumnar) {
    const m = raw.month || raw.MONTH || [];
    const a = raw.ad_spend || raw.AD_SPEND || [];
    const n = raw.new_sale_count || raw.NEW_SALE_COUNT || [];
    const c = raw.cac || raw.CAC;
    const len = Math.min(m.length, a.length, n.length, c && Array.isArray(c) ? c.length : m.length);
    const toDate = (v) => (v == null ? null : (typeof v === 'string' ? v : (v.toISOString && v.toISOString().slice(0, 10)) || String(v).slice(0, 10)));
    month = Array.from({ length: len }, (_, i) => toDate(m[i]) ?? m[i]);
    adSpend = Array.from({ length: len }, (_, i) => Number(a[i]) || 0);
    newSaleCount = Array.from({ length: len }, (_, i) => Number(n[i]) ?? 0);
    cac = Array.isArray(c) ? Array.from({ length: len }, (_, i) => (c[i] != null && Number.isFinite(c[i]) ? c[i] : (newSaleCount[i] > 0 ? adSpend[i] / newSaleCount[i] : null))) : Array.from({ length: len }, (_, i) => (newSaleCount[i] > 0 ? adSpend[i] / newSaleCount[i] : null));
  } else {
    const data = Array.isArray(raw) ? raw : [];
    const toDate = (v) => (v == null ? null : (typeof v === 'string' ? v : v.toISOString?.()?.slice(0, 10) || String(v).slice(0, 10)));
    month = data.map(r => toDate(r.month ?? r.MONTH) ?? r.month ?? r.MONTH);
    adSpend = data.map(r => Number(r.ad_spend ?? r.AD_SPEND ?? 0) || 0);
    newSaleCount = data.map(r => Number(r.new_sale_count ?? r.NEW_SALE_COUNT ?? 0) ?? 0);
    cac = data.map(r => { const c = r.cac ?? r.CAC; if (c != null && Number.isFinite(c)) return c; const count = r.new_sale_count ?? r.NEW_SALE_COUNT ?? 0; const spend = r.ad_spend ?? r.AD_SPEND ?? 0; return count > 0 ? spend / count : null; });
  }
  const n = (month && month.length) || 0;
  if (n === 0) return [{ x: [new Date().toISOString().slice(0, 10)], y: [0], name: "Ad spend ($)", type: "bar", yaxis: "y" }];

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
  const xNum = Array.from({ length: n }, (_, i) => i);
  const { slope: m1, intercept: b1 } = linearRegression(xNum, newSaleCount);
  const newClientsTrendY = xNum.map(i => m1 * i + b1);
  const cacX = [], cacY = [];
  cac.forEach((val, i) => { if (val != null && Number.isFinite(val)) { cacX.push(i); cacY.push(val); } });
  const { slope: m2, intercept: b2 } = linearRegression(cacX, cacY);
  const cacTrendY = xNum.map(i => m2 * i + b2);

    return [
      { x: month, y: adSpend, name: "Ad spend ($)", type: "bar", yaxis: "y" },
      { x: month, y: newSaleCount, name: "New sales", type: "scatter", yaxis: "y2" },
      { x: month, y: cac, name: "CAC ($/new client)", type: "scatter", yaxis: "y3" },
      { x: month, y: newClientsTrendY, name: "New sales (trend)", type: "scatter", yaxis: "y2" },
      { x: month, y: cacTrendY, name: "CAC (trend)", type: "scatter", yaxis: "y3" }
    ];
})() }}
```

- **Columns**: Supports both lowercase and uppercase (`month`/`MONTH`, `ad_spend`/`AD_SPEND`, etc.). If the query does not return `cac`, it is computed as `ad_spend / new_sale_count` (null when there are no new clients).
- **Trend lines**: New clients trend uses all rows; CAC trend uses only months with valid CAC. Both use month index for regression.
- **Layout**: Use the layout in section 2c below (correct `xaxis.title` object and lowercase keys like `legend`, `hovermode`) to avoid "xaxis title must be linked to an object" and similar errors.

### 2c. Layout for Ad spend + New clients + CAC chart (with trend lines)

Use this **Layout** with the Data in section 2b. All keys are valid Plotly/Retool keys: `xaxis.title` is an object, `legend` (lowercase), `hovermode` (not "hovernode"). **Important:** `overlaying` must be the string `"y"` (overlay the main y-axis), and `side` must be `"right"`. If your Layout panel shows `overlaying: "right"`, that is wrong and will jumble all axes on the left—fix it to `overlaying: "y"` and `side: "right"`.

Paste into the Chart's **Layout** field as a single expression:

```javascript
{{
  ({
    autosize: true,
    title: { text: "Monthly Ad Spend, New Clients, and CAC", font: { family: "Reckless Neue Trial, Arial, sans-serif", size: 20, color: "#333333" } },
    font: { family: "Reckless Neue Trial, Arial, sans-serif", color: "#333333" },
    plot_bgcolor: "#ffffff",
    paper_bgcolor: "#ffffff",
    hovermode: "x unified",
    showlegend: true,
    legend: { x: 0, y: 1.1, bgcolor: "rgba(255, 255, 255, 0.8)", orientation: "h", font: { family: "Reckless Neue Trial, Arial, sans-serif" } },
    margin: { t: 100, r: 60, b: 60, l: 80, pad: 10 },
    xaxis: { title: { text: "Month", font: { family: "Reckless Neue Trial, Arial, sans-serif" } }, tickformat: "%b %Y", showgrid: true, gridcolor: "#e0e0e0", zeroline: false },
    yaxis: { title: { text: "Ad spend ($)", font: { family: "Reckless Neue Trial, Arial, sans-serif", color: "#2196F3" } }, tickfont: { family: "Reckless Neue Trial, Arial, sans-serif", color: "#2196F3" }, tickprefix: "$", separatethousands: true, showgrid: true, gridcolor: "#e0e0e0", zeroline: false },
    yaxis2: { overlaying: "y", side: "right", showgrid: false, zeroline: false, showticklabels: false, ticks: "", showline: false, title: { text: "" } },
    yaxis3: { overlaying: "y", side: "right", position: 1, showgrid: false, zeroline: false, showticklabels: false, ticks: "", showline: false, title: { text: "" } }
  })()
}}
```

**If adding this Layout clears the data or jumbles the y-axes:** Use section 2d instead (single Figure binding).

### 2d. Single Figure binding (Data + Layout together)

If the chart has a **Figure**, **Value**, or **Config** prop that accepts the full Plotly figure, use one expression that returns `{ data, layout }` and bind it there. Leave **Data** and **Layout** empty (or at default). This avoids Retool merging layout in a way that overwrites or breaks the chart.

Replace the Chart's **Figure** (or **Value**) with this single expression; remove or clear the separate Data and Layout bindings for this chart.

```javascript
{{
  (() => {
    const raw = monthlyCacQuery?.data;
    const isColumnar = raw && typeof raw === 'object' && !Array.isArray(raw) && (Array.isArray(raw.month) || Array.isArray(raw.MONTH));
    let month, adSpend, newSaleCount, cac;
    if (isColumnar) {
      const m = raw.month || raw.MONTH || [];
      const a = raw.ad_spend || raw.AD_SPEND || [];
      const n = raw.new_sale_count || raw.NEW_SALE_COUNT || [];
      const c = raw.cac || raw.CAC;
      const len = Math.min(m.length, a.length, n.length, c && Array.isArray(c) ? c.length : m.length);
      const toDate = (v) => (v == null ? null : (typeof v === 'string' ? v : (v.toISOString && v.toISOString().slice(0, 10)) || String(v).slice(0, 10)));
      month = Array.from({ length: len }, (_, i) => toDate(m[i]) ?? m[i]);
      adSpend = Array.from({ length: len }, (_, i) => Number(a[i]) || 0);
      newSaleCount = Array.from({ length: len }, (_, i) => Number(n[i]) ?? 0);
      cac = Array.isArray(c) ? Array.from({ length: len }, (_, i) => (c[i] != null && Number.isFinite(c[i]) ? c[i] : (newSaleCount[i] > 0 ? adSpend[i] / newSaleCount[i] : null))) : Array.from({ length: len }, (_, i) => (newSaleCount[i] > 0 ? adSpend[i] / newSaleCount[i] : null));
    } else {
      const data = Array.isArray(raw) ? raw : [];
      const toDate = (v) => (v == null ? null : (typeof v === 'string' ? v : v.toISOString?.()?.slice(0, 10) || String(v).slice(0, 10)));
      month = data.map(r => toDate(r.month ?? r.MONTH) ?? r.month ?? r.MONTH);
      adSpend = data.map(r => Number(r.ad_spend ?? r.AD_SPEND ?? 0) || 0);
      newSaleCount = data.map(r => Number(r.new_sale_count ?? r.NEW_SALE_COUNT ?? 0) ?? 0);
      cac = data.map(r => { const c = r.cac ?? r.CAC; if (c != null && Number.isFinite(c)) return c; const count = r.new_sale_count ?? r.NEW_SALE_COUNT ?? 0; const spend = r.ad_spend ?? r.AD_SPEND ?? 0; return count > 0 ? spend / count : null; });
    }
    const n = (month && month.length) || 0;
    if (n === 0) return { data: [{ x: [new Date().toISOString().slice(0, 10)], y: [0], name: "Ad spend ($)", type: "bar", yaxis: "y" }], layout: {} };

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
    const xNum = Array.from({ length: n }, (_, i) => i);
    const { slope: m1, intercept: b1 } = linearRegression(xNum, newSaleCount);
    const newClientsTrendY = xNum.map(i => m1 * i + b1);
    const cacX = [], cacY = [];
    cac.forEach((val, i) => { if (val != null && Number.isFinite(val)) { cacX.push(i); cacY.push(val); } });
    const { slope: m2, intercept: b2 } = linearRegression(cacX, cacY);
    const cacTrendY = xNum.map(i => m2 * i + b2);

    const data = [
      { x: month, y: adSpend, name: "Ad spend ($)", type: "bar", yaxis: "y" },
      { x: month, y: newSaleCount, name: "New sales", type: "scatter", yaxis: "y2" },
      { x: month, y: cac, name: "CAC ($/new client)", type: "scatter", yaxis: "y3" },
      { x: month, y: newClientsTrendY, name: "New sales (trend)", type: "scatter", yaxis: "y2" },
      { x: month, y: cacTrendY, name: "CAC (trend)", type: "scatter", yaxis: "y3" }
    ];
    const layout = {
      autosize: true,
      title: { text: "Monthly Ad Spend, New Clients, and CAC", font: { family: "Reckless Neue Trial, Arial, sans-serif", size: 20, color: "#333333" } },
      font: { family: "Reckless Neue Trial, Arial, sans-serif", color: "#333333" },
      plot_bgcolor: "#ffffff",
      paper_bgcolor: "#ffffff",
      hovermode: "x unified",
      showlegend: true,
      legend: { x: 0, y: 1.1, bgcolor: "rgba(255, 255, 255, 0.8)", orientation: "h", font: { family: "Reckless Neue Trial, Arial, sans-serif" } },
      margin: { t: 100, r: 60, b: 60, l: 80, pad: 10 },
      xaxis: { title: { text: "Month", font: { family: "Reckless Neue Trial, Arial, sans-serif" } }, tickformat: "%b %Y", showgrid: true, gridcolor: "#e0e0e0", zeroline: false },
      yaxis: { title: { text: "Ad spend ($)", font: { family: "Reckless Neue Trial, Arial, sans-serif", color: "#2196F3" } }, tickfont: { family: "Reckless Neue Trial, Arial, sans-serif", color: "#2196F3" }, tickprefix: "$", separatethousands: true, showgrid: true, gridcolor: "#e0e0e0", zeroline: false },
      yaxis2: { overlaying: "y", side: "right", showgrid: false, zeroline: false, showticklabels: false, ticks: "", showline: false, title: { text: "" } },
      yaxis3: { overlaying: "y", side: "right", position: 1, showgrid: false, zeroline: false, showticklabels: false, ticks: "", showline: false, title: { text: "" } }
    };
    return { data, layout };
  })()
}}
```

### 2e. Graph 1: Ad spend + CAC only (split chart)

Use this when you have **split the combined chart into two charts**. This is **Graph 1**: Ad spend bars, CAC line, and CAC line of best fit only. No New sales or New sales (trend). Same data source: `monthlyCacQuery`.

**Data** – paste into the Chart's **Data** field. Replace `monthlyCacQuery` with your query name if different.

```javascript
{{ (() => {
  const raw = monthlyCacQuery?.data;
  const isColumnar = raw && typeof raw === 'object' && !Array.isArray(raw) && (Array.isArray(raw.month) || Array.isArray(raw.MONTH));
  let month, adSpend, newSaleCount, cac;
  if (isColumnar) {
    const m = raw.month || raw.MONTH || [];
    const a = raw.ad_spend || raw.AD_SPEND || [];
    const n = raw.new_sale_count || raw.NEW_SALE_COUNT || [];
    const c = raw.cac || raw.CAC;
    const len = Math.min(m.length, a.length, n.length, c && Array.isArray(c) ? c.length : m.length);
    const toDate = (v) => (v == null ? null : (typeof v === 'string' ? v : (v.toISOString && v.toISOString().slice(0, 10)) || String(v).slice(0, 10)));
    month = Array.from({ length: len }, (_, i) => toDate(m[i]) ?? m[i]);
    adSpend = Array.from({ length: len }, (_, i) => Number(a[i]) || 0);
    newSaleCount = Array.from({ length: len }, (_, i) => Number(n[i]) ?? 0);
    cac = Array.isArray(c) ? Array.from({ length: len }, (_, i) => (c[i] != null && Number.isFinite(c[i]) ? c[i] : (newSaleCount[i] > 0 ? adSpend[i] / newSaleCount[i] : null))) : Array.from({ length: len }, (_, i) => (newSaleCount[i] > 0 ? adSpend[i] / newSaleCount[i] : null));
  } else {
    const data = Array.isArray(raw) ? raw : [];
    const toDate = (v) => (v == null ? null : (typeof v === 'string' ? v : v.toISOString?.()?.slice(0, 10) || String(v).slice(0, 10)));
    month = data.map(r => toDate(r.month ?? r.MONTH) ?? r.month ?? r.MONTH);
    adSpend = data.map(r => Number(r.ad_spend ?? r.AD_SPEND ?? 0) || 0);
    newSaleCount = data.map(r => Number(r.new_sale_count ?? r.NEW_SALE_COUNT ?? 0) ?? 0);
    cac = data.map(r => { const c = r.cac ?? r.CAC; if (c != null && Number.isFinite(c)) return c; const count = r.new_sale_count ?? r.NEW_SALE_COUNT ?? 0; const spend = r.ad_spend ?? r.AD_SPEND ?? 0; return count > 0 ? spend / count : null; });
  }
  const n = (month && month.length) || 0;
  if (n === 0) return [{ x: [new Date().toISOString().slice(0, 10)], y: [0], name: "Ad spend ($)", type: "bar", yaxis: "y" }];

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
  const xNum = Array.from({ length: n }, (_, i) => i);
  const cacX = [], cacY = [];
  cac.forEach((val, i) => { if (val != null && Number.isFinite(val)) { cacX.push(i); cacY.push(val); } });
  const { slope: m2, intercept: b2 } = linearRegression(cacX, cacY);
  const cacTrendY = xNum.map(i => m2 * i + b2);

  return [
    { x: month, y: adSpend, name: "Ad spend ($)", type: "bar", yaxis: "y" },
    { x: month, y: cac, name: "CAC ($/new client)", type: "scatter", yaxis: "y2" },
    { x: month, y: cacTrendY, name: "CAC (trend)", type: "scatter", yaxis: "y2", hoverinfo: "skip" }
  ];
})() }}
```

**If the ad spend bars don't show:** The bar trace uses the **left** y-axis (`yaxis: "y"`). Your Layout must have the **left** axis titled **"Ad spend ($)"** and scaled for dollars (e.g. with `tickprefix: "$"`). If the left axis is titled "CAC ($)" or set up for CAC scale, the bars will be on the wrong scale and can disappear. Use the Layout below and ensure you're using the **Graph 1 Data** (three traces: bar, CAC line, CAC trend) above.

**Layout (Graph 1)** – title includes the selected date range; only `yaxis` (Ad spend, left) and `yaxis2` (CAC, right). No `yaxis3`. Replace `dateRangePicker1` with your date range picker's name if different. Paste into the Chart's **Layout** field:

```javascript
{{
  (() => {
    const start = dateRangePicker1?.value?.start;
    const end = dateRangePicker1?.value?.end;
    const startStr = start != null ? (typeof start === 'string' ? start.slice(0, 10) : (start.toISOString?.()?.slice(0, 10) || String(start).slice(0, 10))) : 'DATE 1';
    const endStr = end != null ? (typeof end === 'string' ? end.slice(0, 10) : (end.toISOString?.()?.slice(0, 10) || String(end).slice(0, 10))) : 'DATE 2';
    return {
      autosize: true,
      title: { text: "CAC, CAC Trend & Advertising Spend Between (" + startStr + " - " + endStr + ")", font: { family: "Reckless Neue Trial, Arial, sans-serif", size: 20, color: "#333333" } },
      font: { family: "Reckless Neue Trial, Arial, sans-serif", color: "#333333" },
      plot_bgcolor: "#ffffff",
      paper_bgcolor: "#ffffff",
      hovermode: "x unified",
      showlegend: true,
      legend: { x: 0, y: 1.1, bgcolor: "rgba(255, 255, 255, 0.8)", orientation: "h", font: { family: "Reckless Neue Trial, Arial, sans-serif" } },
      margin: { t: 100, r: 60, b: 60, l: 80, pad: 10 },
      xaxis: { title: { text: "Month", font: { family: "Reckless Neue Trial, Arial, sans-serif" } }, tickformat: "%b %Y", showgrid: true, gridcolor: "#e0e0e0", zeroline: false },
      yaxis: { title: { text: "Ad spend ($)", font: { family: "Reckless Neue Trial, Arial, sans-serif", color: "#2196F3" } }, tickfont: { family: "Reckless Neue Trial, Arial, sans-serif", color: "#2196F3" }, tickprefix: "$", separatethousands: true, showgrid: true, gridcolor: "#e0e0e0", zeroline: false },
      yaxis2: { overlaying: "y", side: "right", showgrid: false, zeroline: false, showticklabels: false, ticks: "", showline: false, title: { text: "" } }
    };
  })()
}}
```

### 2f. New sales only (with trend line)

Use this when you want **only** the New sales line and its line of best fit. No Ad spend bars, no CAC, no CAC trend. Same data source: `monthlyCacQuery`.

**Data** – paste into the Chart's **Data** field. Replace `monthlyCacQuery` with your query name if different.

```javascript
{{ (() => {
  const raw = monthlyCacQuery?.data;
  const isColumnar = raw && typeof raw === 'object' && !Array.isArray(raw) && (Array.isArray(raw.month) || Array.isArray(raw.MONTH));
  let month, newSaleCount;
  if (isColumnar) {
    const m = raw.month || raw.MONTH || [];
    const n = raw.new_sale_count || raw.NEW_SALE_COUNT || [];
    const len = Math.min(m.length, n.length);
    const toDate = (v) => (v == null ? null : (typeof v === 'string' ? v : (v.toISOString && v.toISOString().slice(0, 10)) || String(v).slice(0, 10)));
    month = Array.from({ length: len }, (_, i) => toDate(m[i]) ?? m[i]);
    newSaleCount = Array.from({ length: len }, (_, i) => Number(n[i]) ?? 0);
  } else {
    const data = Array.isArray(raw) ? raw : [];
    const toDate = (v) => (v == null ? null : (typeof v === 'string' ? v : v.toISOString?.()?.slice(0, 10) || String(v).slice(0, 10)));
    month = data.map(r => toDate(r.month ?? r.MONTH) ?? r.month ?? r.MONTH);
    newSaleCount = data.map(r => Number(r.new_sale_count ?? r.NEW_SALE_COUNT ?? 0) ?? 0);
  }
  const n = (month && month.length) || 0;
  if (n === 0) return [{ x: [new Date().toISOString().slice(0, 10)], y: [0], name: "New sales", type: "scatter", yaxis: "y", hoverinfo: "x+y+name" }];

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
  const xNum = Array.from({ length: n }, (_, i) => i);
  const newSaleCountNonNegative = newSaleCount.map(v => Math.max(0, Number(v) || 0));
  const { slope: m1, intercept: b1 } = linearRegression(xNum, newSaleCountNonNegative);
  const newClientsTrendY = xNum.map(i => Math.max(0, m1 * i + b1));

  return [
    { x: month, y: newSaleCountNonNegative, name: "New sales", type: "scatter", yaxis: "y", hoverinfo: "x+y+name" },
    { x: month, y: newClientsTrendY, name: "New sales (trend)", type: "scatter", yaxis: "y", hoverinfo: "skip" }
  ];
})() }}
```

**Layout (New sales only)** – single y-axis "New sales". For a dynamic title with date range (same pattern as Graph 1), use the version below. Paste into the Chart's **Layout** field:

```javascript
{{
  (() => {
    const start = dateRangePicker1?.value?.start;
    const end = dateRangePicker1?.value?.end;
    const startStr = start != null ? (typeof start === 'string' ? start.slice(0, 10) : (start.toISOString?.()?.slice(0, 10) || String(start).slice(0, 10))) : 'DATE 1';
    const endStr = end != null ? (typeof end === 'string' ? end.slice(0, 10) : (end.toISOString?.()?.slice(0, 10) || String(end).slice(0, 10))) : 'DATE 2';
    return {
      autosize: true,
      title: { text: "New Sales, New Sale Trend & New Sale Cash Reconciled for " + startStr + " - " + endStr, font: { family: "Reckless Neue Trial, Arial, sans-serif", size: 20, color: "#333333" } },
      font: { family: "Reckless Neue Trial, Arial, sans-serif", color: "#333333" },
      plot_bgcolor: "#ffffff",
      paper_bgcolor: "#ffffff",
      hovermode: "x unified",
      margin: { t: 100, r: 60, b: 60, l: 80, pad: 10 },
      legend: { x: 0, y: 1.1, bgcolor: "rgba(255, 255, 255, 0.8)", orientation: "h", font: { family: "Reckless Neue Trial, Arial, sans-serif" } },
      xaxis: { title: { text: "Month", font: { family: "Reckless Neue Trial, Arial, sans-serif" } }, tickformat: "%b %Y", showgrid: true, gridcolor: "#e0e0e0", zeroline: false },
      yaxis: { title: { text: "New sales", font: { family: "Reckless Neue Trial, Arial, sans-serif", color: "#2196F3" } }, tickfont: { family: "Reckless Neue Trial, Arial, sans-serif", color: "#2196F3" }, showgrid: true, gridcolor: "#e0e0e0", zeroline: false, rangemode: "tozero" }
    };
  })()
}}
```

**Alternative (same structure as your combined chart layout, dynamic title only):** If your chart needs the same layout shape (e.g. with `yaxis2`/`yaxis3` present), use the copy-paste block in the chat below.

### 3. Chart Layout

Use the same styling as the rest of the doc; only the title and y-axis title are CAC-specific.

**Layout** (paste into the Chart’s Layout field; use **JSON** mode if your Chart has a layout editor):

```json
{
  "title": {
    "text": "CAC (Ad Spend / New Clients) by Month",
    "font": {
      "family": "Reckless Neue Trial, Arial, sans-serif",
      "size": 20,
      "color": "#333333"
    }
  },
  "font": {
    "family": "Reckless Neue Trial, Arial, sans-serif"
  },
  "xaxis": {
    "title": "Month",
    "type": "date",
    "showgrid": true,
    "gridcolor": "#e0e0e0"
  },
  "yaxis": {
    "title": "CAC ($)",
    "titlefont": {
      "color": "#2196F3",
      "family": "Reckless Neue Trial, Arial, sans-serif"
    },
    "tickfont": {
      "color": "#2196F3",
      "family": "Reckless Neue Trial, Arial, sans-serif"
    },
    "showgrid": true,
    "gridcolor": "#e0e0e0",
    "automargin": true
  },
  "hovermode": "x unified",
  "showlegend": true,
  "legend": {
    "x": 0,
    "y": 1.1,
    "bgcolor": "rgba(255, 255, 255, 0.8)",
    "orientation": "h",
    "font": {
      "family": "Reckless Neue Trial, Arial, sans-serif"
    }
  },
  "plot_bgcolor": "#ffffff",
  "paper_bgcolor": "#ffffff",
  "autosize": true,
  "margin": {
    "t": 100,
    "r": 100,
    "b": 60,
    "l": 80,
    "pad": 10
  }
}
```

For a dynamic title (e.g. including the selected date range), replace the title `text` with a Retool expression, e.g.:

```json
"text": "{{ 'CAC by Month' + (dateRangePicker1.value.start && dateRangePicker1.value.end ? ' (' + dateRangePicker1.value.start + ' – ' + dateRangePicker1.value.end + ')' : '') }}"
```

(Adjust date formatting to your preference.)

### Checklist

- Add a **Chart** component; set type to **Line** (or custom Plotly).
- Create the **monthly CAC SQL query** and trigger it from `dateRangePicker1` (and `gymLocationFilter` if used).
- Bind **Data** to the trace array above (query name correct).
- Bind **Layout** to the JSON above (or merge with existing layout).
- Ensure the query runs before the chart renders (e.g. chart’s “Trigger” or app load).

---

## Monthly average active clients + FTE per client line chart

Uses [monthly_fte_query.sql](../monthly_fte_query.sql) or [avg_ac_month_query.sql](../avg_ac_month_query.sql): one row per month with `month`, `avg_active_clients`, and optionally `monthly_fte`, `fte_per_client`. Retool query name: **monthly_fte** or **avg_ac_monthly**. Two lines: avg active clients (left y-axis) and FTE per client (right y-axis). If your query only returns `month` and `avg_active_clients`, the FTE line will be empty.

### Data (two traces, minimal)

Same `formatDataAsArray` and `toDate` pattern. First trace: x = month, y = avg_active_clients. Second trace: same x, y = fte_per_client, yaxis: "y2". Supports lowercase or uppercase column names.

```javascript
{{ (() => {
  const formatDataAsArray = (raw) => {
    if (Array.isArray(raw)) return raw;
    if (raw && typeof raw === 'object') return Object.values(raw);
    return [];
  };

  const rawData = avg_ac_monthly?.data;
  const data = rawData ? formatDataAsArray(rawData) : [];

  const toDate = (v) => {
    if (v == null) return null;
    if (typeof v === 'string') return v;
    if (v.toISOString) return v.toISOString().slice(0, 10);
    return String(v).slice(0, 10);
  };

  const x = data.map((r) => {
    const rawValue = r.month ?? r.MONTH;
    return toDate(rawValue) || rawValue;
  });

  const y1 = data.map((r) => r.avg_active_clients ?? r.AVG_ACTIVE_CLIENTS ?? null);
  const y2 = data.map((r) => r.fte_per_client ?? r.FTE_PER_CLIENT ?? null);

  if (x.length === 0) {
    x.push(new Date().toISOString().slice(0, 10));
    y1.push(0);
    y2.push(0);
  }

  return [
    { x, y: y1, name: "Avg active clients", type: "scatter" },
    { x, y: y2, name: "FTE per client", type: "scatter", yaxis: "y2" }
  ];
})() }}
```

### Data with line of best fit for active clients (Graph 2)

Use this **Data** when you want the same two lines (Avg active clients, FTE per client) **plus a trend line** for avg active clients. This is **Graph 2** in the split-chart setup. Layout stays the same as above (dual y-axis). Uses query **avg_ac_monthly**.

Paste into the Chart's **Data** field. Replace `avg_ac_monthly` with your query name if different.

```javascript
{{ (() => {
  const formatDataAsArray = (raw) => {
    if (Array.isArray(raw)) return raw;
    if (raw && typeof raw === 'object') return Object.values(raw);
    return [];
  };

  const rawData = avg_ac_monthly?.data;
  const data = rawData ? formatDataAsArray(rawData) : [];

  const toDate = (v) => {
    if (v == null) return null;
    if (typeof v === 'string') return v;
    if (v.toISOString) return v.toISOString().slice(0, 10);
    return String(v).slice(0, 10);
  };

  const x = data.map((r) => {
    const rawValue = r.month ?? r.MONTH;
    return toDate(rawValue) || rawValue;
  });

  const y1 = data.map((r) => r.avg_active_clients ?? r.AVG_ACTIVE_CLIENTS ?? null);
  const y2 = data.map((r) => r.fte_per_client ?? r.FTE_PER_CLIENT ?? null);

  if (x.length === 0) {
    x.push(new Date().toISOString().slice(0, 10));
    y1.push(0);
    y2.push(0);
  }

  function linearRegression(xNum, yArr) {
    const points = xNum.map((xi, i) => ({ x: xi, y: yArr[i] })).filter(p => p.y != null && Number.isFinite(p.y));
    const len = points.length;
    if (len < 2) { const meanY = len === 1 ? points[0].y : 0; return { slope: 0, intercept: meanY }; }
    let sumX = 0, sumY = 0, sumXY = 0, sumXX = 0;
    for (const p of points) { sumX += p.x; sumY += p.y; sumXY += p.x * p.y; sumXX += p.x * p.x; }
    const denom = len * sumXX - sumX * sumX;
    const slope = Math.abs(denom) < 1e-10 ? 0 : (len * sumXY - sumX * sumY) / denom;
    const intercept = (sumY - slope * sumX) / len;
    return { slope, intercept };
  }
  const xNum = Array.from({ length: x.length }, (_, i) => i);
  const { slope: m1, intercept: b1 } = linearRegression(xNum, y1);
  const activeClientsTrendY = xNum.map(i => m1 * i + b1);

  return [
    { x, y: y1, name: "Avg active clients", type: "scatter", yaxis: "y" },
    { x, y: y2, name: "FTE per client", type: "scatter", yaxis: "y2" },
    { x, y: activeClientsTrendY, name: "Active clients (trend)", type: "scatter", yaxis: "y", hoverinfo: "skip" }
  ];
})() }}
```

Use the same **Layout** as in "Layout (with second y-axis)" below (dual y-axis; no change needed for the trend line).

### Layout (with second y-axis)

Left y-axis: Avg active clients. Right y-axis: FTE per client. Same fonts and grid as above.

```json
{
  "title": {
    "text": "Average active clients and FTE per client by month",
    "font": {
      "family": "Reckless Neue Trial, Arial, sans-serif",
      "size": 20,
      "color": "#333333"
    }
  },
  "font": {
    "family": "Reckless Neue Trial, Arial, sans-serif"
  },
  "xaxis": {
    "title": "Month",
    "type": "date",
    "showgrid": true,
    "gridcolor": "#e0e0e0"
  },
  "yaxis": {
    "title": "Avg active clients",
    "titlefont": {
      "color": "#2196F3",
      "family": "Reckless Neue Trial, Arial, sans-serif"
    },
    "tickfont": {
      "color": "#2196F3",
      "family": "Reckless Neue Trial, Arial, sans-serif"
    },
    "showgrid": true,
    "gridcolor": "#e0e0e0",
    "automargin": true
  },
  "yaxis2": {
    "title": "FTE per client",
    "titlefont": {
      "color": "#FF6B6B",
      "family": "Reckless Neue Trial, Arial, sans-serif"
    },
    "tickfont": {
      "color": "#FF6B6B",
      "family": "Reckless Neue Trial, Arial, sans-serif"
    },
    "overlaying": "y",
    "side": "right",
    "showgrid": false,
    "automargin": true
  },
  "hovermode": "x unified",
  "showlegend": true,
  "legend": {
    "x": 0,
    "y": 1.1,
    "bgcolor": "rgba(255, 255, 255, 0.8)",
    "orientation": "h",
    "font": {
      "family": "Reckless Neue Trial, Arial, sans-serif"
    }
  },
  "plot_bgcolor": "#ffffff",
  "paper_bgcolor": "#ffffff",
  "autosize": true,
  "margin": {
    "t": 100,
    "r": 100,
    "b": 60,
    "l": 80,
    "pad": 10
  }
}
```
