import { useEffect, useRef, useState } from 'react'
import { apiGet, apiPost, apiPut, apiDelete } from '../api/client'

// 消耗品の一覧取得・CRUD・絞り込みをまとめたカスタムフック
export const ITEM_PAGE_SIZE = 20

function resolvePageSize(rawPageSize) {
    const parsed = Number(rawPageSize)
    return Number.isInteger(parsed) && parsed > 0 ? parsed : ITEM_PAGE_SIZE
}

function useItems({ showToast, showConfirm, pageSize = ITEM_PAGE_SIZE }) {
    const resolvedPageSize = resolvePageSize(pageSize)
    const [items, setItems] = useState([])
    const [categoryFilter, setCategoryFilter] = useState('')
    const [alertOnly, setAlertOnly] = useState(false)
    const [searchQuery, setSearchQuery] = useState('')
    const [page, setPage] = useState(1)
    const [total, setTotal] = useState(0)
    const [itemCategoryOptions, setItemCategoryOptions] = useState([])
    const [alertCount, setAlertCount] = useState(0)
    const [isSubmitting, setIsSubmitting] = useState(false)
    const [pendingItemIds, setPendingItemIds] = useState(() => new Set())

    const isSubmittingRef = useRef(false)
    const pendingItemIdsRef = useRef(new Set())
    const loadSeqRef = useRef(0)
    const hasLoadedRef = useRef(false)
    const prevPageSizeRef = useRef(resolvedPageSize)
    const loadItemsRef = useRef(null)

    function addPendingItemId(itemId) {
        pendingItemIdsRef.current.add(itemId)
        setPendingItemIds(new Set(pendingItemIdsRef.current))
    }

    function removePendingItemId(itemId) {
        pendingItemIdsRef.current.delete(itemId)
        setPendingItemIds(new Set(pendingItemIdsRef.current))
    }

    async function loadItems({
        nextPage = page,
        nextPageSize = resolvedPageSize,
        nextCategory = categoryFilter,
        nextAlertOnly = alertOnly,
        nextSearchQuery = searchQuery,
    } = {}) {
        const effectivePageSize = resolvePageSize(nextPageSize)
        const params = new URLSearchParams({
            page: String(nextPage),
            page_size: String(effectivePageSize),
        })
        if (nextCategory) {
            params.set('category', nextCategory)
        }
        if (nextAlertOnly) {
            params.set('is_alert', 'true')
        }
        const trimmedQuery = nextSearchQuery.trim()
        if (trimmedQuery) {
            params.set('q', trimmedQuery)
        }

        hasLoadedRef.current = true
        const seq = ++loadSeqRef.current
        const data = await apiGet(`/api/items?${params.toString()}`)
        if (seq !== loadSeqRef.current) return

        if (data.items.length === 0 && data.page > 1 && data.total > 0) {
            const lastPage = Math.max(1, Math.ceil(data.total / effectivePageSize))
            return loadItems({
                nextPage: lastPage,
                nextPageSize: effectivePageSize,
                nextCategory,
                nextAlertOnly,
                nextSearchQuery,
            })
        }

        setItems(data.items)
        setTotal(data.total)
        setPage(data.total === 0 ? 1 : data.page)
        setItemCategoryOptions(data.categories || [])
        setAlertCount(data.alert_count ?? 0)
    }

    useEffect(() => {
        loadItemsRef.current = loadItems
    })

    useEffect(() => {
        if (prevPageSizeRef.current === resolvedPageSize) return
        prevPageSizeRef.current = resolvedPageSize
        if (!hasLoadedRef.current) return

        loadItemsRef.current({
            nextPage: 1,
            nextPageSize: resolvedPageSize,
        }).catch((err) => {
            showToast(err.message)
        })
    }, [resolvedPageSize, showToast])

    async function handleCategoryFilterChange(value) {
        setCategoryFilter(value)
        try {
            await loadItems({ nextPage: 1, nextCategory: value })
        } catch (err) {
            showToast(err.message)
        }
    }

    async function handleAlertOnlyChange(checked) {
        setAlertOnly(checked)
        try {
            await loadItems({ nextPage: 1, nextAlertOnly: checked })
        } catch (err) {
            showToast(err.message)
        }
    }

    async function handleSearchQueryChange(value) {
        setSearchQuery(value)
        try {
            await loadItems({ nextPage: 1, nextSearchQuery: value })
        } catch (err) {
            showToast(err.message)
        }
    }

    async function handlePageChange(nextPage) {
        try {
            await loadItems({ nextPage })
        } catch (err) {
            showToast(err.message)
        }
    }

    async function handleCreateItem(itemInput, onDone) {
        if (isSubmittingRef.current) return
        isSubmittingRef.current = true
        setIsSubmitting(true)
        try {
            await apiPost('/api/items', itemInput)
            showToast('消耗品を登録しました')
            onDone?.()
            await loadItems({ nextPage: 1 })
        } catch (err) {
            showToast(err.message)
        } finally {
            isSubmittingRef.current = false
            setIsSubmitting(false)
        }
    }

    async function handleUpdateItem(itemId, itemInput, onDone) {
        if (isSubmittingRef.current) return
        isSubmittingRef.current = true
        setIsSubmitting(true)
        try {
            const data = await apiPut(`/api/items/${itemId}`, itemInput)
            showToast('消耗品情報を更新しました')
            onDone?.(data.item)
            await loadItems()
        } catch (err) {
            showToast(err.message)
        } finally {
            isSubmittingRef.current = false
            setIsSubmitting(false)
        }
    }

    async function handleDeleteItem(itemId, onDone) {
        if (pendingItemIdsRef.current.has(itemId)) return
        const confirmed = await showConfirm('本当にこの消耗品を削除しますか？')
        if (!confirmed || pendingItemIdsRef.current.has(itemId)) return

        addPendingItemId(itemId)
        try {
            await apiDelete(`/api/items/${itemId}`)
            showToast('消耗品を削除しました')
            onDone?.()
            await loadItems()
        } catch (err) {
            showToast(err.message)
        } finally {
            removePendingItemId(itemId)
        }
    }

    async function undoItemHistory(itemId, historyId, onDone) {
        if (pendingItemIdsRef.current.has(itemId)) return
        addPendingItemId(itemId)
        try {
            const undoData = await apiPost(`/api/items/${itemId}/histories/${historyId}/undo`)
            onDone?.(undoData.item)
            await loadItems()
            showToast('操作を取り消しました')
        } catch (err) {
            showToast(err.message)
        } finally {
            removePendingItemId(itemId)
        }
    }

    async function handleConsumeItem(itemId, onDone) {
        if (pendingItemIdsRef.current.has(itemId)) return
        addPendingItemId(itemId)
        try {
            const data = await apiPost(`/api/items/${itemId}/consume?quantity=1`)
            onDone?.(data.item)
            await loadItems()
            if (data.history_id) {
                showToast('残量を1減らしました', {
                    duration: 5000,
                    actionLabel: '元に戻す',
                    onAction: () => undoItemHistory(itemId, data.history_id, onDone),
                })
            } else {
                showToast('残量を1減らしました')
            }
        } catch (err) {
            showToast(err.message)
        } finally {
            removePendingItemId(itemId)
        }
    }

    async function handleRestockItem(itemId, restockQuantity = 1, onDone) {
        if (pendingItemIdsRef.current.has(itemId)) return false
        const quantity = Number(restockQuantity)
        if (!Number.isInteger(quantity) || quantity < 1) {
            showToast('補充する数量は1以上の整数を指定してください')
            return false
        }
        addPendingItemId(itemId)
        try {
            const data = await apiPost(`/api/items/${itemId}/restock?restock_quantity=${quantity}`)
            onDone?.(data.item)
            await loadItems()
            if (data.history_id) {
                showToast(`残量を${quantity}補充しました`, {
                    duration: 5000,
                    actionLabel: '元に戻す',
                    onAction: () => undoItemHistory(itemId, data.history_id, onDone),
                })
            } else {
                showToast(`残量を${quantity}補充しました`)
            }
            return true
        } catch (err) {
            showToast(err.message)
            return false
        } finally {
            removePendingItemId(itemId)
        }
    }

    return {
        items,
        itemCategoryOptions,
        categoryFilter,
        alertOnly,
        searchQuery,
        alertCount,
        page,
        pageSize: resolvedPageSize,
        total,
        isSubmitting,
        pendingItemIds,
        loadItems,
        handleCategoryFilterChange,
        handleAlertOnlyChange,
        handleSearchQueryChange,
        handlePageChange,
        handleCreateItem,
        handleUpdateItem,
        handleDeleteItem,
        handleConsumeItem,
        handleRestockItem,
    }
}

export default useItems