import { useState, useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiPost, clearToken, getUserName } from '../api/client'
import { useToast } from '../contexts/useToast'
import { useConfirm } from '../contexts/useConfirm'
import useTasks from '../hooks/useTasks'
import useItems from '../hooks/useItems'
import useAiChat from '../hooks/useAiChat'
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

  const [openPanel, setOpenPanel] = useState(null)
  const [selectedTask, setSelectedTask] = useState(null)
  const [selectedItem, setSelectedItem] = useState(null)
  const [taskInitialValues, setTaskInitialValues] = useState(null)
  const [activeTab, setActiveTab] = useState('tasks')

  const taskState = useTasks({ showToast, showConfirm })
  const itemState = useItems({ showToast, showConfirm })
  const aiChat = useAiChat({
    onRegisterTask: (value) => {
      setTaskInitialValues(value)
      setOpenPanel('taskRegister')
    },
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

  function closePanel() {
    setOpenPanel(null)
  }

  function openTaskDetail(task) {
    setSelectedTask(task)
    setOpenPanel('taskDetail')
  }

  function openItemDetail(item) {
    setSelectedItem(item)
    setOpenPanel('itemDetail')
  }

  function openTaskRegister() {
    setTaskInitialValues(null)
    setOpenPanel('taskRegister')
  }

  function syncSelectedTask(updatedTask) {
    if (!updatedTask) return
    setSelectedTask((prev) => (prev?.task_id === updatedTask.task_id ? updatedTask : prev))
  }

  function syncSelectedItem(updatedItem) {
    if (!updatedItem) return
    setSelectedItem((prev) => (prev?.item_id === updatedItem.item_id ? updatedItem : prev))
  }

  const userName = getUserName()

  const todayLabel = new Intl.DateTimeFormat('ja-JP', {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
    weekday: 'short',
  }).format(new Date())

  const mobileTabs = [
    { id: 'tasks', label: 'タスク' },
    { id: 'items', label: '消耗品', badgeCount: itemState.alertCount },
    { id: 'chat', label: 'AIに相談' },
  ]

  return (
    <div className="container">
      <div className="sticky-top-bar">
        <header>
          <div className="header-title-group">
            <span className="header-title">家事可視化アプリ びじゅありん</span>
            <span className="header-date">{todayLabel}</span>
          </div>
          <div className="header-actions">
            {userName ? <span className="header-user">{userName} さん</span> : null}
            <a
              href="#"
              onClick={(e) => {
                e.preventDefault()
                handleLogout()
              }}
            >
              ログアウト
            </a>
          </div>
        </header>

        {!isLoading && !errorMessage && (
          <nav className="mobile-tab-bar" role="tablist" aria-label="表示切り替え">
            {mobileTabs.map((tab) => {
              const isActive = activeTab === tab.id
              return (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={isActive}
                  className={`mobile-tab-btn${isActive ? ' is-active' : ''}`}
                  onClick={() => setActiveTab(tab.id)}
                >
                  <span>{tab.label}</span>
                  {tab.badgeCount > 0 && <span className="badge">{tab.badgeCount}</span>}
                </button>
              )
            })}
          </nav>
        )}
      </div>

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
              onOpenDetail={openTaskDetail}
              onComplete={(taskId) => taskState.handleCompleteTask(taskId, syncSelectedTask)}
              onOpenRegister={openTaskRegister}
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
              onOpenDetail={openItemDetail}
              onConsume={(itemId) => itemState.handleConsumeItem(itemId, syncSelectedItem)}
              onRestock={(itemId, quantity = 1) =>
                itemState.handleRestockItem(itemId, quantity, syncSelectedItem)
              }
              onOpenRegister={() => setOpenPanel('itemRegister')}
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
        isOpen={openPanel === 'taskRegister'}
        onClose={closePanel}
        onSubmit={(input) => taskState.handleCreateTask(input, closePanel)}
        categoryOptions={taskState.taskCategoryOptions}
        initialValues={taskInitialValues}
        isSubmitting={taskState.isSubmitting}
      />

      <TaskDetailPanel
        isOpen={openPanel === 'taskDetail'}
        onClose={closePanel}
        task={selectedTask}
        onEdit={() => setOpenPanel('taskEdit')}
        onDelete={(taskId) => taskState.handleDeleteTask(taskId, closePanel)}
        onComplete={async (taskId) => {
          const ok = await taskState.handleCompleteTask(taskId, syncSelectedTask)
          if (ok) closePanel()
        }}
        onBreakdown={(taskTitle) => {
          closePanel()
          setActiveTab('chat')
          aiChat.prefillChatInput(taskTitle)
        }}
        isBusy={Boolean(selectedTask && taskState.pendingTaskIds.has(selectedTask.task_id))}
      />

      <TaskEditPanel
        isOpen={openPanel === 'taskEdit'}
        onClose={closePanel}
        task={selectedTask}
        onSubmit={(taskId, input) =>
          taskState.handleUpdateTask(taskId, input, (updatedTask) => {
            if (updatedTask) setSelectedTask(updatedTask)
            setOpenPanel('taskDetail')
          })
        }
        categoryOptions={taskState.taskCategoryOptions}
        isSubmitting={taskState.isSubmitting}
      />

      <ItemRegisterPanel
        isOpen={openPanel === 'itemRegister'}
        onClose={closePanel}
        onSubmit={(input) => itemState.handleCreateItem(input, closePanel)}
        categoryOptions={itemState.itemCategoryOptions}
        isSubmitting={itemState.isSubmitting}
      />

      <ItemDetailPanel
        isOpen={openPanel === 'itemDetail'}
        onClose={closePanel}
        item={selectedItem}
        onEdit={() => setOpenPanel('itemEdit')}
        onDelete={(itemId) => itemState.handleDeleteItem(itemId, closePanel)}
        onConsume={(itemId) => itemState.handleConsumeItem(itemId, syncSelectedItem)}
        onRestock={(itemId, quantity = 1) =>
          itemState.handleRestockItem(itemId, quantity, syncSelectedItem)
        }
        isBusy={Boolean(selectedItem && itemState.pendingItemIds.has(selectedItem.item_id))}
      />

      <ItemEditPanel
        isOpen={openPanel === 'itemEdit'}
        onClose={closePanel}
        item={selectedItem}
        onSubmit={(itemId, input) =>
          itemState.handleUpdateItem(itemId, input, (updatedItem) => {
            if (updatedItem) setSelectedItem(updatedItem)
            setOpenPanel('itemDetail')
          })
        }
        categoryOptions={itemState.itemCategoryOptions}
        isSubmitting={itemState.isSubmitting}
      />
    </div>
  )
}

export default Home