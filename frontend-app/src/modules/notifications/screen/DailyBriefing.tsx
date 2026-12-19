import React, { useEffect, useState } from 'react';
import { AppState, Modal, Pressable, ScrollView, StyleSheet, Switch, Text, View } from 'react-native';
import { Newspaper } from 'lucide-react-native';
import { API_BASE_URL, authFetch } from '../../auth/api/authApi';
import { useAppTheme } from '../../../context/ThemeContext';

type Preferences = { enabled: boolean; notifyAtEight: boolean; developmentTrigger?: boolean };
type Insight = { observation: string; alert?: string; suggestion: string; suggestedSpendVnd?: number };
type Briefing = { id: string; focus?: string; insight?: Insight; dismissed: boolean; yesterday: { income: number; expense: number } };
const formatVnd = new Intl.NumberFormat('vi-VN', { style: 'currency', currency: 'VND' });
const url = `${API_BASE_URL}/financial-briefings`;
const advice: Record<string, string> = {
  TRACK_ACTIVITY: 'Hãy rà soát xem bạn đã ghi đủ các khoản thu và chi gần đây chưa.',
  REVIEW_SPENDING: 'Hãy xem lại các khoản chi gần đây và chọn một khoản có thể giảm hoặc hoãn.',
  PLAN_NEXT_WEEK: 'Bạn có thể lên kế hoạch chi tiêu tuần tới, bắt đầu với các khoản thiết yếu.',
  BUILD_BUFFER: 'Cân nhắc dành một phần dòng tiền dương cho quỹ dự phòng sau khi kiểm tra các khoản sắp đến hạn.',
};

export function DailyBriefing({ onChat, onClose, showEntry, notificationOpen }: {
  onChat: () => void; onClose: () => void; showEntry: boolean; notificationOpen: boolean;
}) {
  const { colors: themeColors } = useAppTheme();
  const [prefs, setPrefs] = useState<Preferences>();
  const [briefing, setBriefing] = useState<Briefing>();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let current = true;
    const load = async () => {
      try {
        const [preferences, today] = await Promise.all([
          authFetch(`${url}/preferences`), authFetch(`${url}/today`),
        ]);
        if (!preferences.ok) return;
        const settings: Preferences = await preferences.json();
        const result: Briefing | undefined = today.ok && today.status !== 204 ? await today.json() : undefined;
        if (!current) return;
        setPrefs(settings);
        setBriefing(result);
        if (notificationOpen || (result && !result.dismissed)) setOpen(true);
      } catch {
        // Optional service on legacy deployments.
      }
    };
    void load();
    const subscription = AppState.addEventListener('change', state => { if (state === 'active') void load(); });
    return () => { current = false; subscription.remove(); };
  }, [notificationOpen]);

  async function save(settings: Preferences) {
    setBusy(true);
    setError('');
    try {
      const response = await authFetch(`${url}/preferences`, {
        method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(settings),
      });
      if (!response.ok) throw new Error();
      const saved: Preferences = await response.json();
      setPrefs(saved);
      if (!saved.enabled) setBriefing(undefined);
    } catch { setError('Chưa lưu được cài đặt. Bạn thử lại nhé.'); }
    finally { setBusy(false); }
  }

  async function close(ask: boolean) {
    setBusy(true);
    setError('');
    try {
      if (briefing && !briefing.dismissed) {
        const result = await authFetch(`${url}/${briefing.id}/dismissal`, { method: 'PUT' });
        if (!result.ok) throw new Error();
        setBriefing({ ...briefing, dismissed: true });
      }
      setOpen(false);
      onClose();
      if (ask) onChat();
    } catch { setError('Chưa lưu được thao tác. Bạn thử lại nhé.'); }
    finally { setBusy(false); }
  }

  async function generate() {
    setBusy(true);
    setError('');
    try {
      const response = await authFetch(`${url}/development/generate`, { method: 'POST' });
      if (!response.ok) {
        setError(response.status === 503 ? 'Dịch vụ AI đang tạm gián đoạn.'
          : response.status === 502 ? 'FinAI chưa đọc được nội dung bản tin.'
          : 'Chưa tạo được bản tin thử. Hãy kiểm tra trạng thái bản tin hôm nay.');
        return;
      }
      setBriefing(await response.json());
    } catch { setError('Chưa tạo được bản tin thử. Hãy kiểm tra trạng thái bản tin hôm nay.'); }
    finally { setBusy(false); }
  }

  if (!prefs) return null;
  return <>
    {showEntry && <Pressable accessibilityRole="button" onPress={() => { setError(''); setOpen(true); }}
      style={[styles.entry, { backgroundColor: themeColors.surfaceSubtle }]}>
      <Newspaper size={19} color={themeColors.textPrimary} />
      <Text style={[styles.actionLabel, { color: themeColors.textPrimary }]}>Bản tin tài chính</Text>
    </Pressable>}
    <Modal visible={open} transparent animationType="fade" onRequestClose={() => { if (!busy) void close(false); }}>
      <View style={styles.scrim}>
        <View accessibilityViewIsModal style={[styles.card, { backgroundColor: themeColors.surface }]}>
          <Text accessibilityRole="header" style={[styles.heading, { color: themeColors.textPrimary }]}>Bản tin tài chính hôm nay</Text>
          <ScrollView style={styles.scroll} contentContainerStyle={styles.content}>
            {briefing && <View style={[styles.totals, { backgroundColor: themeColors.surfaceSubtle }]}>
              <View style={styles.total}>
                <Text style={{ color: themeColors.textSecondary }}>Thu hôm qua · sổ hiện tại</Text>
                <Text style={[styles.amount, { color: themeColors.textPrimary }]}>{formatVnd.format(briefing.yesterday.income)}</Text>
              </View>
              <View style={styles.total}>
                <Text style={{ color: themeColors.textSecondary }}>Chi hôm qua · sổ hiện tại</Text>
                <Text style={[styles.amount, { color: themeColors.textPrimary }]}>{formatVnd.format(briefing.yesterday.expense)}</Text>
              </View>
            </View>}
            {briefing?.insight ? <>
              <Text style={{ color: themeColors.textPrimary }}>Khi tạo bản tin {briefing.insight.observation}</Text>
              {!!briefing.insight.alert && <Text style={{ color: themeColors.textPrimary }}>Lưu ý {briefing.insight.alert}</Text>}
              <Text accessibilityRole="header" style={[styles.actionLabel, { color: themeColors.textPrimary }]}>Gợi ý hôm nay</Text>
              {briefing.insight.suggestion.split('\n').map(action => action.trim()).filter(Boolean).map((action, index) => (
                <Text key={index} style={{ color: themeColors.textPrimary }}>{action}</Text>
              ))}
              {briefing.insight.suggestedSpendVnd != null && <Text style={{ color: themeColors.textPrimary }}>
                Mức chi thử được đề xuất {formatVnd.format(briefing.insight.suggestedSpendVnd)}
              </Text>}
            </> : briefing?.focus ? <Text style={{ color: themeColors.textPrimary }}>{advice[briefing.focus]}</Text>
              : !briefing && <Text style={{ color: themeColors.textPrimary }}>
                {prefs.enabled ? 'Bản tin hôm nay chưa có.' : 'Bật bản tin để xem tóm tắt thu chi và gợi ý mỗi ngày.'}
              </Text>}
            <View style={styles.row}>
              <Text style={{ color: themeColors.textPrimary }}>Bật bản tin hằng ngày</Text>
              <Switch accessibilityLabel="Bật bản tin hằng ngày" disabled={busy} value={prefs.enabled}
                onValueChange={enabled => void save({ ...prefs, enabled })} />
            </View>
            <View style={styles.row}>
              <Text style={{ color: themeColors.textPrimary }}>Thông báo lúc 08:00</Text>
              <Switch accessibilityLabel="Thông báo lúc 08:00" disabled={busy || !prefs.enabled} value={prefs.notifyAtEight}
                onValueChange={notifyAtEight => void save({ ...prefs, notifyAtEight })} />
            </View>
            {!!error && <Text accessibilityRole="alert" style={{ color: themeColors.textPrimary }}>{error}</Text>}
            {busy && <Text accessibilityLiveRegion="polite" style={{ color: themeColors.textSecondary }}>Đang xử lý…</Text>}
            {prefs.developmentTrigger && !briefing && <Pressable accessibilityRole="button" disabled={busy || !prefs.enabled}
              style={[styles.action, (busy || !prefs.enabled) && styles.disabled]} onPress={() => void generate()}>
              <Text style={{ color: themeColors.textPrimary }}>Tạo bản tin thử ngay</Text>
            </Pressable>}
          </ScrollView>
          <View style={styles.actions}>
            <Pressable accessibilityRole="button" disabled={busy} style={[styles.action, busy && styles.disabled]} onPress={() => void close(false)}>
              <Text style={{ color: themeColors.textPrimary }}>{briefing && !briefing.dismissed ? 'Bỏ qua hôm nay' : 'Đóng'}</Text>
            </Pressable>
            {briefing && <Pressable accessibilityRole="button" disabled={busy} style={[styles.action, styles.primary, busy && styles.disabled]}
              onPress={() => void close(true)}>
              <Text style={[styles.actionLabel, styles.primaryLabel]}>Mở FinAI</Text>
            </Pressable>}
          </View>
        </View>
      </View>
    </Modal>
  </>;
}

const styles = StyleSheet.create({
  entry: { minHeight: 48, marginHorizontal: 16, paddingHorizontal: 14, borderRadius: 12, flexDirection: 'row', gap: 10, alignItems: 'center' },
  scrim: { flex: 1, padding: 24, justifyContent: 'center', backgroundColor: '#11261c88' },
  card: { maxHeight: '100%', padding: 16, borderRadius: 16, gap: 14 },
  heading: { fontSize: 20, fontWeight: '700' },
  scroll: { flexShrink: 1 },
  content: { gap: 12 },
  totals: { flexDirection: 'row', flexWrap: 'wrap', padding: 12, borderRadius: 10, gap: 10 },
  total: { flexGrow: 1, flexBasis: 100, gap: 3 },
  amount: { fontSize: 16, fontWeight: '700', fontVariant: ['tabular-nums'] },
  row: { minHeight: 44, flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 10 },
  actions: { flexDirection: 'row', justifyContent: 'flex-end', flexWrap: 'wrap', gap: 8 },
  action: { paddingHorizontal: 12, minHeight: 44, justifyContent: 'center', borderRadius: 10 },
  actionLabel: { fontWeight: '600' },
  primary: { backgroundColor: '#08744f' },
  primaryLabel: { color: '#fff' },
  disabled: { opacity: .55 },
});
