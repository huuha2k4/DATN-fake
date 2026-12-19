import React, { useEffect, useRef, useState, useMemo } from 'react';
import {
  ActivityIndicator,
  Image,
  Keyboard,
  KeyboardAvoidingView,
  Modal,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { Animated } from 'react-native';
import { AppAlert as Alert } from '../../../context/DialogContext';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { AudioLines, Mic, Square, Trash2, X } from 'lucide-react-native';
import type { VoiceMode } from '../voice/voiceTransport';
import { useNativeVoice } from '../voice/NativeVoiceScreen';
import { FinanceIcon } from '../../core/components/FinanceIcon';
import { authStorage } from '../../auth/api/authApi';
import {
  finAiAgentApi,
  FinAiHttpError,
  FinAiActionResponse,
  FinAiConversationSummary,
  type FinAiClarification,
  type FinAiSelection,
} from '../api/finAiAgentApi';
import { finAiSyncEmitter } from '../api/finAiSyncEmitter';
import { FinAiActionCard } from '../components/FinAiActionCard';
import { FinAiChoices } from '../components/FinAiChoices';
import { useAppTheme } from '../../../context/ThemeContext';

const NativeVoiceScreen = React.lazy(() => import('../voice/NativeVoiceScreen'));
const voiceEnabled = process.env.EXPO_PUBLIC_FINAI_VOICE_ENABLED !== 'false';

function InlineVoiceWaveform() {
  const anims = useRef(Array.from({ length: 22 }, (_, i) => new Animated.Value(0.35 + (i % 4) * 0.18))).current;

  useEffect(() => {
    const loops = anims.map((val, idx) =>
      Animated.loop(
        Animated.sequence([
          Animated.delay((idx % 5) * 90),
          Animated.timing(val, { toValue: 1, duration: 360, useNativeDriver: false }),
          Animated.timing(val, { toValue: 0.3, duration: 360, useNativeDriver: false }),
        ]),
      ),
    );
    loops.forEach((l) => l.start());
    return () => loops.forEach((l) => l.stop());
  }, [anims]);

  return (
    <View style={styles.voiceWaveform}>
      {anims.map((val, idx) => (
        <Animated.View
          key={idx}
          style={[
            styles.voiceWaveBar,
            {
              backgroundColor: idx % 2 === 0 ? '#059669' : '#10B981',
              height: val.interpolate({ inputRange: [0, 1], outputRange: [6, 22] }),
            },
          ]}
        />
      ))}
    </View>
  );
}

class VoiceScreenBoundary extends React.Component<{ onClose: () => void; children: React.ReactNode }, { unavailable: boolean }> {
  state = { unavailable: false };
  static getDerivedStateFromError() { return { unavailable: true }; }
  render() {
    if (!this.state.unavailable) return this.props.children;
    return (
      <View style={{ flex: 1, justifyContent: 'center', padding: 24, gap: 16, backgroundColor: '#f5faf7' }}>
        <Text style={{ color: '#123e2e' }}>Bản ứng dụng này chưa hỗ trợ thu giọng nói.</Text>
        <Pressable accessibilityRole="button" onPress={this.props.onClose} style={{ minHeight: 48, justifyContent: 'center' }}>
          <Text style={{ color: '#087248', fontWeight: '700' }}>Quay lại Chat</Text>
        </Pressable>
      </View>
    );
  }
}


const finAiAvatarImg = require('../../../assets/finai-avatar.png');
const finAiAvatarDarkImg = require('../../../assets/finai-avatar-dark.png');
const finAiBannerHeroImg = require('../../../assets/icons/finai_banner_hero.png');

interface DisplayMessage {
  id: string;
  author: 'user' | 'assistant';
  text: string;
  actions?: FinAiActionResponse[];
  clarification?: FinAiClarification | null;
}

type Props = {
  fromBriefing?: boolean;
  onBack: () => void;
};

const QUICK_QUESTIONS = [
  {
    title: 'Tra cứu chi tiêu',
    desc: 'Xem tổng tháng và danh mục chi nhiều nhất',
    prompt: 'Tháng này tôi đã chi tiêu hết bao nhiêu tiền? Danh mục nào chiếm nhiều nhất?',
    icon: 'wallet',
  },
  {
    title: 'Ngân sách tháng này',
    desc: 'Còn bao nhiêu và mục nào đã vượt ngân sách?',
    prompt: 'Ngân sách tháng này của tôi còn bao nhiêu và danh mục nào đã vượt ngân sách?',
    icon: 'pie-chart',
  },
  {
    title: 'Ghi chi tiêu ăn uống 50k',
    desc: 'Đề xuất tạo giao dịch ăn trưa hôm nay',
    prompt: 'Tạo giúp tôi giao dịch vừa ăn trưa hết 50000 tiền mặt',
    icon: 'receipt',
  },
  {
    title: 'Tư vấn tiết kiệm',
    desc: 'Thử cách để dành thêm mỗi tháng',
    prompt: 'Tôi muốn tiết kiệm thêm 2 triệu đồng mỗi tháng thì nên điều chỉnh khoản nào?',
    icon: 'check',
  },
];

export function AiAssistantScreen({ onBack, fromBriefing }: Props) {
  const insets = useSafeAreaInsets();
  const { isDark, colors: themeColors } = useAppTheme();
  const user = authStorage.getUser();
  const isChildAccount = Boolean(user?.childAccount && user?.childWalletGroupId);

  const quickQuestions = useMemo(() => {
    if (isChildAccount) {
      return [
        {
          title: 'Số dư ví của em',
          desc: 'Hiện tại ví của em còn bao nhiêu tiền?',
          prompt: 'Ví của em hiện tại còn bao nhiêu tiền và tuần này được bố mẹ cấp bao nhiêu?',
          icon: 'wallet',
        },
        {
          title: 'Chi tiêu tháng này',
          desc: 'Em đã tiêu bao nhiêu tiền và vào những gì?',
          prompt: 'Tháng này em đã chi tiêu bao nhiêu tiền và đã mua những món gì?',
          icon: 'receipt',
        },
        {
          title: 'Ghi chép tiền tiêu vặt',
          desc: 'Tạo giao dịch mua đồ dùng học tập',
          prompt: 'Em vừa mua bút thước hết 20000 tiền mặt, ghi giúp em nhé',
          icon: 'clock',
        },
        {
          title: 'Lời khuyên tiết kiệm',
          desc: 'Làm sao để tích lũy được nhiều tiền hơn?',
          prompt: 'Cho em lời khuyên làm sao để hoàn thành nhiệm vụ và tiết kiệm tiền vào ví thật tốt nhé!',
          icon: 'spark',
        },
      ];
    }
    return QUICK_QUESTIONS;
  }, [isChildAccount]);

  const scrollViewRef = useRef<any>(null);

  const [inputQuery, setInputQuery] = useState(fromBriefing
    ? 'Dựa trên tài chính của tôi, hãy phân tích thu chi gần đây và gợi ý việc nên làm hôm nay.' : '');
  const [voiceMode, setVoiceMode] = useState<VoiceMode | null>(null);
  const voiceInput = useNativeVoice((text) => setInputQuery(text), () => {});
  const [recordingSeconds, setRecordingSeconds] = useState(0);

  useEffect(() => {
    if (voiceInput.mode !== 'input') {
      setRecordingSeconds(0);
      return;
    }
    if (voiceInput.state !== 'listening' && voiceInput.state !== 'recording') return;
    const timer = setInterval(() => setRecordingSeconds((prev) => prev + 1), 1000);
    return () => clearInterval(timer);
  }, [voiceInput.mode, voiceInput.state]);

  const formatRecordingTime = (totalSeconds: number) => {
    const mins = Math.floor(totalSeconds / 60);
    const secs = totalSeconds % 60;
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };
  const [messages, setMessages] = useState<DisplayMessage[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isTakingLong, setIsTakingLong] = useState(false);
  const [currentConversationId, setCurrentConversationId] = useState<string | undefined>(undefined);
  const [isProcessingAction, setIsProcessingAction] = useState(false);

  // Modal lịch sử hội thoại
  const [isHistoryModalVisible, setIsHistoryModalVisible] = useState(false);
  const [conversations, setConversations] = useState<FinAiConversationSummary[]>([]);
  const [loadingConversations, setLoadingConversations] = useState(false);
  const deletingConversation = useRef(false);
  const deletedConversations = useRef(new Set<string>());

  // Theo dõi trạng thái bàn phím để loại bỏ phần hở đệm đáy trên iOS
  const [isKeyboardVisible, setIsKeyboardVisible] = useState(false);
  const requestAbortRef = useRef<AbortController | null>(null);
  const slowTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const isSendingRef = useRef(false);
  const retryKeyRef = useRef<{ prompt: string; key: string } | null>(null);

  useEffect(() => {
    const showSub = Keyboard.addListener(
      Platform.OS === 'ios' ? 'keyboardWillShow' : 'keyboardDidShow',
      () => setIsKeyboardVisible(true)
    );
    const hideSub = Keyboard.addListener(
      Platform.OS === 'ios' ? 'keyboardWillHide' : 'keyboardDidHide',
      () => setIsKeyboardVisible(false)
    );
    return () => {
      showSub.remove();
      hideSub.remove();
      requestAbortRef.current?.abort();
      if (slowTimerRef.current) clearTimeout(slowTimerRef.current);
    };
  }, []);

  // Cuộn xuống tin nhắn mới nhất
  const scrollToBottom = () => {
    setTimeout(() => {
      scrollViewRef.current?.scrollToEnd({ animated: true });
    }, 120);
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isLoading]);

  // Nạp danh sách conversations khi mở modal lịch sử
  const handleOpenHistory = async () => {
    setIsHistoryModalVisible(true);
    setLoadingConversations(true);
    try {
      const data = await finAiAgentApi.getConversations();
      setConversations((data || []).filter(item => !deletedConversations.current.has(item.conversationId)));
    } catch {
      // ignore
    } finally {
      setLoadingConversations(false);
    }
  };

  // Chọn 1 conversation cũ để tiếp tục trò chuyện
  const handleSelectConversation = async (conv: FinAiConversationSummary) => {
    if (isSendingRef.current) return;
    retryKeyRef.current = null;
    setCurrentConversationId(conv.conversationId);
    setIsHistoryModalVisible(false);
    setIsLoading(true);
    try {
      const detail = await finAiAgentApi.getConversation(conv.conversationId);
      const allActions = detail.actions || [];
      const actionMap = new Map<string, FinAiActionResponse>();
      allActions.forEach((act) => actionMap.set(act.actionId, act));

      const loadedMsgs: DisplayMessage[] = (detail.messages || []).map((m, idx) => {
        let msgActions: FinAiActionResponse[] | undefined = undefined;
        if (m.actions && m.actions.length > 0) {
          msgActions = m.actions;
        } else if (m.actionIds && m.actionIds.length > 0) {
          msgActions = m.actionIds.map((id) => actionMap.get(id)!).filter(Boolean);
        }

        return {
          id: m.id || `msg-${idx}`,
          author: m.author,
          text: m.text,
          actions: msgActions && msgActions.length > 0 ? msgActions : undefined,
          clarification: m.clarification,
        };
      });

      setMessages(loadedMsgs);
    } catch {
      Alert.alert('Thông báo', 'Không thể tải lịch sử cuộc trò chuyện này.');
    } finally {
      setIsLoading(false);
    }
  };

  // Bắt đầu cuộc trò chuyện mới
  const handleNewChat = () => {
    if (isSendingRef.current) return;
    retryKeyRef.current = null;
    setCurrentConversationId(undefined);
    setMessages([]);
    setIsHistoryModalVisible(false);
  };

  const handleDeleteConversation = (conversation: FinAiConversationSummary) => {
    Alert.alert('Xóa cuộc trò chuyện?', 'Cuộc trò chuyện sẽ bị xóa khỏi lịch sử FinAI.', [
      { text: 'Hủy', style: 'cancel' },
      { text: 'Xóa', style: 'destructive', onPress: async () => {
        if (deletingConversation.current || isSendingRef.current) return;
        deletingConversation.current = true;
        try {
          await finAiAgentApi.deleteConversation(conversation.conversationId);
          deletedConversations.current.add(conversation.conversationId);
          setConversations(previous => previous.filter(item => item.conversationId !== conversation.conversationId));
          if (currentConversationId === conversation.conversationId) handleNewChat();
        } catch {
          Alert.alert('Không thể xóa cuộc trò chuyện', 'Vui lòng thử lại.');
        } finally {
          deletingConversation.current = false;
        }
      } },
    ]);
  };

  // Cập nhật trạng thái của 1 action trong danh sách tin nhắn
  const updateActionInMessages = (updatedAction: FinAiActionResponse) => {
    setMessages((prev) =>
      prev.map((msg) => {
        if (!msg.actions || msg.actions.length === 0) return msg;
        const exists = msg.actions.some((a) => a.actionId === updatedAction.actionId);
        if (!exists) return msg;
        return {
          ...msg,
          actions: msg.actions.map((a) =>
            a.actionId === updatedAction.actionId ? updatedAction : a
          ),
        };
      })
    );
  };

  // Polling cho action đang EXECUTING hoặc CONFIRMED
  const pollActionUntilComplete = async (actionId: string) => {
    const maxPolls = 15; // 15 x 2s = 30s
    let pollCount = 0;

    const interval = setInterval(async () => {
      pollCount++;
      try {
        const latest = await finAiAgentApi.getAction(actionId);
        updateActionInMessages(latest);

        if (latest.status === 'COMPLETED') {
          clearInterval(interval);
          setIsProcessingAction(false);
          finAiSyncEmitter.emit({
            actionId: latest.actionId,
            toolName: latest.toolName,
            status: latest.status,
            result: latest.result,
          });
        } else if (
          latest.status === 'FAILED' ||
          latest.status === 'CANCELLED' ||
          latest.status === 'EXPIRED'
        ) {
          clearInterval(interval);
          setIsProcessingAction(false);
        } else if (pollCount >= maxPolls) {
          clearInterval(interval);
          setIsProcessingAction(false);
        }
      } catch {
        if (pollCount >= maxPolls) {
          clearInterval(interval);
          setIsProcessingAction(false);
        }
      }
    }, 2000);
  };

  // Xác nhận thực thi Action (create_transaction, create_budget, etc.)
  const handleConfirmAction = async (actionId: string) => {
    if (isProcessingAction) return;
    setIsProcessingAction(true);

    try {
      const res = await finAiAgentApi.confirmAction(actionId);
      updateActionInMessages(res);

      if (res.status === 'COMPLETED') {
        setIsProcessingAction(false);
        finAiSyncEmitter.emit({
          actionId: res.actionId,
          toolName: res.toolName,
          status: res.status,
          result: res.result,
        });
        Alert.alert('Thành công', 'Hành động đã được thực hiện thành công!');
      } else if (res.status === 'EXECUTING' || res.status === 'CONFIRMED') {
        pollActionUntilComplete(actionId);
      } else {
        setIsProcessingAction(false);
      }
    } catch (err: any) {
      setIsProcessingAction(false);
      // Timeout hoặc network: khôi phục trạng thái từ server trước khi báo lỗi
      try {
        const check = await finAiAgentApi.getAction(actionId);
        updateActionInMessages(check);
        if (check.status === 'COMPLETED') {
          finAiSyncEmitter.emit({
            actionId: check.actionId,
            toolName: check.toolName,
            status: check.status,
            result: check.result,
          });
          Alert.alert('Thành công', 'Hành động đã được ghi nhận hoàn thành!');
          return;
        }
      } catch {
        // bỏ qua
      }
      Alert.alert(
        'Không thể hoàn thành',
        err?.message || 'Có lỗi xảy ra khi xác nhận hành động. Vui lòng thử lại.'
      );
    }
  };

  // Hủy bỏ Action
  const handleCancelAction = async (actionId: string) => {
    if (isProcessingAction) return;
    setIsProcessingAction(true);

    try {
      const res = await finAiAgentApi.cancelAction(actionId);
      updateActionInMessages(res);
    } catch (err: any) {
      Alert.alert('Lỗi', err?.message || 'Không thể hủy đề xuất vào lúc này.');
    } finally {
      setIsProcessingAction(false);
    }
  };

  // Gửi tin nhắn đến FinAI Agent
  const handleCancelWait = () => {
    requestAbortRef.current?.abort();
  };

  const handleSend = async (customText?: string, selection?: FinAiSelection) => {
    const textToSend = (customText || inputQuery).trim();
    if (!textToSend || isLoading || isSendingRef.current) return;
    isSendingRef.current = true;

    setInputQuery('');

    // Thêm câu hỏi của user vào danh sách tin nhắn
    const userMsg: DisplayMessage = {
      id: `user-${Date.now()}`,
      author: 'user',
      text: textToSend,
    };
    setMessages((prev) => [...prev, userMsg]);
    setIsLoading(true);
    setIsTakingLong(false);
    const controller = new AbortController();
    const retryTag = selection ? JSON.stringify(selection) : textToSend;
    const idempotencyKey = retryKeyRef.current?.prompt === retryTag
      ? retryKeyRef.current.key
      : `finai-${Date.now()}-${Math.random().toString(36).slice(2)}`;
    retryKeyRef.current = { prompt: retryTag, key: idempotencyKey };
    requestAbortRef.current = controller;
    slowTimerRef.current = setTimeout(() => setIsTakingLong(true), 10000);
    scrollToBottom();

    try {
      const res = await finAiAgentApi.sendMessage(textToSend, currentConversationId, controller.signal, idempotencyKey, selection);
      retryKeyRef.current = null;
      if (res.conversationId) {
        setCurrentConversationId(res.conversationId);
      }

      const aiMsg: DisplayMessage = {
        id: `ai-${Date.now()}`,
        author: 'assistant',
        text: res.message || 'Tôi đã xử lý yêu cầu của bạn.',
        actions: res.actions && res.actions.length > 0 ? res.actions : undefined,
        clarification: res.clarification,
      };
      setMessages((prev) => [...prev, aiMsg]);
    } catch (error: unknown) {
      if (error instanceof FinAiHttpError && error.errorCode === 'REQUEST_CANCELLED') {
        setMessages((prev) => prev.filter((item) => item.id !== userMsg.id));
        if (!selection) setInputQuery((draft) => draft || textToSend);
        return;
      }
      if (error instanceof FinAiHttpError && error.errorCode === 'AI_DRAFT_STALE') {
        setMessages((prev) => prev.map((item) => ({ ...item, clarification: null })));
      }
      const isBusinessNotice = error instanceof FinAiHttpError && (error.errorCode === 'BUSINESS_CONFLICT' || error.errorCode === 'INVALID_REQUEST');
      if (isBusinessNotice) {
        retryKeyRef.current = null;
      }
      const text = error instanceof FinAiHttpError
        ? [error.message, !isBusinessNotice && error.requestId && `Mã yêu cầu: ${error.requestId}`].filter(Boolean).join(' ')
        : 'FinAI đang tạm gián đoạn. Vui lòng thử lại sau.';
      setMessages((prev) => [...prev, { id: `err-${Date.now()}`, author: 'assistant', text }]);
    } finally {
      if (slowTimerRef.current) clearTimeout(slowTimerRef.current);
      slowTimerRef.current = null;
      requestAbortRef.current = null;
      isSendingRef.current = false;
      setIsTakingLong(false);
      setIsLoading(false);
      scrollToBottom();
    }
  };

  // Hàm render văn bản đơn giản (lọc bỏ các ký hiệu markdown thô)
  const renderFormattedText = (rawText: string) => {
    return rawText
      .replace(/\*\*(.*?)\*\*/g, '$1')
      .replace(/###\s?/g, '')
      .replace(/##\s?/g, '')
      .replace(/#\s?/g, '');
  };

  if (voiceMode) {
    const latest = messages.at(-1);
    return (
      <VoiceScreenBoundary onClose={() => setVoiceMode(null)}>
      <React.Suspense fallback={<ActivityIndicator />}>
        <NativeVoiceScreen
          mode={voiceMode}
          conversationId={currentConversationId}
          onClose={() => setVoiceMode(null)}
          onDraft={text => setInputQuery(value => [value.trimEnd(), text.trimStart()].filter(Boolean).join(' ').slice(0, 500))}
          onResult={(transcript, result) => {
            setCurrentConversationId(result.conversationId);
            const actions = result.actions as FinAiActionResponse[] | undefined;
            const updated = result.type === 'ACTION_UPDATED' ? actions?.[0] : undefined;
            setMessages(previous => [...previous.map(message => updated && message.actions
              ? { ...message, actions: message.actions.map(action => action.actionId === updated.actionId ? updated : action) }
              : message),
              { id: `voice-user-${Date.now()}`, author: 'user', text: transcript },
              { id: `voice-ai-${Date.now()}`, author: 'assistant', text: result.message,
                actions: updated ? undefined : actions,
                clarification: result.clarification as FinAiClarification | null | undefined },
            ]);
          }}
        >
          {latest?.actions?.map(action => (
            <FinAiActionCard key={action.actionId} action={action} isProcessing={isProcessingAction}
              onConfirm={handleConfirmAction} onCancel={handleCancelAction} />
          ))}
        </NativeVoiceScreen>
      </React.Suspense>
      </VoiceScreenBoundary>
    );
  }

  return (
    <KeyboardAvoidingView
      style={[styles.screen, isDark && { backgroundColor: themeColors.background }]}
      behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
    >
      {/* ── 1. HEADER NỀN TRẮNG TINH TẾ ĐỒNG BỘ MẪU ── */}
      <View
        style={[
          styles.header,
          { paddingTop: Math.max(insets.top, 12) + 4 },
          isDark && { backgroundColor: themeColors.background, borderBottomColor: themeColors.cardBorder },
        ]}
      >
        <View style={styles.headerLeft}>
          <Pressable
            onPress={onBack}
            hitSlop={12}
            style={[styles.backBtn, isDark && { backgroundColor: themeColors.surfaceSubtle }]}
          >
            <FinanceIcon name="chevron-left" size={22} color={isDark ? themeColors.accentGreen : '#064E3B'} />
          </Pressable>
          <View style={styles.copilotBadge}>
            <View
              style={[
                styles.avatarMiniWrap,
                isDark && { backgroundColor: 'transparent', borderColor: 'transparent' },
              ]}
            >
              <Image source={isDark ? finAiAvatarDarkImg : finAiAvatarImg} style={styles.avatarMiniImg} resizeMode="cover" />
            </View>
            <View>
              <Text style={[styles.headerTitle, isDark && { color: themeColors.textPrimary }]}>FinAI Agent</Text>
              <Text style={[styles.headerSubtitle, isDark && { color: themeColors.textSecondary }]}>Trợ lý điều hướng tài chính</Text>
            </View>
          </View>
        </View>

        <View style={styles.headerRightActions}>
          <Pressable
            onPress={handleOpenHistory}
            style={({ pressed }) => [
              styles.headerBtn,
              isDark && { backgroundColor: themeColors.surfaceSubtle },
              pressed && styles.pressed,
            ]}
            hitSlop={8}
          >
            <FinanceIcon name="clock" size={20} color={isDark ? themeColors.accentGreen : '#064E3B'} />
          </Pressable>

          <Pressable
            onPress={handleNewChat}
            style={({ pressed }) => [styles.headerBtnPrimary, pressed && styles.pressed]}
            hitSlop={8}
          >
            <FinanceIcon name="plus" size={15} color="#FFFFFF" />
            <Text style={styles.newChatText}>Mới</Text>
          </Pressable>
        </View>
      </View>

      {/* ── 2. KHU VỰC TIN NHẮN (CHAT FEED) ── */}
      <ScrollView
        ref={scrollViewRef}
        contentContainerStyle={styles.chatScrollContent}
        showsVerticalScrollIndicator={false}
        keyboardShouldPersistTaps="handled"
      >
        {/* Banner giới thiệu FinAI khi chưa có tin nhắn */}
        {messages.length === 0 && (
          <View style={styles.welcomeIntroBox}>
            <View style={styles.heroBannerWrapper}>
              <Image
                source={finAiBannerHeroImg}
                style={styles.heroBannerImage}
                resizeMode="contain"
              />
            </View>

            <Text style={[styles.welcomeMainTitle, isDark && { color: themeColors.textPrimary }]}>
              Xin chào! Tôi có thể giúp gì cho{' '}
              <Text style={[styles.welcomeHighlightTitle, isDark && { color: themeColors.accentGreen }]}>tài chính</Text> của bạn?
            </Text>
            <View style={[styles.titleUnderline, isDark && { backgroundColor: themeColors.accentGreen }]} />

            <Text style={[styles.welcomeSubDesc, isDark && { color: themeColors.textSecondary }]}>
              {isChildAccount
                ? 'Xem số dư, tra cứu chi tiêu hoặc thử lập kế hoạch tiết kiệm. Em có thể chỉnh gợi ý trước khi gửi.'
                : 'Tra cứu tài chính, thử phương án tiết kiệm hoặc chuẩn bị giao dịch để bạn xác nhận. Chọn một gợi ý để chỉnh sửa trước khi gửi.'}
            </Text>

            {/* Grid các câu hỏi gợi ý nhanh */}
            <View style={styles.quickGrid}>
              {quickQuestions.map((q, idx) => (
                <Pressable
                  key={idx}
                  accessibilityRole="button"
                  disabled={isLoading}
                  onPress={() => setInputQuery(q.prompt)}
                  style={({ pressed }) => [
                    styles.quickCard,
                    isDark && { backgroundColor: themeColors.surface, borderColor: themeColors.cardBorder },
                    pressed && styles.quickCardPressed,
                    pressed && isDark && { backgroundColor: themeColors.surfaceSubtle, borderColor: themeColors.accentGreen },
                  ]}
                >
                  <View style={styles.quickCardHeader}>
                    <View style={[styles.quickIconWrap, isDark && { backgroundColor: 'rgba(52, 211, 153, 0.16)' }]}>
                      <FinanceIcon name={q.icon as any} size={16} color={isDark ? themeColors.accentGreen : '#059669'} />
                    </View>
                    <Text style={[styles.quickCardTitle, isDark && { color: themeColors.textPrimary }]}>{q.title}</Text>
                  </View>
                  <Text style={[styles.quickCardDesc, isDark && { color: themeColors.textSecondary }]} numberOfLines={2}>
                    {q.desc}
                  </Text>
                </Pressable>
              ))}
            </View>
          </View>
        )}

        {/* Danh sách các tin nhắn trao đổi */}
        {messages.map((m) => {
          const isUser = m.author === 'user';
          return (
            <View
              key={m.id}
              style={[
                styles.messageRow,
                isUser ? styles.messageRowUser : styles.messageRowAi,
              ]}
            >
              {!isUser && (
                <View
                  style={[
                    styles.messageAiAvatar,
                    isDark && { backgroundColor: 'transparent', borderColor: 'transparent' },
                  ]}
                >
                  <Image source={isDark ? finAiAvatarDarkImg : finAiAvatarImg} style={styles.finAiAvatarImg} resizeMode="cover" />
                </View>
              )}

              <View
                style={[
                  styles.bubble,
                  isUser ? styles.bubbleUser : styles.bubbleAi,
                  isUser && isDark && { backgroundColor: '#064E3B' },
                  !isUser && isDark && { backgroundColor: themeColors.surface, borderColor: themeColors.cardBorder },
                ]}
              >
                {!isUser && (
                  <View style={styles.aiTagRow}>
                    <Text style={[styles.aiTagText, isDark && { color: themeColors.accentGreen }]}>✦ FinAI Agent</Text>
                  </View>
                )}
                <Text
                  style={[
                    styles.messageText,
                    isUser ? styles.messageTextUser : styles.messageTextAi,
                    !isUser && isDark && { color: themeColors.textPrimary },
                  ]}
                >
                  {renderFormattedText(m.text)}
                </Text>
                {m.clarification && (
                  <FinAiChoices key={m.clarification.draftId} clarification={m.clarification}
                    disabled={isLoading || messages.filter((item) => !item.id.startsWith('err-')).at(-1)?.id !== m.id}
                    onSelect={handleSend} />
                )}

                {/* Render Action Proposal Cards if any */}
                {m.actions && m.actions.length > 0 && (
                  <View style={styles.actionsContainer}>
                    {m.actions.map((act) => (
                      <FinAiActionCard
                        key={act.actionId}
                        action={act}
                        onConfirm={handleConfirmAction}
                        onCancel={handleCancelAction}
                        isProcessing={isProcessingAction}
                      />
                    ))}
                  </View>
                )}
              </View>
            </View>
          );
        })}

        {/* Loading Indicator khi AI đang suy nghĩ */}
        {isLoading && requestAbortRef.current && (
          <View style={[styles.messageRow, styles.messageRowAi]}>
            <View
              style={[
                styles.messageAiAvatar,
                isDark && { backgroundColor: 'transparent', borderColor: 'transparent' },
              ]}
            >
              <Image source={isDark ? finAiAvatarDarkImg : finAiAvatarImg} style={styles.finAiAvatarImg} resizeMode="cover" />
            </View>
            <View
              style={[
                styles.bubble,
                styles.bubbleAi,
                styles.typingBubble,
                isDark && { backgroundColor: themeColors.surface, borderColor: themeColors.cardBorder },
              ]}
            >
              <ActivityIndicator size="small" color={isDark ? themeColors.accentGreen : '#059669'} />
              <Text accessibilityLiveRegion="polite" style={[styles.typingText, isDark && { color: themeColors.accentGreen }]}>
                {isTakingLong ? 'FinAI vẫn đang xử lý yêu cầu của bạn...' : 'FinAI đang suy nghĩ...'}
              </Text>
            </View>
          </View>
        )}
      </ScrollView>

      {/* ── 3. KHUNG NHẬP TIN NHẮN (COMPOSER) ── */}
      <View
        style={[
          styles.composerContainer,
          { paddingBottom: isKeyboardVisible ? 6 : Math.max(insets.bottom, 12) },
          isDark && { backgroundColor: themeColors.background, borderTopColor: themeColors.cardBorder },
        ]}
      >
        {voiceEnabled && voiceInput.mode === 'input' ? (
          <View
            style={[
              styles.composerBar,
              styles.voiceRecordingBar,
              voiceInput.state === 'error' && styles.voiceRecordingBarError,
              isDark && styles.voiceRecordingBarDark,
            ]}
          >
            <View style={styles.voiceRecordingLeft}>
              {voiceInput.state === 'error' ? (
                <Text numberOfLines={1} style={[styles.voiceInlineStatus, styles.voiceInlineStatusError]}>
                  {voiceInput.notice || 'Không thể ghi âm lúc này.'}
                </Text>
              ) : voiceInput.state === 'processing' ? (
                <Text numberOfLines={1} style={[styles.voiceInlineStatus, isDark && { color: '#6EE7B7' }]}>
                  Đang nhận diện giọng nói...
                </Text>
              ) : voiceInput.state === 'connecting' ? (
                <Text numberOfLines={1} style={[styles.voiceInlineStatus, isDark && { color: '#6EE7B7' }]}>
                  Đang kết nối micro...
                </Text>
              ) : (
                <InlineVoiceWaveform />
              )}
            </View>
            <View style={styles.voiceRecordingRight}>
              {(voiceInput.state === 'listening' || voiceInput.state === 'recording') && (
                <Text style={[styles.voiceTimerText, isDark && { color: '#E2E8F0' }]}>
                  {formatRecordingTime(recordingSeconds)}
                </Text>
              )}
              <Pressable
                onPress={voiceInput.stop}
                accessibilityRole="button"
                accessibilityLabel="Hủy ghi âm"
                style={[styles.voiceCancelCircle, isDark && { backgroundColor: 'rgba(255,255,255,0.1)' }]}
              >
                <X size={15} color={isDark ? '#CBD5E1' : '#475569'} />
              </Pressable>
              <Pressable
                onPress={() =>
                  voiceInput.state === 'listening' || voiceInput.state === 'recording'
                    ? voiceInput.finish()
                    : voiceInput.stop()
                }
                disabled={voiceInput.state === 'processing'}
                accessibilityRole="button"
                accessibilityLabel="Dừng ghi âm"
                style={[styles.sendBtn, styles.voiceStopCircle, voiceInput.state === 'processing' && { opacity: 0.55 }]}
              >
                <Square size={13} color="#FFFFFF" fill="#FFFFFF" />
              </Pressable>
            </View>
          </View>
        ) : (
          <View
            style={[
              styles.composerBar,
              isDark && { backgroundColor: themeColors.surface, borderColor: themeColors.cardBorder },
            ]}
          >
            <TextInput
              value={inputQuery}
              onChangeText={setInputQuery}
              placeholder="Hỏi hoặc ra lệnh cho FinAI..."
              placeholderTextColor={isDark ? themeColors.textMuted : '#94A3B8'}
              style={[styles.composerInput, isDark && { color: themeColors.textPrimary }]}
              multiline
              maxLength={500}
            />
            {inputQuery.length > 0 && !isLoading && (
              <Pressable
                onPress={() => setInputQuery('')}
                accessibilityRole="button"
                accessibilityLabel="Xóa nội dung"
                style={styles.clearInputBtn}
              >
                <X size={15} color={isDark ? '#94A3B8' : '#64748B'} />
              </Pressable>
            )}
            {voiceEnabled && inputQuery.length === 0 && (
              <View style={styles.composerVoiceActions}>
                <Pressable
                  onPress={() => voiceInput.start('input')}
                  disabled={isLoading}
                  accessibilityRole="button"
                  accessibilityLabel="Nhập giọng nói"
                  style={[
                    styles.composerVoicePill,
                    isDark && { backgroundColor: 'rgba(16,185,129,0.16)', borderColor: 'rgba(16,185,129,0.35)' },
                    isLoading && { opacity: 0.5 },
                  ]}
                >
                  <Mic size={16} color={isDark ? '#34D399' : '#087248'} />
                </Pressable>
                <Pressable
                  onPress={() => setVoiceMode('conversation')}
                  disabled={isLoading}
                  accessibilityRole="button"
                  accessibilityLabel="Trò chuyện Voice với FinAI"
                  style={[
                    styles.composerVoicePill,
                    isDark && { backgroundColor: 'rgba(16,185,129,0.16)', borderColor: 'rgba(16,185,129,0.35)' },
                    isLoading && { opacity: 0.5 },
                  ]}
                >
                  <AudioLines size={16} color={isDark ? '#34D399' : '#087248'} />
                </Pressable>
              </View>
            )}
            {isLoading && requestAbortRef.current ? (
              <Pressable
                onPress={handleCancelWait}
                accessibilityRole="button"
                accessibilityLabel="Dừng phản hồi FinAI"
                style={({ pressed }) => [
                  styles.sendBtn,
                  styles.stopBtn,
                  isDark && styles.stopBtnDark,
                  pressed && styles.pressed,
                ]}
              >
                <View style={[styles.stopSquare, isDark && styles.stopSquareDark]} />
              </Pressable>
            ) : (
              <Pressable
                onPress={() => handleSend()}
                disabled={!inputQuery.trim() || isLoading}
                accessibilityRole="button"
                accessibilityLabel="Gửi tin nhắn"
                style={({ pressed }) => [
                  styles.sendBtn,
                  inputQuery.trim() && !isLoading ? styles.sendBtnActive : styles.sendBtnDisabled,
                  inputQuery.trim() && !isLoading && isDark && { backgroundColor: themeColors.accentGreen },
                !inputQuery.trim() && isDark && { backgroundColor: themeColors.surfaceSubtle },
                pressed && styles.pressed,
              ]}
            >
              <Text style={styles.sendIcon}>↑</Text>
            </Pressable>
          )}
        </View>
        )}
      </View>

      {/* ── MODAL LỊCH SỬ HỘI THOẠI (CHAT CONVERSATIONS) ── */}
      <Modal visible={isHistoryModalVisible} transparent animationType="slide">
        <View style={styles.modalOverlay}>
          <View style={[styles.modalSheet, isDark && { backgroundColor: themeColors.surface }]}>
            <View style={[styles.modalHeader, isDark && { borderBottomColor: themeColors.cardBorder }]}>
              <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
                <FinanceIcon name="clock" size={20} color={isDark ? themeColors.accentGreen : '#059669'} />
                <Text style={[styles.modalTitle, isDark && { color: themeColors.textPrimary }]}>Lịch sử hội thoại</Text>
              </View>
              <Pressable onPress={() => setIsHistoryModalVisible(false)} hitSlop={10}>
                <Text style={[styles.modalCloseText, isDark && { color: themeColors.textSecondary }]}>Đóng</Text>
              </Pressable>
            </View>

            <ScrollView style={styles.sessionsList} showsVerticalScrollIndicator={false}>
              {loadingConversations ? (
                <View style={styles.sessionsLoadingBox}>
                  <ActivityIndicator size="small" color={isDark ? themeColors.accentGreen : '#00A86B'} />
                  <Text style={[styles.sessionsLoadingText, isDark && { color: themeColors.textSecondary }]}>Đang nạp lịch sử...</Text>
                </View>
              ) : conversations.length === 0 ? (
                <View style={styles.emptySessionsBox}>
                  <Text style={styles.emptySessionsEmoji}>💬</Text>
                  <Text style={[styles.emptySessionsTitle, isDark && { color: themeColors.textPrimary }]}>Chưa có cuộc trò chuyện nào</Text>
                  <Text style={[styles.emptySessionsDesc, isDark && { color: themeColors.textSecondary }]}>
                    Bắt đầu nhắn tin với FinAI để lưu lại lịch sử tư vấn và hành động tài chính.
                  </Text>
                </View>
              ) : (
                conversations.map((conv) => {
                  const isCurrent = currentConversationId === conv.conversationId;
                  return (
                    <Pressable
                      key={conv.conversationId}
                      onPress={() => handleSelectConversation(conv)}
                      style={({ pressed }) => [
                        styles.sessionItemRow,
                        isDark && { backgroundColor: themeColors.surfaceSubtle, borderColor: themeColors.cardBorder },
                        isCurrent && styles.sessionItemRowActive,
                        isCurrent && isDark && { borderColor: themeColors.accentGreen, backgroundColor: 'rgba(52, 211, 153, 0.12)' },
                        pressed && styles.pressed,
                      ]}
                    >
                      <View style={styles.sessionItemLeft}>
                        <View
                          style={[
                            styles.sessionIconBox,
                            isDark && { backgroundColor: themeColors.surface },
                            isCurrent && styles.sessionIconBoxActive,
                            isCurrent && isDark && { backgroundColor: 'rgba(52, 211, 153, 0.16)' },
                          ]}
                        >
                          <FinanceIcon
                            name="spark"
                            size={16}
                            color={isCurrent ? (isDark ? themeColors.accentGreen : '#059669') : isDark ? themeColors.textMuted : '#64748B'}
                          />
                        </View>
                        <View style={{ flex: 1 }}>
                          <Text
                            style={[
                              styles.sessionTitle,
                              isDark && { color: themeColors.textPrimary },
                              isCurrent && styles.sessionTitleActive,
                              isCurrent && isDark && { color: themeColors.accentGreen },
                            ]}
                            numberOfLines={1}
                          >
                            {conv.title || 'Cuộc hội thoại tài chính'}
                          </Text>
                          <Text style={[styles.sessionDate, isDark && { color: themeColors.textMuted }]}>
                            {conv.createdAt ? new Date(conv.createdAt).toLocaleDateString('vi-VN') : 'Gần đây'}
                          </Text>
                        </View>
                      </View>
                      {isCurrent && (
                        <Text
                          style={[
                            styles.currentSessionTag,
                            isDark && { backgroundColor: 'rgba(52, 211, 153, 0.2)', color: themeColors.accentGreen },
                          ]}
                        >
                          Đang mở
                        </Text>
                      )}
                      <Pressable accessibilityRole="button" accessibilityLabel={`Xóa cuộc trò chuyện ${conv.title || ''}`.trim()}
                        hitSlop={8} onPress={event => { event.stopPropagation(); handleDeleteConversation(conv); }}>
                        <Trash2 size={19} color={isDark ? themeColors.textMuted : '#64748B'} />
                      </Pressable>
                    </Pressable>
                  );
                })
              )}
            </ScrollView>

            <View style={styles.modalFooter}>
              <Pressable
                onPress={handleNewChat}
                style={({ pressed }) => [styles.startNewChatBtn, pressed && styles.pressed]}
              >
                <FinanceIcon name="plus" size={16} color="#FFFFFF" />
                <Text style={styles.startNewChatBtnText}>Tạo cuộc trò chuyện mới</Text>
              </Pressable>
            </View>
          </View>
        </View>
      </Modal>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  composerVoiceActions: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  composerVoicePill: {
    width: 34,
    height: 34,
    borderRadius: 17,
    borderWidth: 1,
    borderColor: '#CCEBD8',
    backgroundColor: '#ECFDF5',
    alignItems: 'center',
    justifyContent: 'center',
  },
  clearInputBtn: {
    width: 26,
    height: 26,
    borderRadius: 13,
    alignItems: 'center',
    justifyContent: 'center',
  },
  voiceRecordingBar: {
    backgroundColor: '#ECFDF5',
    borderColor: '#A7F3D0',
    justifyContent: 'space-between',
    paddingVertical: 7,
  },
  voiceRecordingBarError: {
    backgroundColor: '#FEF2F2',
    borderColor: '#FECACA',
  },
  voiceRecordingBarDark: {
    backgroundColor: 'rgba(6, 78, 59, 0.45)',
    borderColor: 'rgba(16, 185, 129, 0.45)',
  },
  voiceRecordingLeft: {
    flex: 1,
    minWidth: 0,
    justifyContent: 'center',
  },
  voiceWaveform: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingRight: 10,
    height: 26,
  },
  voiceWaveBar: {
    width: 3.5,
    borderRadius: 99,
  },
  voiceInlineStatus: {
    fontSize: 13,
    fontWeight: '600',
    color: '#065F46',
  },
  voiceInlineStatusError: {
    color: '#B91C1C',
  },
  voiceRecordingRight: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  voiceTimerText: {
    fontSize: 13,
    fontWeight: '600',
    color: '#334155',
    fontVariant: ['tabular-nums'],
    minWidth: 34,
    textAlign: 'right',
  },
  voiceCancelCircle: {
    width: 30,
    height: 30,
    borderRadius: 15,
    backgroundColor: 'rgba(15,23,42,0.06)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  voiceStopCircle: {
    backgroundColor: '#007F53',
  },
  screen: {
    flex: 1,
    backgroundColor: '#FAFCFB',
  },
  header: {
    backgroundColor: '#FFFFFF',
    paddingHorizontal: 16,
    paddingBottom: 12,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    borderBottomWidth: 1,
    borderBottomColor: '#F1F5F9',
  },
  headerLeft: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  backBtn: {
    width: 38,
    height: 38,
    borderRadius: 19,
    backgroundColor: '#F0FDF4',
    alignItems: 'center',
    justifyContent: 'center',
  },
  copilotBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
  },
  avatarMiniWrap: {
    width: 40,
    height: 40,
    borderRadius: 20,
    backgroundColor: 'transparent',
    alignItems: 'center',
    justifyContent: 'center',
    overflow: 'hidden',
  },
  avatarMiniImg: {
    width: '100%',
    height: '100%',
    borderRadius: 20,
  },
  headerTitle: {
    fontSize: 16,
    fontWeight: '700',
    color: '#064E3B',
    letterSpacing: -0.3,
  },
  headerSubtitle: {
    fontSize: 12,
    color: '#059669',
    marginTop: 1,
  },
  headerRightActions: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  headerBtn: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: '#F0FDF4',
    alignItems: 'center',
    justifyContent: 'center',
  },
  headerBtnPrimary: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    backgroundColor: '#059669',
    paddingHorizontal: 12,
    paddingVertical: 7,
    borderRadius: 18,
  },
  newChatText: {
    fontSize: 12,
    fontWeight: '600',
    color: '#FFFFFF',
  },
  pressed: {
    opacity: 0.7,
  },
  chatScrollContent: {
    padding: 16,
    paddingBottom: 24,
  },
  welcomeIntroBox: {
    alignItems: 'center',
    paddingVertical: 10,
  },
  heroBannerWrapper: {
    width: '100%',
    height: 120,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 8,
  },
  heroBannerImage: {
    width: '100%',
    height: 120,
  },
  welcomeMainTitle: {
    fontSize: 19,
    fontWeight: '800',
    color: '#0F172A',
    textAlign: 'center',
    lineHeight: 27,
    marginBottom: 6,
    paddingHorizontal: 8,
  },
  welcomeHighlightTitle: {
    color: '#059669',
  },
  titleUnderline: {
    width: 48,
    height: 3,
    backgroundColor: '#059669',
    borderRadius: 2,
    marginBottom: 12,
  },
  welcomeSubDesc: {
    fontSize: 13,
    color: '#64748B',
    textAlign: 'center',
    lineHeight: 19,
    paddingHorizontal: 12,
    marginBottom: 20,
  },
  quickGrid: {
    width: '100%',
    gap: 10,
  },
  quickCard: {
    backgroundColor: '#FFFFFF',
    borderRadius: 14,
    padding: 12,
    borderWidth: 1,
    borderColor: '#E2E8F0',
  },
  quickCardPressed: {
    backgroundColor: '#F0FDF4',
    borderColor: '#059669',
  },
  quickCardHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    marginBottom: 4,
  },
  quickIconWrap: {
    width: 28,
    height: 28,
    borderRadius: 8,
    backgroundColor: '#ECFDF5',
    alignItems: 'center',
    justifyContent: 'center',
  },
  quickCardTitle: {
    fontSize: 14,
    fontWeight: '600',
    color: '#0F172A',
  },
  quickCardDesc: {
    fontSize: 12,
    color: '#64748B',
    lineHeight: 17,
  },
  messageRow: {
    flexDirection: 'row',
    marginVertical: 6,
    gap: 10,
    alignItems: 'flex-start',
  },
  messageRowUser: {
    justifyContent: 'flex-end',
  },
  messageRowAi: {
    justifyContent: 'flex-start',
  },
  messageAiAvatar: {
    width: 32,
    height: 32,
    borderRadius: 16,
    backgroundColor: 'transparent',
    alignItems: 'center',
    justifyContent: 'center',
    overflow: 'hidden',
    marginTop: 2,
  },
  finAiAvatarImg: {
    width: '100%',
    height: '100%',
    borderRadius: 16,
  },
  bubble: {
    maxWidth: '82%',
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: 16,
  },
  bubbleUser: {
    backgroundColor: '#059669',
    borderBottomRightRadius: 4,
  },
  bubbleAi: {
    backgroundColor: '#FFFFFF',
    borderTopLeftRadius: 4,
    borderWidth: 1,
    borderColor: '#E2E8F0',
  },
  aiTagRow: {
    marginBottom: 4,
  },
  aiTagText: {
    fontSize: 10,
    fontWeight: '700',
    color: '#059669',
    letterSpacing: 0.5,
  },
  messageText: {
    fontSize: 14,
    lineHeight: 20,
  },
  messageTextUser: {
    color: '#FFFFFF',
  },
  messageTextAi: {
    color: '#1E293B',
  },
  actionsContainer: {
    marginTop: 8,
    width: '100%',
  },
  typingBubble: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    paddingVertical: 12,
  },
  typingText: {
    fontSize: 13,
    color: '#059669',
    fontStyle: 'italic',
    flexShrink: 1,
  },
  cancelWaitBtn: {
    borderWidth: 1,
    borderColor: '#94A3B8',
    borderRadius: 8,
    paddingHorizontal: 8,
    paddingVertical: 5,
  },
  cancelWaitText: {
    color: '#475569',
    fontSize: 12,
    fontWeight: '600',
  },
  composerContainer: {
    backgroundColor: '#FFFFFF',
    borderTopWidth: 1,
    borderTopColor: '#F1F5F9',
    paddingHorizontal: 16,
    paddingTop: 10,
  },
  composerBar: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#F8FAFC',
    borderRadius: 22,
    borderWidth: 1,
    borderColor: '#E2E8F0',
    paddingHorizontal: 14,
    paddingVertical: 6,
    gap: 8,
  },
  composerInput: {
    flex: 1,
    fontSize: 14,
    color: '#0F172A',
    maxHeight: 90,
    paddingVertical: 4,
  },
  sendBtn: {
    width: 32,
    height: 32,
    borderRadius: 16,
    alignItems: 'center',
    justifyContent: 'center',
  },
  sendBtnActive: {
    backgroundColor: '#059669',
  },
  sendBtnDisabled: {
    backgroundColor: '#CBD5E1',
  },
  stopBtn: {
    backgroundColor: '#0F172A',
  },
  stopBtnDark: {
    backgroundColor: '#F1F5F9',
  },
  stopSquare: {
    width: 11,
    height: 11,
    borderRadius: 2.5,
    backgroundColor: '#FFFFFF',
  },
  stopSquareDark: {
    backgroundColor: '#0F172A',
  },
  sendIcon: {
    color: '#FFFFFF',
    fontSize: 18,
    fontWeight: '700',
    lineHeight: 22,
  },
  modalOverlay: {
    flex: 1,
    backgroundColor: 'rgba(15, 23, 42, 0.45)',
    justifyContent: 'flex-end',
  },
  modalSheet: {
    backgroundColor: '#FFFFFF',
    borderTopLeftRadius: 24,
    borderTopRightRadius: 24,
    maxHeight: '80%',
    paddingBottom: 24,
  },
  modalHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 20,
    paddingVertical: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#F1F5F9',
  },
  modalTitle: {
    fontSize: 16,
    fontWeight: '700',
    color: '#0F172A',
  },
  modalCloseText: {
    fontSize: 14,
    fontWeight: '600',
    color: '#64748B',
  },
  sessionsList: {
    paddingHorizontal: 16,
    paddingTop: 12,
  },
  sessionsLoadingBox: {
    paddingVertical: 32,
    alignItems: 'center',
    gap: 10,
  },
  sessionsLoadingText: {
    fontSize: 13,
    color: '#64748B',
  },
  emptySessionsBox: {
    paddingVertical: 40,
    alignItems: 'center',
    paddingHorizontal: 24,
  },
  emptySessionsEmoji: {
    fontSize: 36,
    marginBottom: 10,
  },
  emptySessionsTitle: {
    fontSize: 15,
    fontWeight: '700',
    color: '#0F172A',
    marginBottom: 6,
  },
  emptySessionsDesc: {
    fontSize: 13,
    color: '#64748B',
    textAlign: 'center',
    lineHeight: 19,
  },
  sessionItemRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    padding: 12,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: '#E2E8F0',
    backgroundColor: '#FFFFFF',
    marginBottom: 8,
  },
  sessionItemRowActive: {
    borderColor: '#059669',
    backgroundColor: '#F0FDF4',
  },
  sessionItemLeft: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    flex: 1,
  },
  sessionIconBox: {
    width: 32,
    height: 32,
    borderRadius: 8,
    backgroundColor: '#F1F5F9',
    alignItems: 'center',
    justifyContent: 'center',
  },
  sessionIconBoxActive: {
    backgroundColor: '#ECFDF5',
  },
  sessionTitle: {
    fontSize: 13,
    fontWeight: '600',
    color: '#1E293B',
  },
  sessionTitleActive: {
    color: '#059669',
  },
  sessionDate: {
    fontSize: 11,
    color: '#94A3B8',
    marginTop: 2,
  },
  currentSessionTag: {
    fontSize: 11,
    fontWeight: '600',
    color: '#059669',
    backgroundColor: '#ECFDF5',
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 6,
  },
  modalFooter: {
    paddingHorizontal: 16,
    paddingTop: 12,
  },
  startNewChatBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    backgroundColor: '#059669',
    paddingVertical: 12,
    borderRadius: 12,
  },
  startNewChatBtnText: {
    fontSize: 14,
    fontWeight: '700',
    color: '#FFFFFF',
  },
});
