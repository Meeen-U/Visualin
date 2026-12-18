import { useState, useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiPost, clearToken, getUserName } from '../api/client'
import { useToast } from '../contexts/useToast'
import { useConfirm } from '../contexts/useConfirm'
import { useUser } from '../contexts/useUser'
import useTasks from '../hooks/useTasks'
import useItems from '../hooks/useItems'
import useAiChat from '../hooks/useAiChat'
import useHomePanels from '../hooks/useHomePanels'
import HomeHeader from '../components/home/HomeHeader'
import DashboardColumns from '../components/home/DashboardColumns'
import HomePanels from '../components/home/HomePanels'

function Home() {
  const navigate = useNavigate()
  const showToast = useToast()
  const showConfirm = useConfirm()
  const { user, settings, isUserLoading, clearUser } = useUser()

  const [isLoading, setIsLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')
  const [activeTab, setActiveTab] = useState('tasks')

  const panels = useHomePanels()
  const taskState = useTasks({
    showToast,
    showConfirm,
    pageSize: settings.page_size,
  })
  const itemState = useItems({
    showToast,
    showConfirm,
    pageSize: settings.page_size,
  })
  const aiChat = useAiChat({
    onRegisterTask: panels.openTaskRegisterWithInitial,
    defaultLivingEnvironment: settings.living_environment,
    userId: user?.user_id ?? null,
  })

  const initialLoadersRef = useRef({
    loadTasks: taskState.loadTasks,
    loadItems: itemState.loadItems,
    pageSize: settings.page_size,
  })
  const hasInitialLoadedRef = useRef(false)

  useEffect(() => {
    initialLoadersRef.current = {
      loadTasks: taskState.loadTasks,
      loadItems: itemState.loadItems,
      pageSize: settings.page_size,
    }
  })

  useEffect(() => {
    if (isUserLoading || hasInitialLoadedRef.current) {
      return undefined
    }

    let cancelled = false

    async function loadData() {
      try {
        const { loadTasks, loadItems, pageSize } = initialLoadersRef.current
        await Promise.all([
          loadTasks({ nextPage: 1, nextPageSize: pageSize }),
          loadItems({ nextPage: 1, nextPageSize: pageSize }),
        ])
        if (!cancelled) {
          hasInitialLoadedRef.current = true
        }
      } catch (err) {
        if (!cancelled) {
          setErrorMessage(err.message)
        }
      } finally {
        if (!cancelled) {
          setIsLoading(false)
        }
      }
    }

    loadData()

    return () => {
      cancelled = true
    }
  }, [isUserLoading])

  async function handleLogout() {
    const confirmed = await showConfirm('ログアウトしますか？')
    if (!confirmed) return

    try {
      await apiPost('/api/auth/logout')
    } catch {
      // ログアウトAPI失敗時もトークン破棄を行う
    } finally {
      clearToken()
      clearUser()
      navigate('/login')
    }
  }

  function handleBreakdownTask(taskTitle) {
    panels.closePanel()
    setActiveTab('chat')
    aiChat.prefillChatInput(taskTitle)
  }

  const userName = user?.name || getUserName()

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

      <DashboardColumns
        isLoading={isLoading}
        errorMessage={errorMessage}
        activeTab={activeTab}
        taskState={taskState}
        itemState={itemState}
        aiChat={aiChat}
        panels={panels}
      />

      <HomePanels
        panels={panels}
        taskState={taskState}
        itemState={itemState}
        onBreakdownTask={handleBreakdownTask}
      />
    </div>
  )
}

export default Home