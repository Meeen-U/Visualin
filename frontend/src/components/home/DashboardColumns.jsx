import TaskColumn from './TaskColumn'
import ItemColumn from './ItemColumn'
import AiChatColumn from './AiChatColumn'

/**
 * ホーム画面のメインコンテンツ領域（読み込み・エラー表示および3カラム構成）
 * @param {object} props
 * @param {boolean} props.isLoading 初期データ読み込み中かどうか
 * @param {string} props.errorMessage 初期読み込み時のエラーメッセージ
 * @param {'tasks' | 'items' | 'chat'} props.activeTab モバイル表示時のアクティブタブ
 * @param {ReturnType<import('../../hooks/useTasks').default>} props.taskState タスク管理フックの戻り値
 * @param {ReturnType<import('../../hooks/useItems').default>} props.itemState 消耗品管理フックの戻り値
 * @param {ReturnType<import('../../hooks/useAiChat').default>} props.aiChat AIチャット管理フックの戻り値
 * @param {ReturnType<import('../../hooks/useHomePanels').default>} props.panels パネル開閉・選択状態フックの戻り値
 */
function DashboardColumns({
  isLoading,
  errorMessage,
  activeTab,
  taskState,
  itemState,
  aiChat,
  panels,
}) {
  return (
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
  )
}

export default DashboardColumns
