import { API_BASE_URL, authFetch, authStorage } from '../../auth/api/authApi';
import { imageUploadForm, withPreparedImageUpload, type ImageUploadFile } from '../../core/utils/imageUpload';

export type ScannedInvoice = {
  merchant: string;
  total: string;
  category: string;
  accuracy: string;
};

export const sampleScannedInvoice: ScannedInvoice = {
  merchant: 'WinMart+',
  total: '120.000 đ',
  category: 'Ăn uống',
  accuracy: '98%',
};

export interface OcrReceiptResult {
  id: string;
  imageUrl?: string;
  thumbnailUrl?: string;
  kind: 'paid' | 'draft' | 'unknown' | 'not_receipt' | 'low_quality' | 'handwritten';
  merchantName?: string;
  transactionDate?: string;
  transactionTime?: string;
  totalAmount?: number;
  currency: string;
  confidence: number;
  needsReview: boolean;
  rejectReason?: string;
  aiCategoryId?: string;
  aiCategoryName?: string;
  transactionId?: string;
  isProcessed?: boolean;
  createdAt?: string;
}

export interface CreateTransactionFromOcrPayload {
  receiptId: string;
  accountId: string;
  categoryId?: string;
  description?: string;
  note?: string;
  overrideAmount?: number;
}

async function uploadReceipt(file: ImageUploadFile): Promise<OcrReceiptResult> {
  let token = authStorage.getToken();
  if (!token) {
    token = await authStorage.refreshAccessToken();
  }
  if (!token) {
    throw new Error('Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.');
  }

  const formData = await imageUploadForm(file, 'image');

  return new Promise<OcrReceiptResult>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', `${API_BASE_URL}/ocr/receipts`);
    xhr.setRequestHeader('Authorization', `Bearer ${token}`);

    xhr.onload = () => {
      try {
        const parsed = JSON.parse(xhr.responseText);
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve((parsed?.data || parsed) as OcrReceiptResult);
        } else {
          reject(new Error(parsed?.message || `Không thể nhận diện hóa đơn (HTTP ${xhr.status})`));
        }
      } catch {
        reject(new Error(`Lỗi phản hồi từ máy chủ OCR (${xhr.status})`));
      }
    };

    xhr.onerror = () => {
      reject(new Error('Lỗi kết nối mạng khi tải ảnh hóa đơn lên máy chủ.'));
    };

    xhr.ontimeout = () => {
      reject(new Error('Quá thời gian xử lý OCR. Vui lòng thử lại với ảnh rõ nét hơn.'));
    };

    xhr.timeout = 120000;
    xhr.send(formData);
  });
}

export const ocrApi = {
  /**
   * Định dạng URL ảnh hóa đơn trả về từ Backend
   */
  formatReceiptImageUrl(imageUrl?: string | null): string | null {
    if (!imageUrl || !imageUrl.trim()) return null;
    if (
      imageUrl.startsWith('http') ||
      imageUrl.startsWith('file:') ||
      imageUrl.startsWith('content:') ||
      imageUrl.startsWith('data:') ||
      imageUrl.startsWith('blob:')
    ) {
      return imageUrl;
    }
    const baseUrl = API_BASE_URL.replace('/api/v1', '');
    const cleanPath = imageUrl.startsWith('/') ? imageUrl : `/${imageUrl}`;
    return `${baseUrl}${cleanPath}`;
  },

  /**
   * Tải ảnh hóa đơn lên Backend để nhận diện OCR (/api/v1/ocr/receipts)
   */
  async scanReceipt(file: ImageUploadFile): Promise<OcrReceiptResult> {
    const isHeif = /^image\/hei[cf](?:-sequence)?$/i.test(file.type)
      || /\.hei[cf]$/i.test(file.name)
      || /\.hei[cf](?:[?#]|$)/i.test(file.uri);
    if (isHeif) {
      return withPreparedImageUpload({ ...file, type: 'image/heic' }, 'attachment', (prepared) => {
        if (prepared.type !== 'image/jpeg') {
          throw new Error('Không thể chuyển ảnh HEIC sang JPEG. Vui lòng chọn ảnh JPG hoặc PNG.');
        }
        return uploadReceipt(prepared);
      });
    }
    return uploadReceipt(file);
  },

  /**
   * Lấy lịch sử hóa đơn đã quét (/api/v1/ocr/receipts)
   */
  async getReceipts(page = 1, pageSize = 20): Promise<OcrReceiptResult[]> {
    try {
      const res = await authFetch(`${API_BASE_URL}/ocr/receipts?page=${page}&pageSize=${pageSize}`);
      if (!res.ok) return [];
      const json = await res.json();
      const raw = json?.data || json;
      return raw?.content || raw?.receipts || (Array.isArray(raw) ? raw : []);
    } catch {
      return [];
    }
  },

  /**
   * Tạo giao dịch thực tế từ hóa đơn OCR (/api/v1/ocr/receipts/{id}/create-transaction)
   */
  async createTransaction(payload: CreateTransactionFromOcrPayload): Promise<any> {
    const res = await authFetch(`${API_BASE_URL}/ocr/receipts/${payload.receiptId}/create-transaction`, {
      method: 'POST',
      body: JSON.stringify({
        receiptId: payload.receiptId,
        accountId: payload.accountId,
        categoryId: payload.categoryId,
        description: payload.description,
        note: payload.note,
        overrideAmount: payload.overrideAmount,
      }),
    });

    const json = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(json?.message || 'Không thể lưu giao dịch từ hóa đơn.');
    }
    return json?.data || json;
  },

  /**
   * Xóa hóa đơn khỏi lịch sử (/api/v1/ocr/receipts/{id})
   */
  async deleteReceipt(id: string): Promise<boolean> {
    try {
      const res = await authFetch(`${API_BASE_URL}/ocr/receipts/${id}`, {
        method: 'DELETE',
      });
      return res.ok;
    } catch {
      return false;
    }
  },
};
