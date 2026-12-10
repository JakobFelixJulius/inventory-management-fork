<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div class="card budget-card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.budgetControl') }}</h3>
        </div>
        <div class="budget-controls">
          <input
            v-model.number="budget"
            type="range"
            min="0"
            :max="maxBudget"
            step="50"
            class="budget-slider"
            :aria-label="t('restocking.budget')"
          />
          <div class="budget-number">
            <!-- Budgets and prices are stored in USD, so the input is always in dollars -->
            <span>$</span>
            <input
              type="number"
              min="0"
              :max="maxBudget"
              step="50"
              :value="budget"
              @input="onBudgetInput"
              :aria-label="t('restocking.budget')"
            />
          </div>
        </div>
      </div>

      <div class="stats-grid restock-stats">
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.budget') }}</div>
          <div class="stat-value">{{ money(budget, 0) }}</div>
        </div>
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.allocated') }}</div>
          <div class="stat-value">{{ money(result.allocated) }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.remaining') }}</div>
          <div class="stat-value">{{ money(result.remaining) }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('restocking.itemsRecommended') }}</div>
          <div class="stat-value">{{ result.items.length }}</div>
        </div>
      </div>

      <div class="card">
        <div class="card-header recs-header">
          <h3 class="card-title">{{ t('restocking.recommendations') }}</h3>
          <button
            class="place-order-btn"
            type="button"
            :disabled="result.items.length === 0 || submitting || placedOrder !== null"
            @click="placeOrder"
          >
            {{ submitting ? t('restocking.placingOrder') : t('restocking.placeOrder') }}
          </button>
        </div>

        <div v-if="submitError" class="error">{{ submitError }}</div>
        <div v-if="placedOrder" class="success-message">
          {{ t('restocking.orderPlaced', { orderNumber: placedOrder.order_number }) }}
          <router-link to="/orders">{{ t('restocking.viewOrders') }}</router-link>
        </div>

        <div v-if="result.items.length === 0" class="empty-state">
          {{ t('restocking.noRecommendations') }}
        </div>
        <div v-else class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.item') }}</th>
                <th>{{ t('restocking.table.trend') }}</th>
                <th>{{ t('restocking.table.shortfall') }}</th>
                <th>{{ t('restocking.table.quantity') }}</th>
                <th>{{ t('restocking.table.unitCost') }}</th>
                <th>{{ t('restocking.table.lineTotal') }}</th>
                <th>{{ t('restocking.table.leadTime') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in result.items" :key="item.sku">
                <td><strong>{{ item.sku }}</strong></td>
                <td>{{ translateProductName(item.name) }}</td>
                <td>
                  <span :class="['badge', item.trend]">{{ t(`trends.${item.trend}`) }}</span>
                </td>
                <td>{{ item.shortfall.toLocaleString('en-US') }}</td>
                <td>
                  <strong>{{ item.quantity.toLocaleString('en-US') }}</strong>
                  <span v-if="item.partial" class="badge warning partial-badge">{{ t('restocking.partial') }}</span>
                </td>
                <td>{{ money(item.unit_cost) }}</td>
                <td><strong>{{ money(item.line_total) }}</strong></td>
                <td>{{ t('restocking.days', { count: item.lead_time_days }) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { recommend, totalShortfallCost } from '../composables/useRestockRecommendations'
import { formatCurrencyWithDecimals } from '../utils/currency'

const { t, currentCurrency, translateProductName } = useI18n()
// Format with a fixed locale so separators don't follow the browser's language
// (de-DE showed "$2.143,8"), and convert to yen when the UI is in Japanese.
const money = (amount, decimals = 2) => formatCurrencyWithDecimals(amount, currentCurrency.value, decimals)

const loading = ref(true)
const error = ref(null)
const forecasts = ref([])
const budget = ref(0)
const submitting = ref(false)
const submitError = ref(null)
const placedOrder = ref(null)

// Slider max: total shortfall cost rounded up to the next 50 (the slider step).
const maxBudget = computed(() => Math.ceil(totalShortfallCost(forecasts.value) / 50) * 50)

// Clamp the typed value into [0, maxBudget]; empty/invalid input becomes 0.
const onBudgetInput = (event) => {
  const value = Number(event.target.value)
  const clamped = Number.isFinite(value) ? Math.min(Math.max(value, 0), maxBudget.value) : 0
  budget.value = clamped
  // Re-sync the DOM only when clamping changed what the user typed.
  if (clamped !== value) event.target.value = clamped
}

const result = computed(() => recommend(forecasts.value, budget.value))

// The button stays disabled after a successful order so a second click cannot
// submit the same items twice. Changing the budget clears the confirmation and
// re-enables it for a new order.
watch(budget, () => {
  placedOrder.value = null
})

const loadForecasts = async () => {
  try {
    loading.value = true
    forecasts.value = await api.getDemandForecasts()
    // Default to roughly half the max, aligned to the slider step.
    budget.value = Math.round(maxBudget.value / 2 / 50) * 50
  } catch (err) {
    error.value = t('restocking.loadError') + err.message
  } finally {
    loading.value = false
  }
}

const placeOrder = async () => {
  if (result.value.items.length === 0 || submitting.value) return
  submitting.value = true
  submitError.value = null
  placedOrder.value = null
  try {
    placedOrder.value = await api.createRestockingOrder({
      budget: budget.value,
      items: result.value.items.map(i => ({
        sku: i.sku,
        name: i.name,
        quantity: i.quantity,
        unit_cost: i.unit_cost
      }))
    })
  } catch (err) {
    submitError.value = err.response?.data?.detail || t('restocking.submitError')
  } finally {
    submitting.value = false
  }
}

onMounted(loadForecasts)
</script>

<style scoped>
.budget-card {
  margin-bottom: 1.5rem;
}

.budget-controls {
  display: flex;
  align-items: center;
  gap: 1.5rem;
  padding: 0 1.5rem 1.5rem;
}

.budget-slider {
  flex: 1;
  accent-color: #0f172a;
}

.budget-number {
  display: flex;
  align-items: center;
  gap: 0.375rem;
  color: #64748b;
}

.budget-number input {
  width: 110px;
  padding: 0.5rem 0.75rem;
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  color: #0f172a;
  font-size: 0.938rem;
}

.recs-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.place-order-btn {
  background: #0f172a;
  color: white;
  border: none;
  border-radius: 6px;
  padding: 0.5rem 1.25rem;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
}

.place-order-btn:hover:not(:disabled) {
  background: #1e293b;
}

.place-order-btn:disabled {
  background: #cbd5e1;
  cursor: not-allowed;
}

.success-message {
  background: #f0fdf4;
  border: 1px solid #bbf7d0;
  color: #166534;
  padding: 1rem;
  border-radius: 8px;
  margin: 1rem 1.5rem;
  font-size: 0.938rem;
}

.success-message a {
  margin-left: 0.5rem;
  color: #2563eb;
  font-weight: 600;
}

.card > .error {
  margin: 1rem 1.5rem;
}

.empty-state {
  padding: 1.5rem;
  color: #64748b;
  font-size: 0.938rem;
}

.partial-badge {
  margin-left: 0.5rem;
}

/* Four cards: the global auto-fit grid splits them 3 + 1 at mid widths,
   so use 4 columns, then 2, then 1 */
.restock-stats {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

@media (max-width: 1100px) {
  .restock-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 600px) {
  .restock-stats {
    grid-template-columns: 1fr;
  }
}
</style>
