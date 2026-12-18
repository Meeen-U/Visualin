import { Link } from 'react-router-dom'

/**
 * 今日の日付を日本語表記（例: 2026年12月18日(金)）に整形する
 * @returns {string}
 */
function formatTodayLabel() {
  return new Intl.DateTimeFormat('ja-JP', {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
    weekday: 'short',
  }).format(new Date())
}

/**
 * ホーム画面の上部ヘッダーとモバイル用表示切り替えタブバー
 * @param {object} props
 * @param {string | null} props.userName ログインユーザー名
 * @param {() => void} props.onLogout ログアウト処理
 * @param {boolean} props.showMobileTabs モバイルタブを表示するか
 * @param {'tasks' | 'items' | 'chat'} props.activeTab 選択中タブID
 * @param {(tabId: 'tasks' | 'items' | 'chat') => void} props.onTabChange タブ切り替えハンドラ
 * @param {number} props.alertCount 消耗品アラート件数
 */
function HomeHeader({
  userName,
  onLogout,
  showMobileTabs,
  activeTab,
  onTabChange,
  alertCount,
}) {
  const todayLabel = formatTodayLabel()

  const mobileTabs = [
    { id: 'tasks', label: 'タスク' },
    { id: 'items', label: '消耗品', badgeCount: alertCount },
    { id: 'chat', label: 'AIに相談' },
  ]

  return (
    <div className="sticky-top-bar">
      <header>
        <div className="header-title-group">
          <span className="header-title">家事可視化アプリ びじゅありん</span>
          <span className="header-date">{todayLabel}</span>
        </div>
        <div className="header-actions">
          {userName ? <span className="header-user">{userName} さん</span> : null}
          <Link to="/settings" className="header-settings-link">
            ⚙ 設定
          </Link>
          <a
            href="#"
            className="header-logout-link"
            onClick={(e) => {
              e.preventDefault()
              onLogout()
            }}
          >
            ログアウト
          </a>
        </div>
      </header>

      {showMobileTabs && (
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
                onClick={() => onTabChange(tab.id)}
              >
                <span>{tab.label}</span>
                {tab.badgeCount > 0 && <span className="badge">{tab.badgeCount}</span>}
              </button>
            )
          })}
        </nav>
      )}
    </div>
  )
}

export default HomeHeader
