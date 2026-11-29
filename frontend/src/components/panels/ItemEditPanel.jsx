import { useState } from 'react'
import FloatingPanel from '../FloatingPanel'
import {
  CATEGORY_MAX_LENGTH,
  ITEM_NAME_MAX_LENGTH,
  ITEM_PURCHASE_CYCLE_MAX,
  ITEM_PURCHASE_CYCLE_MIN,
  ITEM_STOCK_MAX,
  ITEM_STOCK_MIN,
  validateItemForm,
} from '../../utils/validation'

function ItemEditForm({ item, onSubmit, categoryOptions, isSubmitting }) {
  const [name, setName] = useState(item.name ?? '')
  const [currentStock, setCurrentStock] = useState(
    item.current_stock != null ? String(item.current_stock) : '0'
  )
  const [alertThreshold, setAlertThreshold] = useState(
    item.alert_threshold != null ? String(item.alert_threshold) : '0'
  )
  const [purchaseCycle, setPurchaseCycle] = useState(
    item.purchase_cycle != null ? String(item.purchase_cycle) : ''
  )
  const [category, setCategory] = useState(item.category ?? '')
  const [errors, setErrors] = useState({})

  function clearError(field) {
    setErrors((prev) => {
      if (!prev[field]) return prev
      const next = { ...prev }
      delete next[field]
      return next
    })
  }

  function handleSubmit(e) {
    e.preventDefault()
    if (isSubmitting) return

    const { errors: validationErrors, payload } = validateItemForm({
      name,
      currentStock,
      alertThreshold,
      purchaseCycle,
      category,
    })

    if (!payload) {
      setErrors(validationErrors)
      return
    }

    setErrors({})
    onSubmit(item.item_id, payload)
  }

  return (
    <form onSubmit={handleSubmit} noValidate>
      <div className="form-group">
        <label>
          消耗品の名前 <span className="required-mark" aria-hidden="true">*</span>
        </label>
        <input
          type="text"
          maxLength={ITEM_NAME_MAX_LENGTH}
          required
          aria-invalid={Boolean(errors.name)}
          className={errors.name ? 'input-error' : undefined}
          value={name}
          onChange={(e) => {
            setName(e.target.value)
            clearError('name')
          }}
        />
        {errors.name ? (
          <p className="form-error" role="alert">
            {errors.name}
          </p>
        ) : null}
      </div>
      <div className="form-group">
        <label>
          現在の残量 <span className="required-mark" aria-hidden="true">*</span>
        </label>
        <input
          type="number"
          min={ITEM_STOCK_MIN}
          max={ITEM_STOCK_MAX}
          step={1}
          required
          aria-invalid={Boolean(errors.currentStock)}
          className={errors.currentStock ? 'input-error' : undefined}
          value={currentStock}
          onChange={(e) => {
            setCurrentStock(e.target.value)
            clearError('currentStock')
          }}
        />
        {errors.currentStock ? (
          <p className="form-error" role="alert">
            {errors.currentStock}
          </p>
        ) : null}
      </div>
      <div className="form-group">
        <label>
          アラート基準値 <span className="required-mark" aria-hidden="true">*</span>
        </label>
        <input
          type="number"
          min={ITEM_STOCK_MIN}
          max={ITEM_STOCK_MAX}
          step={1}
          required
          aria-invalid={Boolean(errors.alertThreshold)}
          className={errors.alertThreshold ? 'input-error' : undefined}
          value={alertThreshold}
          onChange={(e) => {
            setAlertThreshold(e.target.value)
            clearError('alertThreshold')
          }}
        />
        {errors.alertThreshold ? (
          <p className="form-error" role="alert">
            {errors.alertThreshold}
          </p>
        ) : null}
      </div>
      <div className="form-group">
        <label>購入サイクル (日)</label>
        <input
          type="number"
          min={ITEM_PURCHASE_CYCLE_MIN}
          max={ITEM_PURCHASE_CYCLE_MAX}
          step={1}
          aria-invalid={Boolean(errors.purchaseCycle)}
          className={errors.purchaseCycle ? 'input-error' : undefined}
          value={purchaseCycle}
          onChange={(e) => {
            setPurchaseCycle(e.target.value)
            clearError('purchaseCycle')
          }}
        />
        {errors.purchaseCycle ? (
          <p className="form-error" role="alert">
            {errors.purchaseCycle}
          </p>
        ) : null}
      </div>
      <div className="form-group">
        <label>カテゴリ</label>
        <input
          type="text"
          list="item-category-options-edit"
          placeholder="例：キッチン"
          maxLength={CATEGORY_MAX_LENGTH}
          aria-invalid={Boolean(errors.category)}
          className={errors.category ? 'input-error' : undefined}
          value={category}
          onChange={(e) => {
            setCategory(e.target.value)
            clearError('category')
          }}
        />
        <datalist id="item-category-options-edit">
          {categoryOptions.map((c) => (
            <option key={c} value={c} />
          ))}
        </datalist>
        {errors.category ? (
          <p className="form-error" role="alert">
            {errors.category}
          </p>
        ) : null}
      </div>
      <button type="submit" className="btn" disabled={isSubmitting}>
        {isSubmitting ? '保存中...' : '変更を保存'}
      </button>
    </form>
  )
}

function ItemEditPanel({
  isOpen,
  onClose,
  item,
  onSubmit,
  categoryOptions = [],
  isSubmitting = false,
}) {
  if (!item) return null

  return (
    <FloatingPanel
      title="消耗品情報の変更"
      isOpen={isOpen}
      onClose={onClose}
      initialTop="25%"
      initialLeft="40%"
    >
      <ItemEditForm
        key={item.item_id}
        item={item}
        onSubmit={onSubmit}
        categoryOptions={categoryOptions}
        isSubmitting={isSubmitting}
      />
    </FloatingPanel>
  )
}

export default ItemEditPanel
