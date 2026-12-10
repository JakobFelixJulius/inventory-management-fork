// Pure helpers for building restocking recommendations from demand forecasts.

// Lower number = higher priority. Growing demand is restocked first.
const TREND_PRIORITY = { increasing: 0, stable: 1, decreasing: 2 }

// Round to cents to avoid floating point drift when summing money.
const toCents = (n) => Math.round(n * 100) / 100

const shortfallOf = (f) => Math.max(f.forecasted_demand - f.current_demand, 0)

// Total cost of covering every shortfall in full (used as the budget slider max).
export function totalShortfallCost(forecasts) {
  return toCents(forecasts.reduce((sum, f) => sum + shortfallOf(f) * f.unit_cost, 0))
}

/**
 * Greedy recommendation within a budget.
 * Ranking: trend priority (increasing, stable, decreasing), then shortfall cost
 * (shortfall * unit_cost) descending. Items are included in full while they fit;
 * the first item that does not fit is included partially (floor(remaining / unit_cost)
 * units, if > 0) and allocation stops there.
 */
export function recommend(forecasts, budget) {
  const candidates = forecasts
    .map((f) => ({ f, shortfall: shortfallOf(f) }))
    .filter((c) => c.shortfall > 0)
    .sort((a, b) => {
      const pa = TREND_PRIORITY[a.f.trend] ?? 3
      const pb = TREND_PRIORITY[b.f.trend] ?? 3
      if (pa !== pb) return pa - pb
      return b.shortfall * b.f.unit_cost - a.shortfall * a.f.unit_cost
    })

  const items = []
  let remaining = toCents(Math.max(budget, 0))
  let allocated = 0

  for (const { f, shortfall } of candidates) {
    const fullCost = toCents(shortfall * f.unit_cost)
    let quantity = shortfall
    let partial = false

    if (fullCost > remaining) {
      quantity = f.unit_cost > 0 ? Math.floor(remaining / f.unit_cost) : 0
      partial = true
    }

    if (quantity > 0) {
      const lineTotal = toCents(quantity * f.unit_cost)
      items.push({
        sku: f.item_sku,
        name: f.item_name,
        trend: f.trend,
        shortfall,
        quantity,
        unit_cost: f.unit_cost,
        line_total: lineTotal,
        lead_time_days: f.lead_time_days,
        partial
      })
      allocated = toCents(allocated + lineTotal)
      remaining = toCents(remaining - lineTotal)
    }

    // The first item that did not fit ends allocation, whether or not a partial fit was possible.
    if (partial) break
  }

  return { items, allocated, remaining }
}
