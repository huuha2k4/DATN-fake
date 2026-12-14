import { postNativeMedia } from '../../core/utils/nativeMediaUpload';
import type { ImageUploadFile } from '../../core/utils/imageUpload';
import { API_BASE_URL, authFetch, authStorage } from '../../auth/api/authApi';

export interface UserProfileResponse {
  id: string;
  email: string;
  username: string | null;
  fullName: string;
  dateOfBirth?: string | null;
  avatarUrl: string | null;
  phone: string | null;
  subscriptionTier: string;
  mfaEnabled?: boolean;
  loginAlertEnabled?: boolean;
  createdAt?: string;
}

export interface ActiveLoginSession {
  id: string;
  deviceName: string | null;
  createdAt: string;
  expiresAt: string;
  current: boolean;
}

export interface EndedLoginSession {
  id: string;
  deviceName: string | null;
  endedAt: string;
  status: 'LOGGED_OUT' | 'EXPIRED';
}

export interface LoginSessionOverview {
  devices: ActiveLoginSession[];
  history: EndedLoginSession[];
}

export const userProfileApi = {
  /**
   * Lấy thông tin tài khoản người dùng hiện tại từ Backend (/api/v1/users/me)
   */
  async getProfile(): Promise<UserProfileResponse | null> {
    if (!authStorage.getToken()) return null;
    const epoch = authStorage.sessionEpoch();

    try {
      const response = await authFetch(`${API_BASE_URL}/users/me`);

      if (!response.ok) return null;
      const data: UserProfileResponse = await response.json();
      if (epoch !== authStorage.sessionEpoch()) return null;

      const currentUser = authStorage.getUser();
      if (currentUser) {
        authStorage.updateUser({
          fullName: data.fullName || currentUser.fullName,
          avatarUrl: data.avatarUrl || currentUser.avatarUrl,
          phone: data.phone || currentUser.phone,
          subscriptionTier: data.subscriptionTier || currentUser.subscriptionTier,
        });
      }

      return data;
    } catch {
      return null;
    }
  },

  /**
   * Cập nhật thông tin tài khoản người dùng (/api/v1/users/me)
   */
  async updateProfile(req: {
    fullName?: string;
    username?: string;
    password?: string;
    dateOfBirth?: string;
    phone?: string;
    preferredCurrency?: string;
    timezone?: string;
    language?: string;
    avatarUrl?: string | null;
  }): Promise<UserProfileResponse> {
    if (!authStorage.getToken()) throw new Error('Chưa đăng nhập');
    const epoch = authStorage.sessionEpoch();

    const response = await authFetch(`${API_BASE_URL}/users/me`, {
      method: 'PUT',
      body: JSON.stringify(req),
    });

    const resJson = await response.json();
    if (epoch !== authStorage.sessionEpoch()) throw new Error('Phiên đăng nhập đã thay đổi.');
    if (!response.ok) {
      throw new Error(resJson?.message || 'Không thể cập nhật hồ sơ');
    }

    const updated = resJson?.data || resJson;

    // Cập nhật local authStorage
    const currentUser = authStorage.getUser();
    if (currentUser) {
      authStorage.updateUser({
        fullName: updated.fullName || currentUser.fullName,
        username: updated.username || currentUser.username,
        dateOfBirth: updated.dateOfBirth !== undefined ? updated.dateOfBirth : currentUser.dateOfBirth,
        avatarUrl: updated.avatarUrl !== undefined ? updated.avatarUrl : currentUser.avatarUrl,
        phone: updated.phone || currentUser.phone,
      });
    }

    return updated;
  },

  /**
   * Xóa avatar người dùng trên hệ thống (/api/v1/users/me/avatar)
   */
  async deleteAvatar(): Promise<void> {
    if (!authStorage.getToken()) throw new Error('Chưa đăng nhập');
    const epoch = authStorage.sessionEpoch();

    const response = await authFetch(`${API_BASE_URL}/users/me/avatar`, {
      method: 'DELETE',
    });

    if (!response.ok && response.status !== 204) {
      throw new Error('Không thể xóa ảnh đại diện');
    }

    if (epoch === authStorage.sessionEpoch()) {
      authStorage.updateUser({ avatarUrl: null });
    }
  },

  /**
   * Upload avatar image trực tiếp qua FormData multipart (/api/v1/users/me/avatar)
   * Sử dụng XMLHttpRequest để tránh lỗi "Unsupported FormDataPart implementation" của fetch trên Expo/WinterCG
   */
  async uploadAvatar(fileData: Partial<ImageUploadFile> & { uri: string }): Promise<UserProfileResponse> {
    const epoch = authStorage.sessionEpoch();
    const updated = await postNativeMedia<UserProfileResponse>(
      `${API_BASE_URL}/users/me/avatar`,
      { ...fileData, name: fileData.name || 'avatar.jpg', type: fileData.type || 'image/jpeg' }, 'avatar',
    );
    if (authStorage.sessionEpoch() === epoch && authStorage.getUser()) {
      authStorage.updateUser({
        avatarUrl: updated.avatarUrl || authStorage.getUser()?.avatarUrl || null,
      });
    }
    return updated;
  },

  /**
   * Lấy danh sách thiết bị đang đăng nhập (/api/v1/auth/devices)
   */
  async getActiveDevices(signal?: AbortSignal): Promise<LoginSessionOverview> {
    const response = await authFetch(`${API_BASE_URL}/auth/devices`, { signal });
    if (!response.ok) throw new Error('Session list is unavailable');
    const data: Partial<LoginSessionOverview> = await response.json();
    if (!Array.isArray(data.devices) || (data.history != null && !Array.isArray(data.history))) {
      throw new Error('Invalid session list');
    }
    return { devices: data.devices, history: data.history ?? [] };
  },

  /**
   * Đổi mật khẩu tài khoản (/api/v1/users/me/change-password)
   */
  async changePassword(req: { currentPassword: string; newPassword: string }): Promise<{ message: string }> {
    const token = authStorage.getToken();
    if (!token) throw new Error('Chưa đăng nhập');

    const res = await fetch(`${API_BASE_URL}/users/me/change-password`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(req),
    });

    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.message || 'Đổi mật khẩu thất bại, vui lòng kiểm tra lại');
    }

    return data;
  },

  /**
   * Cập nhật cài đặt bảo mật 2FA và Cảnh báo đăng nhập (/api/v1/users/me/security-settings)
   */
  async updateSecuritySettings(req: { twoFactorEnabled?: boolean; loginAlertEnabled?: boolean }): Promise<any> {
    const token = authStorage.getToken();
    if (!token) throw new Error('Chưa đăng nhập');

    const res = await fetch(`${API_BASE_URL}/users/me/security-settings`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(req),
    });

    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.message || 'Cập nhật bảo mật thất bại');
    }
    return data;
  },

  /**
   * Tạo đường dẫn avatar đầy đủ
   */
  formatAvatarUrl(avatarUrl: string | null | undefined): string | null {
    if (!avatarUrl || avatarUrl.trim() === '') return null;
    if (avatarUrl.startsWith('http')) return avatarUrl;

    // Nếu đường dẫn tương đối từ backend, gắn kèm origin của backend API_BASE_URL
    const baseUrl = API_BASE_URL.replace('/api/v1', '');
    const cleanPath = avatarUrl.startsWith('/') ? avatarUrl : `/${avatarUrl}`;
    return `${baseUrl}${cleanPath}`;
  },
};

