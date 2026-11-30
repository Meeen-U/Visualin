import { useEffect, useState } from 'react'
import FloatingPanel from '../FloatingPanel'
import { apiGet } from '../../api/client'
import { formatHistoryDateTime } from '../../utils/dateFormat'

const HISTORY_LIMIT = 10

function TaskDetailContent({ task, onEdit, onDelete, isBusy = false }) {
    const requestKey = `${task.task_id}:${task.next_due_date ?? ''}:${String(task.is_completed ?? '')}`
    const [historyState, setHistoryState] = useState({
        key: '',
        histories: [],
        total: 0,
        error: '',
    })

    useEffect(() => {
        let cancelled = false

        async function loadHistories() {
            try {
                const data = await apiGet(`/api/tasks/${task.task_id}/histories?limit=${HISTORY_LIMIT}`)
                if (cancelled) return
                const list = Array.isArray(data?.histories) ? data.histories : []
                const total = typeof data?.total === 'number' ? data.total : list.length
                setHistoryState({
                    key: requestKey,
                    histories: list,
                    total,
                    error: '',
                })
            } catch (err) {
                if (cancelled) return
                setHistoryState({
                    key: requestKey,
                    histories: [],
                    total: 0,
                    error: err?.message || '履歴の取得に失敗しました',
                })
            }
        }

        loadHistories()

        return () => {
            cancelled = true
        }
    }, [task.task_id, requestKey])

    const isHistoryLoading = historyState.key !== requestKey
    const histories = isHistoryLoading ? [] : historyState.histories
    const historyTotal = isHistoryLoading ? 0 : historyState.total
    const historyError = isHistoryLoading ? '' : historyState.error

    const lastCompletedLabel = isHistoryLoading
        ? '読み込み中...'
        : historyError
          ? '取得できませんでした'
          : histories.length > 0
            ? formatHistoryDateTime(histories[0].executed_at)
            : 'まだ完了履歴がありません'

    return (
        <>
            <h3 className="panel-item-title">{task.title}</h3>
            {task.category ? <span className="tag">{task.category}</span> : null}
            <p className="panel-detail-row">
                <strong>次回予定日:</strong> {task.next_due_date ?? '未設定'}
            </p>
            <p className="panel-detail-row">
                <strong>繰り返し:</strong> {task.frequency_days}日おき
            </p>
            <p className="panel-detail-row">
                <strong>前回の完了日時:</strong> {lastCompletedLabel}
            </p>
            {task.description ? <p className="panel-detail-desc">{task.description}</p> : null}

            <section className="history-section" aria-label="最近の実行履歴">
                <h4 className="history-title">
                    {!isHistoryLoading && !historyError
                        ? `最近の実行履歴（全${historyTotal}件）`
                        : '最近の実行履歴'}
                </h4>
                {isHistoryLoading ? (
                    <p className="history-empty">読み込み中...</p>
                ) : historyError ? (
                    <p className="history-error" role="alert">
                        {historyError}
                    </p>
                ) : histories.length === 0 ? (
                    <p className="history-empty">まだ実行履歴がありません</p>
                ) : (
                    <ul className="history-list">
                        {histories.map((entry) => (
                            <li key={entry.id} className="history-item">
                                <span className="history-badge history-badge-complete">完了</span>
                                <span className="history-date">
                                    {formatHistoryDateTime(entry.executed_at)}
                                </span>
                            </li>
                        ))}
                    </ul>
                )}
            </section>

            <div className="panel-actions">
                <button type="button" className="btn btn-secondary" onClick={onEdit}>
                    情報を編集
                </button>
                <button
                    type="button"
                    className="btn btn-secondary btn-alert"
                    disabled={isBusy}
                    onClick={() => onDelete(task.task_id)}
                >
                    削除
                </button>
            </div>
        </>
    )
}

function TaskDetailPanel({ isOpen, onClose, task, onEdit, onDelete, isBusy = false }) {
    if (!task) return null

    return (
        <FloatingPanel
            title="タスク詳細"
            isOpen={isOpen}
            onClose={onClose}
            initialTop="20%"
            initialLeft="30%"
        >
            <TaskDetailContent
                key={task.task_id}
                task={task}
                onEdit={onEdit}
                onDelete={onDelete}
                isBusy={isBusy}
            />
        </FloatingPanel>
    )
}

export default TaskDetailPanel
