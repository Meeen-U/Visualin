import TaskRegisterPanel from '../panels/TaskRegisterPanel'
import TaskDetailPanel from '../panels/TaskDetailPanel'
import TaskEditPanel from '../panels/TaskEditPanel'
import ItemRegisterPanel from '../panels/ItemRegisterPanel'
import ItemDetailPanel from '../panels/ItemDetailPanel'
import ItemEditPanel from '../panels/ItemEditPanel'

/**
 * ホーム画面のタスク・消耗品スライドパネル群を集約して描画するコンポーネント
 * @param {object} props
 * @param {ReturnType<import('../../hooks/useHomePanels').default>} props.panels パネル開閉・選択状態フックの戻り値
 * @param {ReturnType<import('../../hooks/useTasks').default>} props.taskState タスク管理フックの戻り値
 * @param {ReturnType<import('../../hooks/useItems').default>} props.itemState 消耗品管理フックの戻り値
 * @param {(taskTitle: string) => void} props.onBreakdownTask タスク詳細からAI細分化へ遷移するハンドラ
 */
function HomePanels({ panels, taskState, itemState, onBreakdownTask }) {
  const isTaskBusy = Boolean(
    panels.selectedTask && taskState.pendingTaskIds.has(panels.selectedTask.task_id)
  )
  const isItemBusy = Boolean(
    panels.selectedItem && itemState.pendingItemIds.has(panels.selectedItem.item_id)
  )

  return (
    <>
      <TaskRegisterPanel
        isOpen={panels.openPanel === 'taskRegister'}
        onClose={panels.closePanel}
        onSubmit={(input) => taskState.handleCreateTask(input, panels.closePanel)}
        categoryOptions={taskState.taskCategoryOptions}
        initialValues={panels.taskInitialValues}
        isSubmitting={taskState.isSubmitting}
      />

      <TaskDetailPanel
        isOpen={panels.openPanel === 'taskDetail'}
        onClose={panels.closePanel}
        task={panels.selectedTask}
        onEdit={panels.openTaskEdit}
        onDelete={(taskId) => taskState.handleDeleteTask(taskId, panels.closePanel)}
        onComplete={async (taskId) => {
          const ok = await taskState.handleCompleteTask(taskId, panels.syncSelectedTask)
          if (ok) panels.closePanel()
        }}
        onBreakdown={onBreakdownTask}
        isBusy={isTaskBusy}
      />

      <TaskEditPanel
        isOpen={panels.openPanel === 'taskEdit'}
        onClose={panels.closePanel}
        task={panels.selectedTask}
        onSubmit={(taskId, input) =>
          taskState.handleUpdateTask(taskId, input, panels.handleTaskUpdated)
        }
        categoryOptions={taskState.taskCategoryOptions}
        isSubmitting={taskState.isSubmitting}
      />

      <ItemRegisterPanel
        isOpen={panels.openPanel === 'itemRegister'}
        onClose={panels.closePanel}
        onSubmit={(input) => itemState.handleCreateItem(input, panels.closePanel)}
        categoryOptions={itemState.itemCategoryOptions}
        isSubmitting={itemState.isSubmitting}
      />

      <ItemDetailPanel
        isOpen={panels.openPanel === 'itemDetail'}
        onClose={panels.closePanel}
        item={panels.selectedItem}
        onEdit={panels.openItemEdit}
        onDelete={(itemId) => itemState.handleDeleteItem(itemId, panels.closePanel)}
        onConsume={(itemId) => itemState.handleConsumeItem(itemId, panels.syncSelectedItem)}
        onRestock={(itemId, quantity = 1) =>
          itemState.handleRestockItem(itemId, quantity, panels.syncSelectedItem)
        }
        isBusy={isItemBusy}
      />

      <ItemEditPanel
        isOpen={panels.openPanel === 'itemEdit'}
        onClose={panels.closePanel}
        item={panels.selectedItem}
        onSubmit={(itemId, input) =>
          itemState.handleUpdateItem(itemId, input, panels.handleItemUpdated)
        }
        categoryOptions={itemState.itemCategoryOptions}
        isSubmitting={itemState.isSubmitting}
      />
    </>
  )
}

export default HomePanels
