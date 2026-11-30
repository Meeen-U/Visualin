import { useState } from 'react'
import FloatingPanel from '../FloatingPanel'
import { apiPost } from '../../api/client'
import {
    ITEM_RESTOCK_QUANTITY_MIN,
    ITEM_RESTOCK_QUANTITY_PRESETS,
    ITEM_STOCK_MAX,
    validateRestockQuantity,
} from '../../utils/validation'

function ItemDetailContent({ item, onEdit, onDelete, onConsume, onRestock, isBusy = false }) {
    const [restockQuantity, setRestockQuantity] = useState('1')
    const [restockError, setRestockError] = useState('')
    const [advice, setAdvice] = useState('')
    const [isPredicting, setIsPredicting] = useState(false)
    const [predictError, setPredictError] = useState('')

    const remainingCapacity = Math.max(0, ITEM_STOCK_MAX - item.current_stock)
    const isOutOfStock = item.current_stock <= 0
    const isAtStockLimit = remainingCapacity <= 0

    async function handleRestockSubmit(e) {
        e.preventDefault()
        if (isBusy || isAtStockLimit) return

        const { error, value } = validateRestockQuantity(restockQuantity, item.current_stock)
        if (error) {
            setRestockError(error)
            return
        }

        setRestockError('')
        const succeeded = await onRestock(item.item_id, value)
        if (succeeded) {
            setRestockQuantity('1')
            setPredictError('')
            setAdvice('')
        }
    }

    async function handleConsumeClick() {
        if (isBusy || isPredicting || isOutOfStock) return
        await onConsume(item.item_id)
        setPredictError('')
        setAdvice('')
    }

    async function handlePredict() {
        if (isPredicting || isBusy) return
        setIsPredicting(true)
        setPredictError('')
        setAdvice('')
        try {
            const result = await apiPost('/api/ai/predict', { item_id: item.item_id })
            const nextAdvice = typeof result?.advice === 'string' ? result.advice.trim() : ''
            if (!nextAdvice) {
                setPredictError('AIからの応答を正しく読み取れませんでした。もう一度お試しください。')
            } else {
                setAdvice(nextAdvice)
            }
        } catch (err) {
            setPredictError(err.message)
        } finally {
            setIsPredicting(false)
        }
    }

    return (
        <>
            <h3 className="panel-item-title">{item.name}</h3>
            <div className="card-tags">
                {item.is_alert ? <span className="tag tag-alert">ストック減少</span> : null}
                {item.category ? <span className="tag">{item.category}</span> : null}
            </div>
            <p className="panel-detail-row">
                <strong>現在の残量:</strong> {item.current_stock}
            </p>
            <p className="panel-detail-row">
                <strong>アラート目安:</strong> {item.alert_threshold} 以下
            </p>
            {item.purchase_cycle ? (
                <p className="panel-detail-row">
                    <strong>購入サイクル:</strong> {item.purchase_cycle} 日ごと
                </p>
            ) : null}

            <div className="panel-actions">
                <button
                    type="button"
                    className="btn btn-secondary"
                    disabled={isBusy || isPredicting || isOutOfStock}
                    title={isOutOfStock ? '残量が0のため使用できません' : undefined}
                    onClick={handleConsumeClick}
                >
                    ➖ 1つ使う
                </button>
            </div>

            <form className="restock-box" onSubmit={handleRestockSubmit} noValidate>
                <label htmlFor={`restock-quantity-${item.item_id}`}>補充する個数</label>
                <div className="quick-preset-group" style={{ marginTop: 0, marginBottom: '10px' }}>
                    {ITEM_RESTOCK_QUANTITY_PRESETS.map((preset) => {
                        const isActive = String(restockQuantity).trim() === String(preset.quantity)
                        const exceedsLimit = preset.quantity > remainingCapacity
                        return (
                            <button
                                key={preset.quantity}
                                type="button"
                                className={`quick-preset-btn${isActive ? ' is-active' : ''}`}
                                disabled={isBusy || exceedsLimit}
                                onClick={() => {
                                    setRestockQuantity(String(preset.quantity))
                                    setRestockError('')
                                }}
                            >
                                {preset.label}
                            </button>
                        )
                    })}
                </div>
                <div className="restock-input-row">
                    <input
                        id={`restock-quantity-${item.item_id}`}
                        type="number"
                        min={ITEM_RESTOCK_QUANTITY_MIN}
                        max={Math.max(ITEM_RESTOCK_QUANTITY_MIN, remainingCapacity)}
                        step={1}
                        required
                        disabled={isBusy || isAtStockLimit}
                        aria-invalid={Boolean(restockError)}
                        className={restockError ? 'input-error' : undefined}
                        value={restockQuantity}
                        onChange={(e) => {
                            setRestockQuantity(e.target.value)
                            if (restockError) setRestockError('')
                        }}
                    />
                    <button
                        type="submit"
                        className="btn btn-accent"
                        disabled={isBusy || isAtStockLimit}
                    >
                        🛒 購入完了
                    </button>
                </div>
                {restockError ? (
                    <p className="form-error" role="alert">
                        {restockError}
                    </p>
                ) : isAtStockLimit ? (
                    <p className="form-error" role="status">
                        在庫数の上限（{ITEM_STOCK_MAX}）に達しているため補充できません
                    </p>
                ) : null}
            </form>

            <div style={{ marginTop: '14px' }}>
                <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={handlePredict}
                    disabled={isPredicting || isBusy}
                >
                    {isPredicting ? '予測中...' : '購入時期をAIに予測してもらう'}
                </button>
                {advice ? <p className="ai-advice-box">{advice}</p> : null}
                {predictError ? (
                    <p className="text-alert" style={{ marginTop: '10px', fontSize: '0.88rem' }}>
                        {predictError}
                    </p>
                ) : null}
            </div>

            <div className="panel-actions">
                <button type="button" className="btn btn-secondary" onClick={onEdit} disabled={isPredicting}>
                    情報を編集
                </button>
                <button
                    type="button"
                    className="btn btn-secondary btn-alert"
                    disabled={isBusy || isPredicting}
                    onClick={() => onDelete(item.item_id)}
                >
                    削除
                </button>
            </div>
        </>
    )
}

function ItemDetailPanel({
    isOpen,
    onClose,
    item,
    onEdit,
    onDelete,
    onConsume,
    onRestock,
    isBusy = false,
}) {
    if (!item) return null

    return (
        <FloatingPanel
            title="消耗品詳細"
            isOpen={isOpen}
            onClose={onClose}
            initialTop="20%"
            initialLeft="45%"
        >
            <ItemDetailContent
                key={item.item_id}
                item={item}
                onEdit={onEdit}
                onDelete={onDelete}
                onConsume={onConsume}
                onRestock={onRestock}
                isBusy={isBusy}
            />
        </FloatingPanel>
    )
}

export default ItemDetailPanel
