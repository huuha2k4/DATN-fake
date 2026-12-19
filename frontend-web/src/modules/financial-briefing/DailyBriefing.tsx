import { useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { isAxiosError } from 'axios'
import {
  AlertTriangle,
  ArrowDownLeft,
  ArrowRight,
  ArrowUpRight,
  BarChart3,
  ChevronRight,
  Lightbulb,
  Minus,
  Settings,
  Sparkles,
  TrendingUp,
  Wallet,
  X,
} from 'lucide-react'
import { api } from '../core/api/api'
import { accountApi } from '../account-management/api/accountApi'
import { reportApi } from '../financial-reports/api/reportApi'
import { budgetApi, type BudgetSummaryItem } from '../budget-management/api/budgetApi'
import { transactionApi, type TransactionItem } from '../cash-flow-management/api/transactionApi'
import { FinanceIcon, resolveCategoryIconName } from '../core/components/FinanceIcon'
import finaiRobotImg from '../../assets/landing/finai_robot_transparent.png'
import './DailyBriefing.css'

type Preferences = { enabled: boolean; notifyAtEight: boolean; developmentTrigger?: boolean }
type Insight = { observation: string; alert?: string; suggestion: string; suggestedSpendVnd?: number }
type Briefing = { id: string; localDate?: string; briefingDate?: string; focus?: string; insight?: Insight; dismissed: boolean; yesterday: { income: number; expense: number } }
type DetailSnapshot = {
  availableBalance: number
  income7d: number
  expense7d: number
  net7d: number
  balanceDeltaPct: number | null
  budget: BudgetSummaryItem | null
  recentTransactions: TransactionItem[]
}

const formatVnd = new Intl.NumberFormat('vi-VN', { style: 'currency', currency: 'VND' })

function toIsoDate(d: Date): string {
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}

function formatBriefingDate(dateStr?: string): string {
  const d = dateStr ? new Date(dateStr) : new Date()
  if (Number.isNaN(d.getTime())) return new Date().toLocaleDateString('vi-VN')
  return d.toLocaleDateString('vi-VN')
}

function formatFullBriefingHeaderDate(dateStr?: string): string {
  const d = dateStr ? new Date(dateStr) : new Date()
  const target = Number.isNaN(d.getTime()) ? new Date() : d
  const weekday = target.toLocaleDateString('vi-VN', { weekday: 'long' })
  const capitalizedWeekday = weekday.charAt(0).toUpperCase() + weekday.slice(1)
  return `08:00 · ${capitalizedWeekday}, ${target.toLocaleDateString('vi-VN')}`
}

function getTimeGreeting(): string {
  const hour = new Date().getHours()
  if (hour >= 5 && hour < 11) return 'Chào buổi sáng! 👋'
  if (hour >= 11 && hour < 14) return 'Chào buổi trưa! ☀️'
  if (hour >= 14 && hour < 18) return 'Chào buổi chiều! 🌤️'
  return 'Chào buổi tối! 🌙'
}
const advice: Record<string, string> = {
  TRACK_ACTIVITY: 'Hãy rà soát xem bạn đã ghi đủ các khoản thu và chi gần đây chưa. Dữ liệu đầy đủ hơn sẽ giúp bạn lập kế hoạch sát thực tế.',
  REVIEW_SPENDING: 'Hãy xem lại các khoản chi gần đây và chọn một khoản có thể giảm hoặc hoãn.',
  PLAN_NEXT_WEEK: 'Bạn có thể dành vài phút lên kế hoạch chi tiêu tuần tới, bắt đầu với các khoản thiết yếu.',
  BUILD_BUFFER: 'Bạn có thể cân nhắc dành một phần dòng tiền dương cho quỹ dự phòng sau khi kiểm tra các khoản sắp đến hạn.',
}

export function DailyBriefing() {
  const [prefs, setPrefs] = useState<Preferences>()
  const [briefing, setBriefing] = useState<Briefing>()
  const [open, setOpen] = useState(false)
  const [previewOpen, setPreviewOpen] = useState(false)
  const [showSettings, setShowSettings] = useState(false)
  const [snapshot, setSnapshot] = useState<DetailSnapshot | null>(null)
  const [snapshotLoading, setSnapshotLoading] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const dialogRef = useRef<HTMLDialogElement>(null)
  const location = useLocation()
  const navigate = useNavigate()

  useEffect(() => {
    if (!open) return
    const dialog = dialogRef.current
    if (!dialog) return
    dialog.showModal()
    return () => dialog.close()
  }, [open])

  useEffect(() => {
    let current = true
    const load = async () => {
      try {
        const [{ data: settings }, { data }] = await Promise.all([
          api.get<Preferences>('/financial-briefings/preferences'),
          api.get<Briefing>('/financial-briefings/today'),
        ])
        if (!current) return
        setPrefs(settings)
        setBriefing(data?.id ? data : undefined)
        window.dispatchEvent(new CustomEvent('finora:briefing-badge', { detail: Boolean(data?.id && !data.dismissed) }))
        const fromInbox = new URLSearchParams(location.search).get('briefing') === 'today'
        if (fromInbox) setOpen(true)
        else if (data?.id && !data.dismissed) setPreviewOpen(true)
      } catch {
        // The service is optional for local and legacy deployments.
      }
    }
    void load()
    window.addEventListener('focus', load)
    const handleOpen = () => {
      setPreviewOpen(false)
      setShowSettings(false)
      setOpen(true)
    }
    window.addEventListener('finora:open-briefing', handleOpen)
    return () => {
      current = false
      window.removeEventListener('focus', load)
      window.removeEventListener('finora:open-briefing', handleOpen)
    }
  }, [location.search])

  useEffect(() => {
    if (!open) return
    let active = true
    const loadSnapshot = async () => {
      setSnapshotLoading(true)
      const now = new Date()
      const sevenDaysAgo = new Date(now)
      sevenDaysAgo.setDate(now.getDate() - 6)
      const fromDate = toIsoDate(sevenDaysAgo)
      const toDate = toIsoDate(now)

      const [accSummaryRes, reportRes, budgetRes, txRes] = await Promise.allSettled([
        accountApi.getSummary('VND'),
        reportApi.getSummary({ fromDate, toDate }),
        budgetApi.getBudgets({ year: now.getFullYear(), month: now.getMonth() + 1 }),
        transactionApi.getTransactions({ page: 1, pageSize: 5, sortBy: 'transaction_date', sortOrder: 'desc' }),
      ])
      if (!active) return

      const availableBalance = accSummaryRes.status === 'fulfilled'
        ? Number(accSummaryRes.value?.summary?.totalAssets ?? 0)
        : 0
      const income7d = reportRes.status === 'fulfilled'
        ? Number(reportRes.value?.summary?.totalIncome ?? 0)
        : (briefing?.yesterday.income ?? 0)
      const expense7d = reportRes.status === 'fulfilled'
        ? Number(reportRes.value?.summary?.totalExpense ?? 0)
        : (briefing?.yesterday.expense ?? 0)
      const net7d = reportRes.status === 'fulfilled'
        ? Number(reportRes.value?.summary?.walletNetCashFlow ?? (income7d - expense7d))
        : (income7d - expense7d)
      const prevBalance = availableBalance - net7d
      const balanceDeltaPct = prevBalance > 0 ? (net7d / prevBalance) * 100 : null
      const budget = budgetRes.status === 'fulfilled' && budgetRes.value?.budgets?.length
        ? budgetRes.value.budgets[0]
        : null
      const recentTransactions = txRes.status === 'fulfilled' && Array.isArray(txRes.value?.transactions)
        ? txRes.value.transactions.slice(0, 5)
        : []

      setSnapshot({
        availableBalance,
        income7d,
        expense7d,
        net7d,
        balanceDeltaPct,
        budget,
        recentTransactions,
      })
      setSnapshotLoading(false)
    }
    void loadSnapshot()
    return () => { active = false }
  }, [open, briefing?.id])

  async function save(settings: Preferences) {
    setBusy(true)
    setError('')
    try {
      const { data } = await api.put<Preferences>('/financial-briefings/preferences', settings)
      setPrefs(data)
      if (!data.enabled) setBriefing(undefined)
    } catch { setError('Chưa lưu được cài đặt. Bạn thử lại nhé.') }
    finally { setBusy(false) }
  }

  async function dismiss(ask: boolean) {
    setBusy(true)
    setError('')
    try {
      if (briefing && !briefing.dismissed) {
        await api.put(`/financial-briefings/${briefing.id}/dismissal`)
        setBriefing({ ...briefing, dismissed: true })
      }
      setOpen(false)
      if (ask && briefing) navigate('/ai-assistant', { state: { briefingFocus: briefing.id } })
      else if (new URLSearchParams(location.search).get('briefing') === 'today') navigate(location.pathname, { replace: true })
    } catch { setError('Chưa lưu được thao tác. Bạn thử lại nhé.') }
    finally { setBusy(false) }
  }

  async function generate() {
    setBusy(true)
    setError('')
    try {
      const { data } = await api.post<Briefing>('/financial-briefings/development/generate')
      setBriefing(data)
    } catch (error) {
      const status = isAxiosError(error) ? error.response?.status : undefined
      setError(status === 503 ? 'Dịch vụ AI đang tạm gián đoạn.'
        : status === 502 ? 'FinAI chưa đọc được nội dung bản tin.'
        : 'Chưa tạo được bản tin thử. Hãy kiểm tra trạng thái bản tin hôm nay.')
    }
    finally { setBusy(false) }
  }

  if (!prefs) return null
  const isDashboard = location.pathname === '/dashboard' || location.pathname === '/'
  const hasUnread = Boolean(briefing && !briefing.dismissed)
  const showFloatingCard = isDashboard && previewOpen && !open
  const firstSuggestion = briefing?.insight?.suggestion
    ?.split('\n')
    .map(line => line.trim())
    .find(Boolean)

  return <>
    {showFloatingCard && (
      <aside className="daily-briefing-card" aria-label="Bản tin tài chính hôm nay">
        <header className="daily-briefing-card-header">
          <div className="daily-briefing-card-title">
            <Sparkles size={16} className="daily-briefing-card-spark" />
            <span>Bản tin tài chính hôm nay</span>
          </div>
          <div className="daily-briefing-card-meta">
            <span>08:00 · {formatBriefingDate(briefing?.localDate || briefing?.briefingDate)}</span>
            <button type="button" className="daily-briefing-icon-btn" onClick={() => setPreviewOpen(false)} aria-label="Thu gọn bản tin">
              <Minus size={15} />
            </button>
            <button
              type="button"
              className="daily-briefing-icon-btn"
              disabled={busy}
              onClick={() => {
                setPreviewOpen(false)
                if (hasUnread) void dismiss(false)
              }}
              aria-label="Đóng bản tin hôm nay"
            >
              <X size={15} />
            </button>
          </div>
        </header>

        <div className="daily-briefing-card-body">
          {briefing ? (
            <>
              {(briefing.insight?.alert || briefing.insight?.observation || briefing.focus) && (
                <div className={`daily-briefing-highlight ${briefing.insight?.alert ? 'is-alert' : ''}`}>
                  <BarChart3 size={18} className="daily-briefing-highlight-icon" />
                  <div>
                    <strong>{briefing.insight?.alert ? 'Lưu ý tài chính' : 'Tóm tắt hôm nay'}</strong>
                    <p>{briefing.insight?.alert || briefing.insight?.observation || (briefing.focus ? advice[briefing.focus] : '')}</p>
                  </div>
                </div>
              )}

              {firstSuggestion && (
                <div className="daily-briefing-highlight is-suggestion">
                  <Lightbulb size={18} className="daily-briefing-highlight-icon" />
                  <div>
                    <strong>Gợi ý hôm nay</strong>
                    <p>{firstSuggestion}</p>
                  </div>
                </div>
              )}
            </>
          ) : (
            <div className="daily-briefing-highlight">
              <BarChart3 size={18} className="daily-briefing-highlight-icon" />
              <div>
                <strong>{prefs.enabled ? 'Chưa có bản tin hôm nay' : 'Bản tin hằng ngày đang tắt'}</strong>
                <p>
                  {prefs.enabled
                    ? 'Bản tin được tổng hợp tự động lúc 08:00 mỗi sáng. Bạn vẫn có thể xem tóm tắt tài chính chi tiết ngay bây giờ.'
                    : 'Bật bản tin hằng ngày trong phần chi tiết để nhận gợi ý tài chính lúc 08:00 mỗi sáng.'}
                </p>
              </div>
            </div>
          )}
        </div>

        <footer className="daily-briefing-card-footer">
          <button type="button" className="daily-briefing-detail-btn" onClick={() => { setError(''); setOpen(true) }}>
            <span>Xem bản tin chi tiết</span>
            <ArrowRight size={15} />
          </button>
        </footer>
      </aside>
    )}
    {open && <dialog ref={dialogRef} aria-labelledby="daily-briefing-title" className="daily-briefing-dialog"
      onCancel={event => { event.preventDefault(); if (!busy) void dismiss(false) }}>
      <header className="db-modal-header">
        <div className="db-modal-header-left">
          <div className="db-modal-logo">
            <Sparkles size={20} />
          </div>
          <div>
            <h2 id="daily-briefing-title">Bản tin tài chính hôm nay</h2>
            <p className="db-modal-subtitle">{formatFullBriefingHeaderDate(briefing?.localDate || briefing?.briefingDate)}</p>
          </div>
        </div>
        <div className="db-modal-header-actions">
          <button type="button" className="db-modal-icon-btn" onClick={() => setShowSettings(prev => !prev)} title="Cài đặt bản tin" aria-label="Cài đặt bản tin">
            <Settings size={18} />
          </button>
          {briefing && (
            <button type="button" className="db-modal-icon-btn" disabled={busy} onClick={() => void dismiss(true)} title="Hỏi FinAI về bản tin này" aria-label="Mở FinAI">
              <Sparkles size={18} />
            </button>
          )}
          <button type="button" className="db-modal-icon-btn" disabled={busy} onClick={() => void dismiss(false)} aria-label="Đóng bản tin">
            <X size={18} />
          </button>
        </div>
      </header>

      {showSettings && (
        <div className="db-modal-settings-bar">
          <label><input type="checkbox" disabled={busy} checked={prefs.enabled}
            onChange={event => void save({ enabled: event.target.checked, notifyAtEight: prefs.notifyAtEight })} /> Bật bản tin hằng ngày</label>
          <label><input type="checkbox" disabled={busy || !prefs.enabled} checked={prefs.notifyAtEight}
            onChange={event => void save({ ...prefs, notifyAtEight: event.target.checked })} /> Thông báo lúc 08:00</label>
          {prefs.developmentTrigger && !briefing && (
            <button type="button" className="db-modal-secondary-btn" disabled={busy || !prefs.enabled} onClick={() => void generate()}>
              Tạo bản tin thử ngay
            </button>
          )}
        </div>
      )}

      <div className="db-modal-grid">
        <div className="db-modal-col-left">
          <div className="db-greeting-banner">
            <img src={finaiRobotImg} alt="FinAI" className="db-greeting-robot" />
            <div>
              <h3>{getTimeGreeting()}</h3>
              <p>Dưới đây là tổng quan tài chính của bạn và những gợi ý quan trọng cho hôm nay.</p>
            </div>
          </div>

          <section className="db-section">
            <div className="db-section-heading">
              <Wallet size={16} />
              <span>Tóm tắt nhanh</span>
            </div>
            <div className="db-kpi-grid">
              <div className="db-kpi-card">
                <div className="db-kpi-icon is-green"><Wallet size={15} /></div>
                <span className="db-kpi-label">Số dư khả dụng</span>
                <strong className="db-kpi-value">
                  {snapshotLoading && !snapshot ? '…' : formatVnd.format(snapshot?.availableBalance ?? 0)}
                </strong>
                <span className={`db-kpi-sub ${snapshot?.balanceDeltaPct != null && snapshot.balanceDeltaPct >= 0 ? 'is-up' : ''}`}>
                  {snapshot?.balanceDeltaPct != null
                    ? `${snapshot.balanceDeltaPct >= 0 ? '↑ +' : '↓ '}${snapshot.balanceDeltaPct.toFixed(1)}% so với 7 ngày trước`
                    : 'Tổng số dư các ví'}
                </span>
              </div>

              <div className="db-kpi-card">
                <div className="db-kpi-icon is-green"><ArrowDownLeft size={15} /></div>
                <span className="db-kpi-label">Thu nhập</span>
                <strong className="db-kpi-value">
                  {snapshotLoading && !snapshot ? '…' : formatVnd.format(snapshot?.income7d ?? briefing?.yesterday.income ?? 0)}
                </strong>
                <span className="db-kpi-sub">(7 ngày gần nhất)</span>
              </div>

              <div className="db-kpi-card">
                <div className="db-kpi-icon is-red"><ArrowUpRight size={15} /></div>
                <span className="db-kpi-label">Chi tiêu</span>
                <strong className="db-kpi-value">
                  {snapshotLoading && !snapshot ? '…' : formatVnd.format(snapshot?.expense7d ?? briefing?.yesterday.expense ?? 0)}
                </strong>
                <span className="db-kpi-sub">(7 ngày gần nhất)</span>
              </div>

              <div className="db-kpi-card">
                <div className="db-kpi-icon is-green"><TrendingUp size={15} /></div>
                <span className="db-kpi-label">Chênh lệch</span>
                <strong className={`db-kpi-value ${(snapshot?.net7d ?? 0) >= 0 ? 'is-positive' : 'is-negative'}`}>
                  {snapshotLoading && !snapshot
                    ? '…'
                    : `${(snapshot?.net7d ?? 0) >= 0 ? '+' : ''}${formatVnd.format(snapshot?.net7d ?? 0)}`}
                </strong>
                <span className="db-kpi-sub">(7 ngày gần nhất)</span>
              </div>
            </div>
          </section>

          <section className="db-section">
            <div className="db-section-heading">
              <Sparkles size={16} />
              <span>Những điểm cần chú ý hôm nay</span>
            </div>
            {briefing ? (
              <div className="db-insights-stack">
                {(briefing.insight?.alert || briefing.insight?.observation || briefing.focus) && (
                  <button
                    type="button"
                    className={`db-insight-row ${briefing.insight?.alert ? 'is-alert' : ''}`}
                    onClick={() => void dismiss(true)}
                  >
                    <div className="db-insight-icon is-amber"><BarChart3 size={18} /></div>
                    <div className="db-insight-content">
                      <strong>{briefing.insight?.alert ? 'Lưu ý ngân sách & chi tiêu' : 'Tổng quan hôm nay'}</strong>
                      <p>{briefing.insight?.alert || briefing.insight?.observation || (briefing.focus ? advice[briefing.focus] : '')}</p>
                    </div>
                    <ChevronRight size={16} className="db-insight-chevron" />
                  </button>
                )}

                {briefing.insight?.suggestion && (
                  <button
                    type="button"
                    className="db-insight-row is-suggestion"
                    onClick={() => void dismiss(true)}
                  >
                    <div className="db-insight-icon is-yellow"><Lightbulb size={18} /></div>
                    <div className="db-insight-content">
                      <strong>Gợi ý cho bạn</strong>
                      <p>{briefing.insight.suggestion}</p>
                      {briefing.insight.suggestedSpendVnd != null && (
                        <span className="db-insight-tag">
                          Gợi ý chi hôm nay: {formatVnd.format(briefing.insight.suggestedSpendVnd)}
                        </span>
                      )}
                    </div>
                    <ChevronRight size={16} className="db-insight-chevron" />
                  </button>
                )}
              </div>
            ) : (
              <div className="db-empty-briefing">
                <p>{prefs.enabled ? 'Bản tin hôm nay chưa có.' : 'Bật bản tin để xem tóm tắt thu chi và gợi ý mỗi ngày.'}</p>
                {prefs.developmentTrigger && (
                  <button type="button" className="daily-briefing-primary" disabled={busy || !prefs.enabled} onClick={() => void generate()}>
                    Tạo bản tin thử ngay
                  </button>
                )}
              </div>
            )}
          </section>
        </div>

        <div className="db-modal-col-right">
          <section className="db-panel-card">
            <div className="db-section-heading">
              <BarChart3 size={16} />
              <span>Ngân sách tháng này</span>
            </div>
            {snapshot?.budget ? (() => {
              const b = snapshot.budget
              const pct = Math.round(b.percentageUsed || 0)
              const clampedPct = Math.min(100, Math.max(0, pct))
              const exceeded = b.spentAmount > b.totalAmount
              const overAmount = b.spentAmount - b.totalAmount
              const ringColor = exceeded ? '#ef4444' : pct >= 80 ? '#f59e0b' : '#08744f'
              return (
                <>
                  <div className="db-budget-row">
                    <div
                      className="db-budget-ring"
                      style={{
                        background: `conic-gradient(${ringColor} ${clampedPct * 3.6}deg, #e5e7eb ${clampedPct * 3.6}deg 360deg)`,
                      }}
                    >
                      <div className="db-budget-ring-inner">
                        <strong>{pct}%</strong>
                        <span>Đã sử dụng</span>
                      </div>
                    </div>
                    <div className="db-budget-stats">
                      <div>
                        <span className="db-dot" style={{ background: ringColor }} />
                        <span className="db-stat-label">Đã chi</span>
                        <strong>{formatVnd.format(b.spentAmount)}</strong>
                      </div>
                      <div>
                        <span className="db-dot is-muted" />
                        <span className="db-stat-label">Hạn mức</span>
                        <strong>{formatVnd.format(b.totalAmount)}</strong>
                      </div>
                    </div>
                  </div>
                  {exceeded && (
                    <div className="db-budget-alert">
                      <AlertTriangle size={15} />
                      <span>Đã vượt hạn mức {formatVnd.format(overAmount)} ({pct - 100}%).</span>
                    </div>
                  )}
                </>
              )
            })() : (
              <p className="db-panel-empty">Chưa thiết lập ngân sách cho tháng này.</p>
            )}
          </section>

          <section className="db-panel-card">
            <div className="db-panel-header">
              <div className="db-section-heading">
                <Wallet size={16} />
                <span>Giao dịch gần đây</span>
              </div>
              <button
                type="button"
                className="db-link-btn"
                onClick={() => {
                  setOpen(false)
                  navigate('/transactions')
                }}
              >
                <span>Xem tất cả</span>
                <ArrowRight size={14} />
              </button>
            </div>
            {snapshot?.recentTransactions?.length ? (
              <ul className="db-tx-list">
                {snapshot.recentTransactions.map(tx => {
                  const isIncome = tx.transactionType === 'INCOME'
                  const iconName = resolveCategoryIconName(tx.category?.icon, tx.transactionType, tx.category?.name)
                  return (
                    <li key={tx.id} className="db-tx-item">
                      <div className={`db-tx-icon ${isIncome ? 'is-income' : 'is-expense'}`}>
                        <FinanceIcon name={iconName} size={16} />
                      </div>
                      <div className="db-tx-info">
                        <strong>{tx.category?.name || tx.description || 'Giao dịch'}</strong>
                        <span>{formatBriefingDate(tx.transactionDate)}</span>
                      </div>
                      <strong className={`db-tx-amount ${isIncome ? 'is-income' : 'is-expense'}`}>
                        {isIncome ? '+' : '-'}{formatVnd.format(tx.amount)}
                      </strong>
                    </li>
                  )
                })}
              </ul>
            ) : (
              <p className="db-panel-empty">Chưa có giao dịch gần đây.</p>
            )}
          </section>

          <footer className="daily-briefing-actions">
            <button type="button" disabled={busy} onClick={() => void dismiss(false)}>
              {briefing && !briefing.dismissed ? 'Bỏ qua hôm nay' : 'Đóng'}
            </button>
            {briefing && (
              <button type="button" className="daily-briefing-primary" disabled={busy} onClick={() => void dismiss(true)}>
                Hỏi FinAI chi tiết
              </button>
            )}
          </footer>
        </div>
      </div>

      {error && <p role="alert" className="db-modal-error">{error}</p>}
    </dialog>}
  </>
}
