import { useState, useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiPost, clearToken, getUserName } from '../api/client'
import { useToast } from '../contexts/useToast'
import { useConfirm } from '../contexts/useConfirm'
import useTasks from '../hooks/useTasks'
import useItems from '../hooks/useItems'
import useAiChat from '../hooks/useAiChat'
import useHomePanels from '../hooks/useHomePanels'
import HomeHeader from '../components/home/HomeHeader'
import TaskColumn from '../components/home/TaskColumn'
import ItemColumn from '../components/home/ItemColumn'
import AiChatColumn from '../components/home/AiChatColumn'
import TaskRegisterPanel from '../components/panels/TaskRegisterPanel'
import TaskDetailPanel from '../components/panels/TaskDetailPanel'
import TaskEditPanel from '../components/panels/TaskEditPanel'
import ItemRegisterPanel from '../components/panels/ItemRegisterPanel'
import ItemDetailPanel from '../components/panels/ItemDetailPanel'
import ItemEditPanel from '../components/panels/ItemEditPanel'

function Home() {
  const navigate = useNavigate()
  const showToast = useToast()
  const showConfirm = useConfirm()

  const [isLoading, setIsLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')
  const [activeTab, setActiveTab] = useState('tasks')

  const panels = useHomePanels()
  const taskState = useTasks({ showToast, showConfirm })
  const itemState = useItems({ showToast, showConfirm })
  const aiChat = useAiChat({
    onRegisterTask: panels.openTaskRegisterWithInitial,
  })

  const initialLoadersRef = useRef({
    loadTasks: taskState.loadTasks,
    loadItems: itemState.loadItems,
  })

  useEffect(() => {
    async function loadData() {
      try {
        await Promise.all([
          initialLoadersRef.current.loadTasks(),
          initialLoadersRef.current.loadItems(),
        ])
      } catch (err) {
        setErrorMessage(err.message)
      } finally {
        setIsLoading(false)
      }
    }

    loadData()
  }, [])

  async function handleLogout() {
    const confirmed = await showConfirm('ログアウトしますか？')
    if (!confirmed) return

    try {
      await apiPost('/api/auth/logout')
    } catch {
      // ログアウトAPI失敗時もトークン破棄を行う
    } finally {
      clearToken()
      navigate('/login')
    }
  }

  const userName = getUserName()

  return (
    <div className="container">
      <HomeHeader
        userName={userName}
        onLogout={handleLogout}
        showMobileTabs={!isLoading && !errorMessage}
        activeTab={activeTab}
        onTabChange={setActiveTab}
        alertCount={itemState.alertCount}
      />

      <div className="content">
        {isLoading ? (
          <div className="empty-state">読み込み中...</div>
        ) : errorMessage ? (
          <div className="empty-state text-alert">{errorMessage}</div>
        ) : (
          <div className="dashboard-grid" data-active-tab={activeTab}>
            <TaskColumn
              tasks={taskState.tasks}
              taskCategoryOptions={taskState.taskCategoryOptions}
              categoryFilter={taskState.categoryFilter}
              onCategoryFilterChange={taskState.handleCategoryFilterChange}
              dueFilter={taskState.dueFilter}
              onDueFilterChange={taskState.handleDueFilterChange}
              searchQuery={taskState.searchQuery}
              onSearchQueryChange={taskState.handleSearchQueryChange}
              page={taskState.page}
              pageSize={taskState.pageSize}
              total={taskState.total}
              onPageChange={taskState.handlePageChange}
              onOpenDetail={panels.openTaskDetail}
              onComplete={(taskId) => taskState.handleCompleteTask(taskId, panels.syncSelectedTask)}
              onOpenRegister={panels.openTaskRegister}
              pendingTaskIds={taskState.pendingTaskIds}
            />

            <ItemColumn
              items={itemState.items}
              itemCategoryOptions={itemState.itemCategoryOptions}
              categoryFilter={itemState.categoryFilter}
              onCategoryFilterChange={itemState.handleCategoryFilterChange}
              alertOnly={itemState.alertOnly}
              onAlertOnlyChange={itemState.handleAlertOnlyChange}
              searchQuery={itemState.searchQuery}
              onSearchQueryChange={itemState.handleSearchQueryChange}
              alertCount={itemState.alertCount}
              page={itemState.page}
              pageSize={itemState.pageSize}
              total={itemState.total}
              onPageChange={itemState.handlePageChange}
              onOpenDetail={panels.openItemDetail}
              onConsume={(itemId) => itemState.handleConsumeItem(itemId, panels.syncSelectedItem)}
              onRestock={(itemId, quantity = 1) =>
                itemState.handleRestockItem(itemId, quantity, panels.syncSelectedItem)
              }
              onOpenRegister={panels.openItemRegister}
              pendingItemIds={itemState.pendingItemIds}
            />

            <AiChatColumn
              chatMessages={aiChat.chatMessages}
              chatInput={aiChat.chatInput}
              onChatInputChange={aiChat.setChatInput}
              onChatKeyDown={aiChat.handleChatKeyDown}
              isAiLoading={aiChat.isAiLoading}
              chatAreaRef={aiChat.chatAreaRef}
              chatInputRef={aiChat.chatInputRef}
              onSendChat={aiChat.handleSendChat}
              onClearChat={aiChat.clearChat}
              onRegisterSubtask={aiChat.openTaskRegisterFromSubtask}
              showSeasonForm={aiChat.showSeasonForm}
              onShowSeasonForm={aiChat.setShowSeasonForm}
              season={aiChat.season}
              onSeasonChange={aiChat.setSeason}
              livingEnvironment={aiChat.livingEnvironment}
              onLivingEnvironmentChange={aiChat.setLivingEnvironment}
              onProposeTasks={aiChat.handleProposeTasks}
            />
          </div>
        )}
      </div>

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
        onBreakdown={(taskTitle) => {
          panels.closePanel()
          setActiveTab('chat')
          aiChat.prefillChatInput(taskTitle)
        }}
        isBusy={Boolean(
          panels.selectedTask && taskState.pendingTaskIds.has(panels.selectedTask.task_id)
        )}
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
        isBusy={Boolean(
          panels.selectedItem && itemState.pendingItemIds.has(panels.selectedItem.item_id)
        )}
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
    </div>
  )
}

export default Home