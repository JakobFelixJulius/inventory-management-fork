<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="isOpen && backlogItem" class="modal-overlay" @click="close">
        <div class="modal-container" @click.stop>
          <div class="modal-header">
            <h3 class="modal-title">
              {{ mode === 'view' ? t('purchaseOrder.viewTitle') : t('purchaseOrder.createTitle') }}
            </h3>
            <button class="close-button" @click="close">
              <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
                <path d="M15 5L5 15M5 5L15 15" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
              </svg>
            </button>
          </div>

          <div class="modal-body">
            <div class="info-grid summary">
              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.orderId') }}</div>
                <div class="info-value mono">{{ backlogItem.order_id }}</div>
              </div>
              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.sku') }}</div>
                <div class="info-value mono">{{ backlogItem.item_sku }}</div>
              </div>
              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.itemName') }}</div>
                <div class="info-value">{{ translateProductName(backlogItem.item_name) }}</div>
              </div>
              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.shortage') }}</div>
                <div class="info-value danger">{{ shortage }} {{ t('purchaseOrder.units') }}</div>
              </div>
            </div>

            <!-- View mode -->
            <template v-if="mode === 'view'">
              <div v-if="loadingPO" class="state-message">{{ t('purchaseOrder.loading') }}</div>
              <div v-else-if="errorMessage" class="error-message">{{ errorMessage }}</div>
              <div v-else-if="purchaseOrder" class="info-grid">
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.poId') }}</div>
                  <div class="info-value mono">{{ purchaseOrder.id }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.supplierName') }}</div>
                  <div class="info-value">{{ purchaseOrder.supplier_name }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.quantity') }}</div>
                  <div class="info-value">{{ purchaseOrder.quantity }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.unitCost') }}</div>
                  <div class="info-value">{{ money(purchaseOrder.unit_cost) }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.totalCost') }}</div>
                  <div class="info-value">{{ money(purchaseOrder.quantity * purchaseOrder.unit_cost) }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.expectedDelivery') }}</div>
                  <div class="info-value">{{ formatDate(purchaseOrder.expected_delivery_date) }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.status') }}</div>
                  <div class="info-value">
                    <span class="badge pending">{{ translateStatus(purchaseOrder.status) }}</span>
                  </div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.createdDate') }}</div>
                  <div class="info-value">{{ formatDate(purchaseOrder.created_date) }}</div>
                </div>
                <div v-if="purchaseOrder.notes" class="info-item full">
                  <div class="info-label">{{ t('purchaseOrder.notes') }}</div>
                  <div class="info-value notes">{{ purchaseOrder.notes }}</div>
                </div>
              </div>
            </template>

            <!-- Create mode -->
            <form v-else id="po-form" class="po-form" @submit.prevent="submit">
              <div class="form-field full">
                <label for="po-supplier">{{ t('purchaseOrder.supplierName') }}</label>
                <input id="po-supplier" v-model="form.supplierName" type="text" required />
              </div>
              <div class="form-field">
                <label for="po-quantity">{{ t('purchaseOrder.quantity') }}</label>
                <input id="po-quantity" v-model="form.quantity" type="number" min="1" step="1" required />
                <span v-if="form.quantity !== '' && !quantityValid" class="field-error">
                  {{ t('purchaseOrder.invalidQuantity') }}
                </span>
              </div>
              <div class="form-field">
                <label for="po-unit-cost">{{ t('purchaseOrder.unitCost') }}</label>
                <input id="po-unit-cost" v-model="form.unitCost" type="number" min="0" step="0.01" required />
                <span v-if="form.unitCost !== '' && !unitCostValid" class="field-error">
                  {{ t('purchaseOrder.invalidUnitCost') }}
                </span>
              </div>
              <div class="form-field">
                <label for="po-date">{{ t('purchaseOrder.expectedDelivery') }}</label>
                <input id="po-date" v-model="form.expectedDeliveryDate" type="date" required />
              </div>
              <div class="form-field">
                <div class="label">{{ t('purchaseOrder.totalCost') }}</div>
                <div class="total-value">{{ money(totalCost) }}</div>
              </div>
              <div class="form-field full">
                <label for="po-notes">{{ t('purchaseOrder.notes') }}</label>
                <textarea id="po-notes" v-model="form.notes" rows="3" :placeholder="t('purchaseOrder.notesPlaceholder')"></textarea>
              </div>
              <div v-if="errorMessage" class="error-message full">{{ errorMessage }}</div>
            </form>
          </div>

          <div class="modal-footer">
            <button type="button" class="btn-secondary" @click="close">
              {{ mode === 'view' ? t('purchaseOrder.close') : t('purchaseOrder.cancel') }}
            </button>
            <button
              v-if="mode !== 'view'"
              type="submit"
              form="po-form"
              class="btn-primary"
              :disabled="submitting || !formValid"
            >
              {{ submitting ? t('purchaseOrder.submitting') : t('purchaseOrder.submit') }}
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script>
import { ref, reactive, computed, watch } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrencyWithDecimals } from '../utils/currency'

// Local-time YYYY-MM-DD (toISOString would shift the day for non-UTC users)
const toDateInputValue = (date) => {
  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

const defaultDeliveryDate = () => {
  const d = new Date()
  d.setDate(d.getDate() + 14)
  return toDateInputValue(d)
}

export default {
  name: 'PurchaseOrderModal',
  props: {
    isOpen: { type: Boolean, default: false },
    backlogItem: { type: Object, default: null },
    mode: { type: String, default: 'create', validator: (v) => ['create', 'view'].includes(v) }
  },
  emits: ['close', 'po-created'],
  setup(props, { emit }) {
    const { t, currentCurrency, translateProductName } = useI18n()

    const form = reactive({
      supplierName: '',
      quantity: '',
      unitCost: '',
      expectedDeliveryDate: '',
      notes: ''
    })
    const purchaseOrder = ref(null)
    const loadingPO = ref(false)
    const submitting = ref(false)
    const errorMessage = ref('')
    // Guards against a slow response from a previous open overwriting the current one
    let requestToken = 0

    const shortage = computed(() => {
      if (!props.backlogItem) return 0
      return props.backlogItem.quantity_needed - props.backlogItem.quantity_available
    })

    const quantityNum = computed(() => Number(form.quantity))
    const unitCostNum = computed(() => Number(form.unitCost))
    const quantityValid = computed(() => form.quantity !== '' && Number.isInteger(quantityNum.value) && quantityNum.value > 0)
    const unitCostValid = computed(() => form.unitCost !== '' && Number.isFinite(unitCostNum.value) && unitCostNum.value >= 0)
    const dateValid = computed(() => /^\d{4}-\d{2}-\d{2}$/.test(form.expectedDeliveryDate) &&
      !isNaN(new Date(form.expectedDeliveryDate).getTime()))
    const formValid = computed(() =>
      form.supplierName.trim() !== '' && quantityValid.value && unitCostValid.value && dateValid.value
    )
    const totalCost = computed(() =>
      quantityValid.value && unitCostValid.value ? quantityNum.value * unitCostNum.value : 0
    )

    const money = (amount) => formatCurrencyWithDecimals(Number(amount) || 0, currentCurrency.value, 2)

    // Dates arrive as YYYY-MM-DD or ISO datetime; show them in the active language
    const formatDate = (value) => {
      if (!value) return '-'
      const date = new Date(value)
      if (isNaN(date.getTime())) return '-'
      return date.toLocaleDateString(currentCurrency.value === 'JPY' ? 'ja-JP' : 'en-US', {
        year: 'numeric', month: 'short', day: 'numeric'
      })
    }

    const translateStatus = (status) => {
      const key = `purchaseOrder.statusValues.${status}`
      const translated = t(key)
      return translated === key ? status : translated
    }

    // FastAPI 422 returns detail as an array of {msg, loc}; other errors return a string
    const extractError = (err, fallbackKey) => {
      const detail = err.response?.data?.detail
      if (typeof detail === 'string' && detail) return detail
      if (Array.isArray(detail) && detail.length) {
        return detail
          .map((d) => (typeof d === 'string' ? d : d?.msg))
          .filter(Boolean)
          .join('; ') || t(fallbackKey)
      }
      return t(fallbackKey)
    }

    const loadPO = async (token) => {
      loadingPO.value = true
      try {
        const po = await api.getPurchaseOrderByBacklogItem(props.backlogItem.id)
        if (token !== requestToken) return
        purchaseOrder.value = po
      } catch (err) {
        if (token !== requestToken) return
        console.error(err)
        errorMessage.value = extractError(err, 'purchaseOrder.loadError')
      } finally {
        if (token === requestToken) loadingPO.value = false
      }
    }

    // Pre-fill unit cost from the demand forecast for this SKU; silently skip on failure
    const prefillUnitCost = async (token) => {
      try {
        const forecasts = await api.getDemandForecasts()
        if (token !== requestToken) return
        const match = (Array.isArray(forecasts) ? forecasts : []).find(
          (f) => f.item_sku === props.backlogItem.item_sku
        )
        // Don't clobber a value the user already typed while the request was in flight
        if (match && form.unitCost === '' && Number.isFinite(Number(match.unit_cost))) {
          form.unitCost = String(match.unit_cost)
        }
      } catch (err) {
        console.error(err)
      }
    }

    const reset = () => {
      requestToken++
      const token = requestToken
      purchaseOrder.value = null
      errorMessage.value = ''
      loadingPO.value = false
      submitting.value = false
      form.supplierName = ''
      form.quantity = props.backlogItem ? String(Math.max(shortage.value, 1)) : ''
      form.unitCost = ''
      form.expectedDeliveryDate = defaultDeliveryDate()
      form.notes = ''
      if (!props.backlogItem) return
      if (props.mode === 'view') loadPO(token)
      else prefillUnitCost(token)
    }

    watch(
      () => [props.isOpen, props.backlogItem?.id, props.mode],
      ([open]) => {
        if (open) reset()
      },
      { immediate: true }
    )

    const submit = async () => {
      if (!formValid.value || submitting.value) return
      const token = requestToken
      submitting.value = true
      errorMessage.value = ''
      try {
        const notes = form.notes.trim()
        const po = await api.createPurchaseOrder({
          backlog_item_id: props.backlogItem.id,
          supplier_name: form.supplierName.trim(),
          quantity: quantityNum.value,
          unit_cost: unitCostNum.value,
          expected_delivery_date: form.expectedDeliveryDate,
          notes: notes || null
        })
        emit('po-created', po)
      } catch (err) {
        console.error(err)
        if (token === requestToken) errorMessage.value = extractError(err, 'purchaseOrder.createError')
      } finally {
        if (token === requestToken) submitting.value = false
      }
    }

    const close = () => emit('close')

    return {
      t,
      translateProductName,
      form,
      purchaseOrder,
      loadingPO,
      submitting,
      errorMessage,
      shortage,
      quantityValid,
      unitCostValid,
      formValid,
      totalCost,
      money,
      formatDate,
      translateStatus,
      submit,
      close
    }
  }
}
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 2000;
  padding: 1rem;
}

.modal-container {
  background: white;
  border-radius: 12px;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.15);
  max-width: 640px;
  width: 100%;
  max-height: 90vh;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.5rem;
  border-bottom: 1px solid #e2e8f0;
}

.modal-title {
  font-size: 1.25rem;
  font-weight: 700;
  color: #0f172a;
  letter-spacing: -0.025em;
}

.close-button {
  background: none;
  border: none;
  color: #64748b;
  cursor: pointer;
  padding: 0.5rem;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  transition: all 0.15s ease;
}

.close-button:hover {
  background: #f1f5f9;
  color: #0f172a;
}

.modal-body {
  flex: 1;
  overflow-y: auto;
  padding: 1.5rem 2rem;
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 1.25rem;
}

.info-grid.summary {
  padding: 1rem 1.25rem;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  margin-bottom: 1.5rem;
}

.info-item {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
  min-width: 0;
}

.info-item.full {
  grid-column: 1 / -1;
}

.info-label,
.form-field label,
.form-field .label {
  font-size: 0.813rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #64748b;
}

.info-value {
  font-size: 0.938rem;
  color: #0f172a;
  font-weight: 500;
  overflow-wrap: anywhere;
}

.info-value.mono {
  font-family: 'Monaco', 'Courier New', monospace;
  color: #2563eb;
}

.info-value.danger {
  color: #dc2626;
  font-weight: 700;
}

.info-value.notes {
  white-space: pre-wrap;
  font-weight: 400;
}

.badge.pending {
  display: inline-block;
  padding: 0.25rem 0.625rem;
  border-radius: 6px;
  font-size: 0.813rem;
  font-weight: 600;
  background: #fef3c7;
  color: #92400e;
}

.po-form {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 1.25rem;
}

.form-field {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
  min-width: 0;
}

.full {
  grid-column: 1 / -1;
}

.form-field input,
.form-field textarea {
  padding: 0.625rem 0.75rem;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  font-size: 0.938rem;
  font-family: inherit;
  color: #0f172a;
  background: white;
  width: 100%;
  box-sizing: border-box;
}

.form-field textarea {
  resize: vertical;
}

.form-field input:focus,
.form-field textarea:focus {
  outline: none;
  border-color: #3b82f6;
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.15);
}

.total-value {
  font-size: 1.25rem;
  font-weight: 700;
  color: #0f172a;
  padding: 0.375rem 0;
}

.field-error {
  font-size: 0.75rem;
  color: #dc2626;
}

.error-message {
  padding: 0.75rem 1rem;
  background: #fef2f2;
  border: 1px solid #fecaca;
  border-radius: 8px;
  color: #991b1b;
  font-size: 0.875rem;
}

.state-message {
  padding: 1.5rem;
  text-align: center;
  color: #64748b;
}

.modal-footer {
  padding: 1.5rem;
  border-top: 1px solid #e2e8f0;
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
}

.btn-secondary,
.btn-primary {
  padding: 0.625rem 1.25rem;
  border-radius: 8px;
  font-weight: 500;
  font-size: 0.875rem;
  cursor: pointer;
  transition: all 0.15s ease;
  font-family: inherit;
}

.btn-secondary {
  background: #f1f5f9;
  border: 1px solid #e2e8f0;
  color: #334155;
}

.btn-secondary:hover {
  background: #e2e8f0;
  border-color: #cbd5e1;
}

.btn-primary {
  background: #0f172a;
  border: 1px solid #0f172a;
  color: white;
}

.btn-primary:hover:not(:disabled) {
  background: #1e293b;
}

.btn-primary:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* Modal transition animations */
.modal-enter-active,
.modal-leave-active {
  transition: opacity 0.2s ease;
}

.modal-enter-from,
.modal-leave-to {
  opacity: 0;
}

.modal-enter-active .modal-container,
.modal-leave-active .modal-container {
  transform-origin: center;
  transition: transform 0.2s ease;
}

.modal-enter-from .modal-container,
.modal-leave-to .modal-container {
  transform: scale(0.95);
}
</style>
