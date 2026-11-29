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

function ItemRegisterForm({ onSubmit, categoryOptions, isSubmitting }) {
  const [name, setName] = useState('')
  const [currentStock, setCurrentStock] = useState('1')
  const [alertThreshold, setAlertThreshold] = useState('1')
  const [purchaseCycle, setPurchaseCycle] = useState('')
  const [category, setCategory] = useState('')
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
    onSubmit(payload)
  }

  return (
    <form onSubmit={handleSubmit} noValidate>
      <div className="form-group">
        <label>
          消耗品の名前 <span className="required-mark" aria-hidden="true">*</span>
        </label>
        <input
          type="text"
          placeholder="例：食器用洗剤"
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
          現在の残量 (個/本) <span className="required-mark" aria-hidden="true">*</span>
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
          アラートの残量目安 <span className="required-mark" aria-hidden="true">*</span>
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
          placeholder="30"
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
          list="item-category-options"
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
        <datalist id="item-category-options">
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
        {isSubmitting ? '登録中...' : '登録を確定'}
      </button>
    </form>
  )
}

function ItemRegisterPanel({
  isOpen,
  onClose,
  onSubmit,
  categoryOptions = [],
  isSubmitting = false,
}) {
  return (
    <FloatingPanel
      title="消耗品新規登録"
      isOpen={isOpen}
      onClose={onClose}
      initialTop="15%"
      initialLeft="50%"
    >
      <ItemRegisterForm
        onSubmit={onSubmit}
        categoryOptions={categoryOptions}
        isSubmitting={isSubmitting}
      />
    </FloatingPanel>
  )
}

export default ItemRegisterPanel
