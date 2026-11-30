import { useEffect, useState } from 'react'
import { apiGet } from '../api/client'

/**
 * タスク・消耗品の履歴一覧を取得する共通フック。
 * 同一エンドポイントの再取得時は既存の表示を維持し、UI のチラつきを抑える。
 */
export default function useEntityHistories(endpoint, refreshKey = '') {
    const [state, setState] = useState({
        endpoint: '',
        histories: [],
        total: 0,
        error: '',
    })

    useEffect(() => {
        if (!endpoint) return
        let cancelled = false

        async function loadHistories() {
            try {
                const data = await apiGet(endpoint)
                if (cancelled) return
                const list = Array.isArray(data?.histories) ? data.histories : []
                const total = typeof data?.total === 'number' ? data.total : list.length
                setState({
                    endpoint,
                    histories: list,
                    total,
                    error: '',
                })
            } catch (err) {
                if (cancelled) return
                setState((prev) => ({
                    endpoint,
                    histories: prev.endpoint === endpoint ? prev.histories : [],
                    total: prev.endpoint === endpoint ? prev.total : 0,
                    error: err?.message || '履歴の取得に失敗しました',
                }))
            }
        }

        loadHistories()

        return () => {
            cancelled = true
        }
    }, [endpoint, refreshKey])

    const isLoading = Boolean(endpoint) && state.endpoint !== endpoint
    return {
        histories: isLoading ? [] : state.histories,
        total: isLoading ? 0 : state.total,
        error: isLoading ? '' : state.error,
        isLoading,
    }
}
