import { useState, useRef, useEffect } from 'react';
import { getStoredUser, storeUpdatedUser, type User } from '../../auth/api/authApi';
import { getWebSessionEpoch } from '../../core/api/sessionSignal';
import { userApi, type UpdateProfileRequest, type UserProfile } from '../../user/api/userApi';
import { FinanceIcon } from '../../core/components/FinanceIcon';
import { BirthDatePicker } from '../../core/components/BirthDatePicker';
import './ProfileScreen.css';

interface ProfileScreenProps {
  onLogout?: () => void;
}

// Helper function để lấy username chuẩn xác (tránh fallback nhầm cả chuỗi email có @)
function formatCleanUsername(username?: string | null, email?: string | null): string {
  if (username && !username.includes('@')) {
    return username;
  }
  if (email && email.includes('@')) {
    return email.split('@')[0];
  }
  return username || '';
}

function profileForm(user: User | null) {
  return {
    fullName: user?.fullName || '',
    username: formatCleanUsername(user?.username, user?.email),
    email: user?.email || '',
    phone: user?.phone || '',
    dateOfBirth: user?.dateOfBirth || '',
    preferredCurrency: user?.preferredCurrency || 'VND',
    timezone: user?.timezone || 'Asia/Ho_Chi_Minh',
    language: user?.language || 'vi-VN',
  };
}

function profileUpdate(form: ReturnType<typeof profileForm>): UpdateProfileRequest {
  return {
    fullName: form.fullName.trim(),
    phone: form.phone.trim() || undefined,
    dateOfBirth: form.dateOfBirth || undefined,
    preferredCurrency: form.preferredCurrency,
    timezone: form.timezone,
    language: form.language,
  };
}

function mergeProfile(current: User, profile: UserProfile): User {
  return {
    ...current,
    ...profile,
    username: formatCleanUsername(profile.username, profile.email),
    lastLoginAt: profile.lastLoginAt ?? current.lastLoginAt,
  };
}

export function ProfileScreen({ onLogout: _onLogout }: ProfileScreenProps) {
  const [user, setUser] = useState<User | null>(getStoredUser);
  const [formData, setFormData] = useState(() => profileForm(user));
  const avatarPreview = userApi.getAvatarUrl(user?.avatarUrl);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [localAvatarPreview, setLocalAvatarPreview] = useState<string | null>(null);

  useEffect(() => {
    if (localAvatarPreview) {
      return () => URL.revokeObjectURL(localAvatarPreview);
    }
  }, [localAvatarPreview]);
  const [loading, setLoading] = useState(false);
  const [success, setSuccess] = useState('');
  const [error, setError] = useState('');
  const fileInputRef = useRef<HTMLInputElement>(null);
  const profileRead = useRef<AbortController | null>(null);

  const isAdmin = user?.systemRole === 'ADMIN';

  useEffect(() => {
    const controller = new AbortController();
    profileRead.current = controller;
    const epoch = getWebSessionEpoch();
    userApi.getCurrentUser(controller.signal)
      .then((fresh) => {
        const current = getStoredUser();
        if (controller.signal.aborted || getWebSessionEpoch() !== epoch || current?.id !== fresh.id) return;
        const merged = mergeProfile(current, fresh);
        setUser(merged);
        setFormData(profileForm(merged));
        storeUpdatedUser(merged);
      })
      .catch((err) => {
        if (!controller.signal.aborted) console.warn('Could not sync current user profile:', err);
      });
    return () => controller.abort();
  }, []);

  const handleAvatarClick = () => {
    fileInputRef.current?.click();
  };

  const handleAvatarChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (file) {
      if (file.size > 100 * 1024 * 1024) {
        setError('Kích thước ảnh đại diện không được vượt quá 100MB');
        return;
      }

      const allowedTypes = ['image/jpeg', 'image/jpg', 'image/png', 'image/gif', 'image/webp'];
      if (!allowedTypes.includes(file.type)) {
        setError('Định dạng ảnh không được hỗ trợ. Vui lòng chọn JPG, PNG, GIF hoặc WEBP');
        return;
      }

      setSelectedFile(file);
      
      setLocalAvatarPreview(URL.createObjectURL(file));
      setError('');
    }
  };

  const handleRemoveAvatar = async () => {
    if (!user || loading) return;
    profileRead.current?.abort();
    const epoch = getWebSessionEpoch();
    setError('');
    setSuccess('');
    try {
      setLoading(true);
      await userApi.deleteAvatar();
      if (getWebSessionEpoch() !== epoch || getStoredUser()?.id !== user.id) return;
      setSelectedFile(null);
      setLocalAvatarPreview(null);
      const updated = { ...user, avatarUrl: null };
      setUser(updated);
      storeUpdatedUser(updated);
      setSuccess('Đã xóa ảnh đại diện thành công');
    } catch (err: any) {
      setError(err.response?.data?.message || 'Không thể xóa ảnh đại diện');
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user || loading) return;
    profileRead.current?.abort();
    const epoch = getWebSessionEpoch();
    const stillCurrent = () => getWebSessionEpoch() === epoch && getStoredUser()?.id === user.id;
    const update = profileUpdate(formData);
    setError('');
    setSuccess('');
    setLoading(true);

    try {
      if (selectedFile) {
        try {
          const avatarResponse = await userApi.uploadAvatar(selectedFile);
          if (!stillCurrent()) return;
          if (!avatarResponse.avatarUrl) throw new Error('Máy chủ chưa trả về ảnh đại diện mới.');
          const updated = { ...user, avatarUrl: avatarResponse.avatarUrl };
          setUser(updated);
          storeUpdatedUser(updated);
          setSelectedFile(null);
          setLocalAvatarPreview(null);
          setSuccess('Đã cập nhật ảnh đại diện.');
          if (JSON.stringify(update) === JSON.stringify(profileUpdate(profileForm(user)))) return;
        } catch (uploadErr: any) {
          const uploadMsg = uploadErr.response?.data?.message || uploadErr.message || 'Lỗi khi tải ảnh đại diện';
          setError(`Lỗi ảnh đại diện: ${uploadMsg}`);
          return;
        }
      }

      const response = await userApi.updateProfile(update);
      const current = getStoredUser();
      if (!stillCurrent() || !current) return;
      const updated = mergeProfile(current, response);
      setUser(updated);
      storeUpdatedUser(updated);
      setSuccess('Cập nhật thông tin hồ sơ thành công!');
    } catch (err: any) {
      console.error('Update profile error:', err);
      const errMsg = err.response?.data?.message || err.message || 'Cập nhật thông tin thất bại';
      setError(errMsg);
    } finally {
      setLoading(false);
    }
  };

  if (!user) return null;

  return (
    <div className="profile-screen-container">

      {success && (
        <div className="profile-alert-banner success" role="status">
          <span>✓</span>
          <span>{success}</span>
        </div>
      )}

      {error && (
        <div className="profile-alert-banner error" role="alert">
          <span>⚠️</span>
          <span>{error}</span>
        </div>
      )}

      <div className="profile-card-layout">
        {/* Hero Avatar Row */}
        <div className="profile-hero-card">
          <div className="avatar-wrapper-relative">
            <div className="avatar-image-inner">
              <img
                src={localAvatarPreview || avatarPreview}
                alt={user.fullName || 'Avatar'}
                onError={(e) => {
                  if (e.currentTarget.getAttribute('src') !== '/default-avatar.png') {
                    e.currentTarget.src = '/default-avatar.png';
                  }
                }}
              />
            </div>
            <button
              type="button"
              className="avatar-badge-btn"
              onClick={handleAvatarClick}
              disabled={loading}
              title="Đổi ảnh đại diện"
              aria-label="Đổi ảnh đại diện"
            >
              📷
            </button>
            <input
              ref={fileInputRef}
              type="file"
              accept="image/jpeg,image/png,image/gif,image/webp"
              onChange={handleAvatarChange}
              style={{ display: 'none' }}
            />
          </div>

          <div className="profile-hero-meta">
            <h2>{user.fullName || (isAdmin ? 'Quản trị viên Finora' : 'Người dùng Finora')}</h2>
            <div className="profile-tags-row">
              <span className="tag-verified">
                <FinanceIcon name="shield" size={13} />
                {isAdmin ? 'Quản trị viên Hệ thống' : 'Đã xác thực'}
              </span>
              {!isAdmin && (
                <span className="tag-tier">
                  ⭐ {user.subscriptionTier || 'Gói Tiêu Chuẩn'}
                </span>
              )}
              <span className="tag-user-id" style={{ fontSize: '12px' }}>
                ID: {user.id ? `${user.id.slice(0, 8)}...` : 'N/A'}
              </span>
            </div>

            <div className="avatar-action-links">
              <button type="button" className="btn-upload-text" onClick={handleAvatarClick} disabled={loading}>
                Tải ảnh mới
              </button>
              {(localAvatarPreview || user.avatarUrl) && (
                <button type="button" className="btn-remove-avatar" onClick={handleRemoveAvatar} disabled={loading}>
                  Xóa ảnh đại diện
                </button>
              )}
            </div>
          </div>
        </div>

        {/* Profile Information Form */}
        <form onSubmit={handleSubmit} className="profile-form-body">
          <div className="form-grid-2col">
            <div className="profile-input-group">
              <label htmlFor="fullName">Họ và tên *</label>
              <input
                id="fullName"
                type="text"
                value={formData.fullName}
                onChange={(e) => setFormData({ ...formData, fullName: e.target.value })}
                required
                placeholder="Nguyễn Văn A"
              />
            </div>

            <div className="profile-input-group">
              <label htmlFor="username">
                <span>Tên đăng nhập (Username)</span>
                <span className="field-lock-badge">Cố định</span>
              </label>
              <input
                id="username"
                type="text"
                value={formData.username}
                disabled
                title="Tên đăng nhập không thể thay đổi sau khi tạo"
              />
            </div>
          </div>

          <div className="form-grid-2col">
            <div className="profile-input-group">
              <label htmlFor="email">
                <span>Địa chỉ Email</span>
                <span className="field-lock-badge">Đã liên kết</span>
              </label>
              <input
                id="email"
                type="email"
                value={formData.email}
                disabled
              />
            </div>

            <div className="profile-input-group">
              <label htmlFor="phone">Số điện thoại liên lạc</label>
              <input
                id="phone"
                type="tel"
                value={formData.phone}
                onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                placeholder="0912 345 678"
              />
            </div>

            <div className="profile-input-group">
              <label>Ngày sinh</label>
              <BirthDatePicker
                value={formData.dateOfBirth}
                onChange={(val) => setFormData({ ...formData, dateOfBirth: val })}
                placeholder="dd/mm/yyyy"
              />
            </div>
          </div>

          <div className="profile-actions-bar">
            <button
              type="button"
              className="btn-reset-changes"
              disabled={loading}
              onClick={() => {
                setFormData(profileForm(user));
                setSelectedFile(null);
                setLocalAvatarPreview(null);
                setError('');
                setSuccess('');
              }}
            >
              Đặt lại
            </button>
            <button
              type="submit"
              className="btn-save-profile"
              disabled={loading}
            >
              {loading ? (
                <>
                  <span className="spinner" />
                  <span>Đang cập nhật...</span>
                </>
              ) : (
                <>
                  <span>Lưu thay đổi hồ sơ</span>
                  <FinanceIcon name="arrow" size={16} />
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
