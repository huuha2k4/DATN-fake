import React, { useEffect, useState } from 'react';
import { AppState, Modal, Pressable, ScrollView, StyleSheet, Switch, Text, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import {
  ArrowDown,
  ArrowUp,
  BarChart3,
  Bell,
  Calendar,
  ChevronRight,
  Clock,
  Newspaper,
  Sparkles,
  Target,
  X,
} from 'lucide-react-native';
import { API_BASE_URL, authFetch } from '../../auth/api/authApi';
import { useAppTheme } from '../../../context/ThemeContext';

type Preferences = { enabled: boolean; notifyAtEight: boolean; developmentTrigger?: boolean };
type Insight = { observation: string; alert?: string; suggestion: string; suggestedSpendVnd?: number };
type Briefing = {
  id: string;
  focus?: string;
  insight?: Insight;
  dismissed: boolean;
  yesterday: { income: number; expense: number };
};
type SevenDayTotals = { income: number; expense: number };

const formatVnd = new Intl.NumberFormat('vi-VN');
const formatMoney = (value: number) => `${formatVnd.format(Math.round(value || 0))} đ`;

const url = `${API_BASE_URL}/financial-briefings`;
const advice: Record<string, string> = {
  TRACK_ACTIVITY: 'Hãy rà soát xem bạn đã ghi đủ các khoản thu và chi gần đây chưa.',
  REVIEW_SPENDING: 'Hãy xem lại các khoản chi gần đây và chọn một khoản có thể giảm hoặc hoãn.',
  PLAN_NEXT_WEEK: 'Bạn có thể lên kế hoạch chi tiêu tuần tới, bắt đầu với các khoản thiết yếu.',
  BUILD_BUFFER: 'Cân nhắc dành một phần dòng tiền dương cho quỹ dự phòng sau khi kiểm tra các khoản sắp đến hạn.',
};

function toIsoDate(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

export function DailyBriefing({
  onChat,
  onClose,
  showEntry,
  notificationOpen,
  onUnreadChange,
}: {
  onChat: () => void;
  onClose: () => void;
  showEntry: boolean;
  notificationOpen: boolean;
  onUnreadChange?: (hasUnread: boolean) => void;
}) {
  const { isDark, colors: themeColors } = useAppTheme();
  const [prefs, setPrefs] = useState<Preferences>();
  const [briefing, setBriefing] = useState<Briefing>();
  const [sevenDays, setSevenDays] = useState<SevenDayTotals | null>(null);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let current = true;
    const load = async () => {
      try {
        const end = new Date();
        const start = new Date();
        start.setDate(end.getDate() - 6);
        const [preferences, today, summaryRes] = await Promise.all([
          authFetch(`${url}/preferences`),
          authFetch(`${url}/today`),
          authFetch(`${API_BASE_URL}/transactions/summary?fromDate=${toIsoDate(start)}&toDate=${toIsoDate(end)}`).catch(
            () => null,
          ),
        ]);
        if (!preferences.ok) return;
        const settings: Preferences = await preferences.json();
        const result: Briefing | undefined = today.ok && today.status !== 204 ? await today.json() : undefined;
        let totals: SevenDayTotals | null = null;
        if (summaryRes && summaryRes.ok) {
          const summaryJson = await summaryRes.json();
          totals = {
            income: Number(summaryJson?.totalIncome ?? 0),
            expense: Number(summaryJson?.totalExpense ?? 0),
          };
        }
        if (!current) return;
        setPrefs(settings);
        setBriefing(result);
        setSevenDays(totals);
        onUnreadChange?.(Boolean(result && !result.dismissed));
        if (notificationOpen || (result && !result.dismissed)) setOpen(true);
      } catch {
        // Optional service on legacy deployments.
      }
    };
    void load();
    const subscription = AppState.addEventListener('change', (state) => {
      if (state === 'active') void load();
    });
    return () => {
      current = false;
      subscription.remove();
    };
  }, [notificationOpen]);

  async function save(settings: Preferences) {
    setBusy(true);
    setError('');
    try {
      const response = await authFetch(`${url}/preferences`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(settings),
      });
      if (!response.ok) throw new Error();
      const saved: Preferences = await response.json();
      setPrefs(saved);
      if (!saved.enabled) setBriefing(undefined);
    } catch {
      setError('Chưa lưu được cài đặt. Bạn thử lại nhé.');
    } finally {
      setBusy(false);
    }
  }

  async function close(ask: boolean) {
    setBusy(true);
    setError('');
    try {
      if (briefing && !briefing.dismissed) {
        const result = await authFetch(`${url}/${briefing.id}/dismissal`, { method: 'PUT' });
        if (!result.ok) throw new Error();
        setBriefing({ ...briefing, dismissed: true });
        onUnreadChange?.(false);
      }
      setOpen(false);
      onClose();
      if (ask) onChat();
    } catch {
      setError('Chưa lưu được thao tác. Bạn thử lại nhé.');
    } finally {
      setBusy(false);
    }
  }

  async function generate() {
    setBusy(true);
    setError('');
    try {
      const response = await authFetch(`${url}/development/generate`, { method: 'POST' });
      if (!response.ok) {
        setError(
          response.status === 503
            ? 'Dịch vụ AI đang tạm gián đoạn.'
            : response.status === 502
              ? 'FinAI chưa đọc được nội dung bản tin.'
              : 'Chưa tạo được bản tin thử. Hãy kiểm tra trạng thái bản tin hôm nay.',
        );
        return;
      }
      setBriefing(await response.json());
    } catch {
      setError('Chưa tạo được bản tin thử. Hãy kiểm tra trạng thái bản tin hôm nay.');
    } finally {
      setBusy(false);
    }
  }

  if (!prefs) return null;

  const suggestionText = briefing?.insight
    ? [briefing.insight.suggestion, briefing.insight.observation].filter(Boolean).join(' ')
    : briefing?.focus
      ? advice[briefing.focus]
      : prefs.enabled
        ? 'Bản tin hôm nay chưa có. Nhấn Tạo bản tin thử hoặc quay lại vào 08:00 sáng mai.'
        : 'Bật bản tin để xem tóm tắt thu chi và gợi ý mỗi ngày.';

  return (
    <>
      <Modal visible={open} transparent animationType="fade" onRequestClose={() => { if (!busy) void close(false); }}>
        <View style={styles.scrim}>
          <View
            accessibilityViewIsModal
            style={[styles.card, { backgroundColor: isDark ? themeColors.surface : '#FFFFFF' }]}
          >
            {/* Soft top-right emerald decorative glow */}
            <LinearGradient
              colors={isDark ? ['rgba(16,185,129,0.16)', 'rgba(16,185,129,0)'] : ['rgba(167,243,208,0.45)', 'rgba(255,255,255,0)']}
              start={{ x: 1, y: 0 }}
              end={{ x: 0.25, y: 0.85 }}
              style={styles.cornerGlow}
              pointerEvents="none"
            />

            <View style={[styles.grabber, isDark && { backgroundColor: '#334155' }]} />

            {/* Header */}
            <View style={styles.headerRow}>
              <View style={[styles.headerIconBox, isDark && { backgroundColor: 'rgba(16,185,129,0.16)' }]}>
                <Newspaper size={22} color="#007F53" />
              </View>
              <View style={styles.headerTextWrap}>
                <Text accessibilityRole="header" style={[styles.heading, { color: themeColors.textPrimary }]}>
                  Bản tin tài chính hôm nay
                </Text>
                <Text style={[styles.subHeading, { color: themeColors.textSecondary }]}>
                  Tóm tắt hoạt động và gợi ý cho bạn
                </Text>
              </View>
              <Pressable
                accessibilityRole="button"
                accessibilityLabel="Đóng bản tin"
                disabled={busy}
                onPress={() => void close(false)}
                style={[styles.closeCircle, isDark && { backgroundColor: '#1E293B' }]}
              >
                <X size={18} color={isDark ? '#CBD5E1' : '#334155'} />
              </Pressable>
            </View>

            <ScrollView style={styles.scroll} contentContainerStyle={styles.content} showsVerticalScrollIndicator={false}>
              {/* 2 KPI Cards: Thu hôm qua / Chi hôm qua */}
              {briefing && (
                <View style={styles.kpiRow}>
                  <View style={[styles.kpiCard, styles.kpiIncomeCard, isDark && styles.kpiIncomeCardDark]}>
                    <View style={[styles.kpiCircle, styles.kpiIncomeCircle]}>
                      <ArrowDown size={17} color="#059669" />
                    </View>
                    <View style={styles.kpiCopy}>
                      <Text style={[styles.kpiLabel, { color: themeColors.textSecondary }]}>Thu hôm qua</Text>
                      <Text style={[styles.kpiAmount, { color: '#059669' }]}>
                        {formatMoney(briefing.yesterday.income)}
                      </Text>
                    </View>
                  </View>

                  <View style={[styles.kpiCard, styles.kpiExpenseCard, isDark && styles.kpiExpenseCardDark]}>
                    <View style={[styles.kpiCircle, styles.kpiExpenseCircle]}>
                      <ArrowUp size={17} color="#DC2626" />
                    </View>
                    <View style={styles.kpiCopy}>
                      <Text style={[styles.kpiLabel, { color: themeColors.textSecondary }]}>Chi hôm qua</Text>
                      <Text style={[styles.kpiAmount, { color: '#DC2626' }]}>
                        {formatMoney(briefing.yesterday.expense)}
                      </Text>
                    </View>
                  </View>
                </View>
              )}

              {/* Trong 7 ngày gần nhất */}
              {sevenDays && (
                <View
                  style={[
                    styles.weekStrip,
                    isDark && { backgroundColor: '#111827', borderColor: '#1E293B' },
                  ]}
                >
                  <View style={[styles.weekIconCircle, isDark && { backgroundColor: 'rgba(16,185,129,0.16)' }]}>
                    <Calendar size={17} color="#059669" />
                  </View>
                  <View style={styles.weekCopy}>
                    <Text style={[styles.weekTitle, { color: themeColors.textPrimary }]}>Trong 7 ngày gần nhất</Text>
                    <Text style={[styles.weekSub, { color: themeColors.textSecondary }]}>
                      Thu: <Text style={styles.weekBold}>{formatMoney(sevenDays.income)}</Text>
                      {'  •  '}
                      Chi: <Text style={styles.weekBold}>{formatMoney(sevenDays.expense)}</Text>
                    </Text>
                  </View>
                  <BarChart3 size={20} color="#059669" />
                </View>
              )}

              {/* Gợi ý hôm nay */}
              <Pressable
                onPress={() => void close(true)}
                disabled={busy}
                style={[styles.insightCard, isDark && styles.insightCardDark]}
              >
                <View style={styles.insightHeader}>
                  <View style={styles.insightTitleRow}>
                    <Sparkles size={17} color="#059669" />
                    <Text style={[styles.insightTitle, { color: themeColors.textPrimary }]}>Gợi ý hôm nay</Text>
                  </View>
                  <ChevronRight size={17} color={themeColors.textSecondary} />
                </View>

                <View style={styles.insightBodyRow}>
                  <View style={styles.insightTextCol}>
                    <Text style={[styles.insightBody, { color: isDark ? '#CBD5E1' : '#334155' }]}>
                      {suggestionText}
                    </Text>
                    {!!briefing?.insight?.alert && (
                      <Text style={[styles.insightAlert, isDark && { color: '#FDBA74' }]}>
                        Lưu ý: {briefing.insight.alert}
                      </Text>
                    )}
                    {briefing?.insight?.suggestedSpendVnd != null && (
                      <Text style={[styles.insightSuggestAmount, { color: '#059669' }]}>
                        Mức chi đề xuất: {formatMoney(briefing.insight.suggestedSpendVnd)}
                      </Text>
                    )}
                  </View>
                  <View style={[styles.insightBadge, isDark && { backgroundColor: 'rgba(16,185,129,0.16)' }]}>
                    <Target size={32} color="#059669" />
                  </View>
                </View>
              </Pressable>

              {/* Settings rows */}
              <View style={[styles.settingRow, isDark && { backgroundColor: '#111827', borderColor: '#1E293B' }]}>
                <View style={styles.settingLeft}>
                  <Bell size={18} color={themeColors.textSecondary} />
                  <Text style={[styles.settingLabel, { color: themeColors.textPrimary }]}>Bật bản tin hằng ngày</Text>
                </View>
                <Switch
                  accessibilityLabel="Bật bản tin hằng ngày"
                  disabled={busy}
                  value={prefs.enabled}
                  trackColor={{ false: '#CBD5E1', true: '#10B981' }}
                  thumbColor="#FFFFFF"
                  onValueChange={(enabled) => void save({ ...prefs, enabled })}
                />
              </View>

              <View style={[styles.settingRow, isDark && { backgroundColor: '#111827', borderColor: '#1E293B' }]}>
                <View style={styles.settingLeft}>
                  <Clock size={18} color={themeColors.textSecondary} />
                  <Text style={[styles.settingLabel, { color: themeColors.textPrimary }]}>Thông báo lúc 08:00</Text>
                </View>
                <Switch
                  accessibilityLabel="Thông báo lúc 08:00"
                  disabled={busy || !prefs.enabled}
                  value={prefs.notifyAtEight}
                  trackColor={{ false: '#CBD5E1', true: '#10B981' }}
                  thumbColor="#FFFFFF"
                  onValueChange={(notifyAtEight) => void save({ ...prefs, notifyAtEight })}
                />
              </View>

              {!!error && (
                <Text accessibilityRole="alert" style={styles.errorText}>
                  {error}
                </Text>
              )}

              {prefs.developmentTrigger && !briefing && (
                <Pressable
                  accessibilityRole="button"
                  disabled={busy || !prefs.enabled}
                  style={[styles.devBtn, (busy || !prefs.enabled) && styles.disabled]}
                  onPress={() => void generate()}
                >
                  <Text style={styles.devBtnText}>Tạo bản tin thử ngay</Text>
                </Pressable>
              )}
            </ScrollView>

            {/* Bottom Actions */}
            <View style={styles.actionsRow}>
              <Pressable
                accessibilityRole="button"
                disabled={busy}
                style={[styles.btnClose, isDark && { backgroundColor: '#1E293B' }, busy && styles.disabled]}
                onPress={() => void close(false)}
              >
                <Text style={[styles.btnCloseText, { color: themeColors.textPrimary }]}>Đóng</Text>
              </Pressable>

              <Pressable
                accessibilityRole="button"
                disabled={busy}
                style={[styles.btnFinAi, busy && styles.disabled]}
                onPress={() => void close(true)}
              >
                <Sparkles size={17} color="#FFFFFF" />
                <Text style={styles.btnFinAiText}>Mở FinAI</Text>
                <ChevronRight size={17} color="#FFFFFF" />
              </Pressable>
            </View>
          </View>
        </View>
      </Modal>
    </>
  );
}

const styles = StyleSheet.create({
  entry: {
    marginHorizontal: 16,
    marginTop: 12,
    paddingHorizontal: 14,
    paddingVertical: 12,
    borderRadius: 16,
    borderWidth: 1,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
  },
  entryIconBox: {
    width: 38,
    height: 38,
    borderRadius: 12,
    backgroundColor: '#ECFDF5',
    alignItems: 'center',
    justifyContent: 'center',
  },
  entryCopy: {
    flex: 1,
    gap: 2,
  },
  entryTitle: {
    fontSize: 14,
    fontWeight: '700',
  },
  entrySub: {
    fontSize: 12,
  },
  scrim: {
    flex: 1,
    paddingHorizontal: 14,
    paddingVertical: 20,
    justifyContent: 'center',
    backgroundColor: 'rgba(15, 23, 42, 0.45)',
  },
  card: {
    maxHeight: '92%',
    borderRadius: 26,
    paddingHorizontal: 18,
    paddingTop: 10,
    paddingBottom: 18,
    overflow: 'hidden',
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 12 },
    shadowOpacity: 0.18,
    shadowRadius: 24,
    elevation: 18,
  },
  cornerGlow: {
    position: 'absolute',
    top: 0,
    right: 0,
    width: 220,
    height: 120,
  },
  grabber: {
    width: 38,
    height: 4,
    borderRadius: 2,
    backgroundColor: '#CBD5E1',
    alignSelf: 'center',
    marginBottom: 14,
  },
  headerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    marginBottom: 16,
  },
  headerIconBox: {
    width: 44,
    height: 44,
    borderRadius: 14,
    backgroundColor: '#ECFDF5',
    alignItems: 'center',
    justifyContent: 'center',
  },
  headerTextWrap: {
    flex: 1,
    gap: 2,
  },
  heading: {
    fontSize: 18,
    fontWeight: '800',
    letterSpacing: -0.3,
  },
  subHeading: {
    fontSize: 12.5,
  },
  closeCircle: {
    width: 34,
    height: 34,
    borderRadius: 17,
    backgroundColor: '#F1F5F9',
    alignItems: 'center',
    justifyContent: 'center',
  },
  scroll: {
    flexShrink: 1,
  },
  content: {
    gap: 10,
    paddingBottom: 6,
  },
  kpiRow: {
    flexDirection: 'row',
    gap: 10,
  },
  kpiCard: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    padding: 12,
    borderRadius: 16,
  },
  kpiIncomeCard: {
    backgroundColor: '#F0FDF4',
  },
  kpiIncomeCardDark: {
    backgroundColor: 'rgba(16, 185, 129, 0.14)',
  },
  kpiExpenseCard: {
    backgroundColor: '#FEF2F2',
  },
  kpiExpenseCardDark: {
    backgroundColor: 'rgba(239, 68, 68, 0.14)',
  },
  kpiCircle: {
    width: 34,
    height: 34,
    borderRadius: 17,
    alignItems: 'center',
    justifyContent: 'center',
  },
  kpiIncomeCircle: {
    backgroundColor: '#DCFCE7',
  },
  kpiExpenseCircle: {
    backgroundColor: '#FEE2E2',
  },
  kpiCopy: {
    flex: 1,
    gap: 2,
  },
  kpiLabel: {
    fontSize: 12,
    fontWeight: '500',
  },
  kpiAmount: {
    fontSize: 17,
    fontWeight: '800',
    fontVariant: ['tabular-nums'],
  },
  weekStrip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    paddingHorizontal: 12,
    paddingVertical: 11,
    borderRadius: 15,
    backgroundColor: '#F8FAFC',
    borderWidth: 1,
    borderColor: '#F1F5F9',
  },
  weekIconCircle: {
    width: 34,
    height: 34,
    borderRadius: 17,
    backgroundColor: '#ECFDF5',
    alignItems: 'center',
    justifyContent: 'center',
  },
  weekCopy: {
    flex: 1,
    gap: 2,
  },
  weekTitle: {
    fontSize: 13.5,
    fontWeight: '700',
  },
  weekSub: {
    fontSize: 12.5,
    fontVariant: ['tabular-nums'],
  },
  weekBold: {
    fontWeight: '700',
  },
  insightCard: {
    padding: 14,
    borderRadius: 18,
    backgroundColor: '#F0FDF4',
    borderWidth: 1,
    borderColor: '#DCFCE7',
    gap: 10,
  },
  insightCardDark: {
    backgroundColor: 'rgba(16, 185, 129, 0.1)',
    borderColor: 'rgba(16, 185, 129, 0.25)',
  },
  insightHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  insightTitleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  insightTitle: {
    fontSize: 15,
    fontWeight: '800',
  },
  insightBodyRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
  },
  insightTextCol: {
    flex: 1,
    gap: 6,
  },
  insightBody: {
    fontSize: 13,
    lineHeight: 19,
  },
  insightAlert: {
    fontSize: 12.5,
    fontWeight: '600',
    color: '#B45309',
  },
  insightSuggestAmount: {
    fontSize: 12.5,
    fontWeight: '700',
  },
  insightBadge: {
    width: 56,
    height: 56,
    borderRadius: 28,
    backgroundColor: '#DCFCE7',
    alignItems: 'center',
    justifyContent: 'center',
  },
  settingRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: 14,
    backgroundColor: '#F8FAFC',
    borderWidth: 1,
    borderColor: '#F1F5F9',
  },
  settingLeft: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
  },
  settingLabel: {
    fontSize: 14,
    fontWeight: '600',
  },
  errorText: {
    color: '#DC2626',
    fontSize: 12.5,
    textAlign: 'center',
  },
  devBtn: {
    alignItems: 'center',
    paddingVertical: 10,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: '#10B981',
    backgroundColor: '#ECFDF5',
  },
  devBtnText: {
    color: '#047857',
    fontSize: 13,
    fontWeight: '700',
  },
  actionsRow: {
    flexDirection: 'row',
    gap: 10,
    marginTop: 14,
  },
  btnClose: {
    flex: 0.9,
    height: 46,
    borderRadius: 14,
    backgroundColor: '#F1F5F9',
    alignItems: 'center',
    justifyContent: 'center',
  },
  btnCloseText: {
    fontSize: 14.5,
    fontWeight: '700',
  },
  btnFinAi: {
    flex: 1.4,
    height: 46,
    borderRadius: 14,
    backgroundColor: '#007F53',
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
  },
  btnFinAiText: {
    color: '#FFFFFF',
    fontSize: 14.5,
    fontWeight: '700',
  },
  disabled: {
    opacity: 0.55,
  },
});
