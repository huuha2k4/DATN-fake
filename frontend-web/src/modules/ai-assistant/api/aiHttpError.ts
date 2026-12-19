const messages: Record<string, string> = {
  AI_TIMEOUT: 'FinAI chưa xử lý kịp yêu cầu. Vui lòng thử lại.',
  AI_RATE_LIMITED: 'FinAI đang nhận quá nhiều yêu cầu. Vui lòng thử lại sau.',
  AI_QUOTA_EXCEEDED: 'Hạn mức AI hiện đã hết. Vui lòng thử lại khi hạn mức được khôi phục.',
  AI_PROVIDER_UNAVAILABLE: 'Dịch vụ AI đang tạm gián đoạn. Vui lòng thử lại sau.',
  AI_DATA_ACCESS_DENIED: 'Dữ liệu này không còn khả dụng hoặc bạn không có quyền truy cập.',
  AI_INTERNAL_ERROR: 'FinAI chưa thể xử lý yêu cầu. Vui lòng thử lại sau.',
  AUTHENTICATION_ERROR: 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.',
  AUTHORIZATION_ERROR: 'Bạn không có quyền thực hiện yêu cầu này.',
  INVALID_REQUEST: 'Yêu cầu không hợp lệ. Vui lòng kiểm tra lại nội dung.',
  BUSINESS_CONFLICT: 'Không thể thực hiện yêu cầu do xung đột dữ liệu.',
  AI_REQUEST_IN_PROGRESS: 'FinAI vẫn đang xử lý câu hỏi này. Vui lòng chờ trước khi thử lại.',
  AI_DRAFT_STALE: 'Lựa chọn đã hết hạn hoặc hội thoại đã thay đổi. Vui lòng mở lại hội thoại.',
};

const approvedServerMessages: Record<string, readonly string[]> = {
  INVALID_REQUEST: [
    'Dữ liệu không hợp lệ',
    'Dữ liệu gửi đến FinAI không hợp lệ.',
    'Yêu cầu gửi đến FinAI không hợp lệ.',
    'Mã yêu cầu FinAI không hợp lệ.',
    'Mã yêu cầu đã được dùng cho nội dung khác.',
    'Số dư Ví của em không đủ để đóng góp',
    'Số dư ví của bé không đủ để chi tiêu',
    'Số dư quỹ nhóm không đủ để cấp cho bé',
    'Vui lòng chọn ví cá nhân để trừ tiền nạp cho bé',
    'Số dư ví cá nhân không đủ để nạp cho bé',
  ],
  BUSINESS_CONFLICT: [
    'Only a pending action can be cancelled',
    'Danh mục này đã có hạn mức trong kỳ. Bạn có muốn cập nhật hạn mức hiện có không?',
  ],
  AI_REQUEST_IN_PROGRESS: ['Yêu cầu FinAI này đang được xử lý.'],
  AI_DRAFT_STALE: ['Hội thoại đã thay đổi hoặc lựa chọn đã hết hạn. Vui lòng tải lại hội thoại.'],
  AI_TIMEOUT: ['Phân tích AI chưa xử lý kịp yêu cầu.'],
  AI_PROVIDER_UNAVAILABLE: [
    'Nhà cung cấp AI đang tạm gián đoạn. Vui lòng thử lại sau.',
    'Không thể kết nối đến dịch vụ FinAI lúc này. Vui lòng thử lại sau.',
    'Dịch vụ phân tích tài chính đang tạm gián đoạn.',
  ],
  AI_INTERNAL_ERROR: ['FinAI trả về phản hồi không hợp lệ.'],
};

function isRequestId(value: unknown): value is string {
  return typeof value === 'string' && /^[A-Za-z0-9_-]{1,64}$/.test(value)
    && !/^(?:AIza[A-Za-z0-9_-]{25,}|sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9_-]{16,})$/.test(value);
}

export function getAiHttpError(status: number, body: unknown, requestHeader?: string | null, retryHeader?: string | null) {
  const data = body && typeof body === 'object' ? body as Record<string, unknown> : {};
  const candidate = data.errorCode;
  const fallback = status === 401 ? 'AUTHENTICATION_ERROR'
    : status === 403 || status === 404 ? 'AUTHORIZATION_ERROR'
      : status === 409 ? 'BUSINESS_CONFLICT'
        : status === 400 || status === 422 ? 'INVALID_REQUEST'
          : status === 429 ? 'AI_RATE_LIMITED'
            : [408, 504, 524].includes(status) ? 'AI_TIMEOUT'
              : status === 502 || status === 503 || status >= 520 ? 'AI_PROVIDER_UNAVAILABLE'
                : 'AI_INTERNAL_ERROR';
  const code = typeof candidate === 'string' && Object.prototype.hasOwnProperty.call(messages, candidate)
    ? candidate : fallback;
  const requestId = [data.requestId, requestHeader].find(isRequestId);
  const retryValue = data.retryAfterSeconds ?? retryHeader;
  const retry = typeof retryValue === 'number' || (typeof retryValue === 'string' && /^\d+$/.test(retryValue.trim()))
    ? Number(retryValue) : 0;
  const retryAfterSeconds = Number.isSafeInteger(retry) && retry > 0 ? retry : undefined;
  const message = typeof data.message === 'string' && approvedServerMessages[code]?.includes(data.message)
    ? data.message : messages[code];
  return { code, message, requestId, retryAfterSeconds };
}
