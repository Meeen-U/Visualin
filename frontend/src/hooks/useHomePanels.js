import { useState } from 'react'

/**
 * ホーム画面のスライドパネル開閉状態と選択中エンティティを管理するカスタムフック
 */
function useHomePanels() {
  const [openPanel, setOpenPanel] = useState(null)
  const [selectedTask, setSelectedTask] = useState(null)
  const [selectedItem, setSelectedItem] = useState(null)
  const [taskInitialValues, setTaskInitialValues] = useState(null)

  /** 開いているパネルを閉じる */
  function closePanel() {
    setOpenPanel(null)
  }

  /** タスク新規登録パネルを初期値なしで開く */
  function openTaskRegister() {
    setTaskInitialValues(null)
    setOpenPanel('taskRegister')
  }

  /**
   * タスク新規登録パネルを初期値付きで開く（AIチャットからの登録用）
   * @param {object | null} initialValues
   */
  function openTaskRegisterWithInitial(initialValues) {
    setTaskInitialValues(initialValues ?? null)
    setOpenPanel('taskRegister')
  }

  /**
   * タスク詳細パネルを開く
   * @param {object} task
   */
  function openTaskDetail(task) {
    setSelectedTask(task)
    setOpenPanel('taskDetail')
  }

  /** タスク編集パネルを開く */
  function openTaskEdit() {
    setOpenPanel('taskEdit')
  }

  /** 消耗品新規登録パネルを開く */
  function openItemRegister() {
    setOpenPanel('itemRegister')
  }

  /**
   * 消耗品詳細パネルを開く
   * @param {object} item
   */
  function openItemDetail(item) {
    setSelectedItem(item)
    setOpenPanel('itemDetail')
  }

  /** 消耗品編集パネルを開く */
  function openItemEdit() {
    setOpenPanel('itemEdit')
  }

  /**
   * 選択中タスクが更新対象と一致する場合に最新内容へ同期する
   * @param {object | null | undefined} updatedTask
   */
  function syncSelectedTask(updatedTask) {
    if (!updatedTask) return
    setSelectedTask((prev) => (prev?.task_id === updatedTask.task_id ? updatedTask : prev))
  }

  /**
   * 選択中消耗品が更新対象と一致する場合に最新内容へ同期する
   * @param {object | null | undefined} updatedItem
   */
  function syncSelectedItem(updatedItem) {
    if (!updatedItem) return
    setSelectedItem((prev) => (prev?.item_id === updatedItem.item_id ? updatedItem : prev))
  }

  /**
   * タスク更新後に選択状態を反映し詳細パネルへ戻る
   * @param {object | null | undefined} updatedTask
   */
  function handleTaskUpdated(updatedTask) {
    if (updatedTask) setSelectedTask(updatedTask)
    setOpenPanel('taskDetail')
  }

  /**
   * 消耗品更新後に選択状態を反映し詳細パネルへ戻る
   * @param {object | null | undefined} updatedItem
   */
  function handleItemUpdated(updatedItem) {
    if (updatedItem) setSelectedItem(updatedItem)
    setOpenPanel('itemDetail')
  }

  return {
    openPanel,
    selectedTask,
    selectedItem,
    taskInitialValues,
    closePanel,
    openTaskRegister,
    openTaskRegisterWithInitial,
    openTaskDetail,
    openTaskEdit,
    openItemRegister,
    openItemDetail,
    openItemEdit,
    syncSelectedTask,
    syncSelectedItem,
    handleTaskUpdated,
    handleItemUpdated,
  }
}

export default useHomePanels
