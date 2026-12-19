import { expect, test } from '@playwright/test';
import { getAiHttpError as webError } from '../frontend-web/src/modules/ai-assistant/api/aiHttpError';
import { getAiHttpError as appError } from '../frontend-app/src/modules/ai-assistant/api/aiHttpError';

test('Web and Mobile map the same safe HTTP messages', () => {
  const cases = [
    { status: 400, code: 'INVALID_REQUEST' },
    { status: 401, code: 'AUTHENTICATION_ERROR' },
    { status: 403, code: 'AUTHORIZATION_ERROR' },
    { status: 429, code: 'AI_RATE_LIMITED' },
    { status: 429, upstream: 'AI_QUOTA_EXCEEDED', code: 'AI_QUOTA_EXCEEDED' },
    { status: 500, code: 'AI_INTERNAL_ERROR' },
    { status: 503, code: 'AI_PROVIDER_UNAVAILABLE' },
    { status: 504, code: 'AI_TIMEOUT' },
    { status: 524, code: 'AI_TIMEOUT' },
  ];
  for (const { status, upstream, code } of cases) {
    const body = { errorCode: upstream, message: 'private-provider-host.example', requestId: 'contract-test' };
    const result = appError(status, body, null, '15');
    expect(result).toEqual(webError(status, body, null, '15'));
    expect(result.code).toBe(code);
    expect(result.requestId).toBe('contract-test');
    expect(result.retryAfterSeconds).toBe(15);
    expect(result.message).not.toContain('private-provider-host');
  }
});

test('Web and Mobile ignore unapproved upstream details in recoverable errors', () => {
  const sentinel = 'P01_SYNTHETIC_PRIVATE';
  const payloads = [
    "TypeError: P01_SYNTHETIC_PRIVATE\n    at provider (/app/internal.py:10)",
    "http://provider.internal/v1?trace=P01_SYNTHETIC_PRIVATE",
    "Authorization: Bearer P01_SYNTHETIC_PRIVATE",
    "API key sk-P01_SYNTHETIC_PRIVATE",
    "INVALID_ARGUMENT: provider detail P01_SYNTHETIC_PRIVATE",
    "email P01_SYNTHETIC_PRIVATE@example.invalid",
  ];
  for (const map of [webError, appError]) {
    for (const status of [400, 409, 422, 429, 502, 503]) {
      for (const detail of payloads) {
        const failure = map(status, {
          message: detail,
          requestId: 'AIza' + 'X'.repeat(35),
          validationErrors: { nested: detail },
          stack: detail,
          errorCode: sentinel,
          retryAfterSeconds: { toString: sentinel },
        }, 'web-100-test');
        expect(JSON.stringify(failure)).not.toContain(sentinel);
        expect(failure.requestId).toBe('web-100-test');
        expect(failure.retryAfterSeconds).toBeUndefined();
        expect(failure.message).not.toBe(detail);
      }
    }
    const safeMessage = 'Mã yêu cầu đã được dùng cho nội dung khác.';
    expect(map(400, { errorCode: 'INVALID_REQUEST', message: safeMessage }).message).toBe(safeMessage);
    const staleMessage = 'Hội thoại đã thay đổi hoặc lựa chọn đã hết hạn. Vui lòng tải lại hội thoại.';
    expect(map(409, { errorCode: 'AI_DRAFT_STALE', message: staleMessage }).message).toBe(staleMessage);
    const budgetConflict = 'Danh mục này đã có hạn mức trong kỳ. Bạn có muốn cập nhật hạn mức hiện có không?';
    expect(map(409, { errorCode: 'FINAI_STALE_PROPOSAL', message: budgetConflict }).message).toBe(budgetConflict);
    expect(map(429, { errorCode: 'AI_QUOTA_EXCEEDED' }).code).toBe('AI_QUOTA_EXCEEDED');
  }
});
