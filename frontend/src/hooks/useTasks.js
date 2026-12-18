import { useEffect, useRef, useState } from 'react'
import { apiGet, apiPost, apiPut, apiDelete } from '../api/client'

export const TASK_PAGE_SIZE = 20

function resolvePageSize(rawPageSize) {
    const parsed = Number(rawPageSize)
    return Number.isInteger(parsed) && parsed > 0 ? parsed : TASK_PAGE_SIZE
}

function useTasks({ showToast, showConfirm, pageSize = TASK_PAGE_SIZE }) {
    const resolvedPageSize = resolvePageSize(pageSize)
    const [tasks, setTasks] = useState([])
    const [categoryFilter, setCategoryFilter] = useState('')
    const [dueFilter, setDueFilter] = useState('')
    const [searchQuery, setSearchQuery] = useState('')
    const [page, setPage] = useState(1)
    const [total, setTotal] = useState(0)
    const [taskCategoryOptions, setTaskCategoryOptions] = useState([])
    const [isSubmitting, setIsSubmitting] = useState(false)
    const [pendingTaskIds, setPendingTaskIds] = useState(() => new Set())

    const isSubmittingRef = useRef(false)
    const pendingTaskIdsRef = useRef(new Set())
    const loadSeqRef = useRef(0)
    const hasLoadedRef = useRef(false)
    const prevPageSizeRef = useRef(resolvedPageSize)
    const loadTasksRef = useRef(null)

    function addPendingTaskId(taskId) {
        pendingTaskIdsRef.current.add(taskId)
        setPendingTaskIds(new Set(pendingTaskIdsRef.current))
    }

    function removePendingTaskId(taskId) {
        pendingTaskIdsRef.current.delete(taskId)
        setPendingTaskIds(new Set(pendingTaskIdsRef.current))
    }

    async function loadTasks({
        nextPage = page,
        nextPageSize = resolvedPageSize,
        nextCategory = categoryFilter,
        nextDueFilter = dueFilter,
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
        if (nextDueFilter === 'overdue') {
            params.set('overdue_only', 'true')
        } else if (nextDueFilter !== '') {
            params.set('due_within_days', nextDueFilter)
        }
        const trimmedQuery = nextSearchQuery.trim()
        if (trimmedQuery) {
            params.set('q', trimmedQuery)
        }

        hasLoadedRef.current = true
        const seq = ++loadSeqRef.current
        const data = await apiGet(`/api/tasks?${params.toString()}`)
        if (seq !== loadSeqRef.current) return

        if (data.tasks.length === 0 && data.page > 1 && data.total > 0) {
            const lastPage = Math.max(1, Math.ceil(data.total / effectivePageSize))
            return loadTasks({
                nextPage: lastPage,
                nextPageSize: effectivePageSize,
                nextCategory,
                nextDueFilter,
                nextSearchQuery,
            })
        }

        setTasks(data.tasks)
        setTotal(data.total)
        setPage(data.total === 0 ? 1 : data.page)
        setTaskCategoryOptions(data.categories || [])
    }

    useEffect(() => {
        loadTasksRef.current = loadTasks
    })

    useEffect(() => {
        if (prevPageSizeRef.current === resolvedPageSize) return
        prevPageSizeRef.current = resolvedPageSize
        if (!hasLoadedRef.current) return

        loadTasksRef.current({
            nextPage: 1,
            nextPageSize: resolvedPageSize,
        }).catch((err) => {
            showToast(err.message)
        })
    }, [resolvedPageSize, showToast])

    async function handleCategoryFilterChange(value) {
        setCategoryFilter(value)
        try {
            await loadTasks({ nextPage: 1, nextCategory: value })
        } catch (err) {
            showToast(err.message)
        }
    }

    async function handleDueFilterChange(value) {
        setDueFilter(value)
        try {
            await loadTasks({ nextPage: 1, nextDueFilter: value })
        } catch (err) {
            showToast(err.message)
        }
    }

    async function handleSearchQueryChange(value) {
        setSearchQuery(value)
        try {
            await loadTasks({ nextPage: 1, nextSearchQuery: value })
        } catch (err) {
            showToast(err.message)
        }
    }

    async function handlePageChange(nextPage) {
        try {
            await loadTasks({ nextPage })
        } catch (err) {
            showToast(err.message)
        }
    }

    // 新しいタスクを登録する
    async function handleCreateTask(taskInput, onDone) {
        if (isSubmittingRef.current) return
        isSubmittingRef.current = true
        setIsSubmitting(true)
        try {
            await apiPost('/api/tasks', taskInput)
            showToast('新しいタスクを登録しました')
            onDone?.()
            await loadTasks({ nextPage: 1 })
        } catch (err) {
            showToast(err.message)
        } finally {
            isSubmittingRef.current = false
            setIsSubmitting(false)
        }
    }

    // タスクを削除する
    async function handleDeleteTask(taskId, onDone) {
        if (pendingTaskIdsRef.current.has(taskId)) return
        const confirmed = await showConfirm('本当にこのタスクを削除しますか?')
        if (!confirmed || pendingTaskIdsRef.current.has(taskId)) return

        addPendingTaskId(taskId)
        try {
            await apiDelete(`/api/tasks/${taskId}`)
            showToast('タスクを削除しました')
            onDone?.()
            await loadTasks()
        } catch (err) {
            showToast(err.message)
        } finally {
            removePendingTaskId(taskId)
        }
    }

    // タスク内容を編集する
    async function handleUpdateTask(taskId, taskInput, onDone) {
        if (isSubmittingRef.current) return
        isSubmittingRef.current = true
        setIsSubmitting(true)
        try {
            const data = await apiPut(`/api/tasks/${taskId}`, taskInput)
            showToast('タスクの内容を保存しました')
            onDone?.(data.task)
            await loadTasks()
        } catch (err) {
            showToast(err.message)
        } finally {
            isSubmittingRef.current = false
            setIsSubmitting(false)
        }
    }

    // タスクを完了する
    async function handleCompleteTask(taskId, onDone) {
        if (pendingTaskIdsRef.current.has(taskId)) return false
        addPendingTaskId(taskId)
        try {
            const data = await apiPost(`/api/tasks/${taskId}/complete`)
            onDone?.(data.task)
            await loadTasks()
            if (data.history_id) {
                showToast('タスクを完了として記録しました', {
                    duration: 5000,
                    actionLabel: '元に戻す',
                    onAction: async () => {
                        if (pendingTaskIdsRef.current.has(taskId)) return
                        addPendingTaskId(taskId)
                        try {
                            const undoData = await apiPost(`/api/tasks/${taskId}/complete/undo`, {
                                history_id: data.history_id,
                                previous_is_completed: data.previous_is_completed,
                                previous_next_due_date: data.previous_next_due_date,
                            })
                            onDone?.(undoData.task)
                            await loadTasks()
                            showToast('完了を取り消しました')
                        } catch (err) {
                            showToast(err.message)
                        } finally {
                            removePendingTaskId(taskId)
                        }
                    },
                })
            } else {
                showToast('タスクを完了として記録しました')
            }
            return true
        } catch (err) {
            showToast(err.message)
            return false
        } finally {
            removePendingTaskId(taskId)
        }
    }

    return {
        tasks,
        taskCategoryOptions,
        categoryFilter,
        dueFilter,
        searchQuery,
        page,
        pageSize: resolvedPageSize,
        total,
        isSubmitting,
        pendingTaskIds,
        loadTasks,
        handleCategoryFilterChange,
        handleDueFilterChange,
        handleSearchQueryChange,
        handlePageChange,
        handleCreateTask,
        handleDeleteTask,
        handleUpdateTask,
        handleCompleteTask,
    }
}

export default useTasks