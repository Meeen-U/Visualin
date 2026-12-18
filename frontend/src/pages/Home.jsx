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
  const { user, clearUser } = useUser()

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