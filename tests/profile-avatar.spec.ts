import { expect, test } from '@playwright/test';

const origin = process.env.FINORA_TEST_WEB_URL || 'http://127.0.0.1:5738';
const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jD9sAAAAASUVORK5CYII=', 'base64');

test('saves avatars independently, updates the account menu and keeps saved changes after reload', async ({ page }) => {
  const profile = {
    id: 'profile-test-user', fullName: 'Avatar Test', email: 'avatar@example.test',
    username: 'avatar-test', systemRole: 'USER', emailVerified: true,
    preferredCurrency: 'VND', timezone: 'Asia/Ho_Chi_Minh', language: 'vi-VN',
    lastLoginAt: '2026-01-01T00:00:00Z', avatarUrl: '/uploads/avatars/old.png' as string | null,
  };
  let uploads = 0;
  let profileWrites = 0;

  await page.addInitScript(() => localStorage.setItem('finora:web-session', 'playwright-session'));
  await page.route('**/uploads/avatars/*.png', (route) => route.fulfill({ body: png, contentType: 'image/png' }));
  await page.route((url) => url.origin === origin && url.pathname.startsWith('/api/'), async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    if (path === '/api/v1/auth/refresh') {
      return route.fulfill({ json: { data: { access_token: 'playwright-access-token', user: profile } } });
    }
    if (path === '/api/v1/users/me' && request.method() === 'GET') return route.fulfill({ json: profile });
    if (path === '/api/v1/users/me' && request.method() === 'PUT') {
      profileWrites++;
      return route.fulfill({ status: 400, json: { message: 'Thông tin hồ sơ không hợp lệ' } });
    }
    if (path === '/api/v1/users/me/avatar' && request.method() === 'POST') {
      expect(request.headers()['content-type']).toMatch(/^multipart\/form-data; boundary=/);
      expect(request.postDataBuffer()?.includes(png)).toBe(true);
      profile.avatarUrl = `/uploads/avatars/avatar-${++uploads}.png`;
      return route.fulfill({ json: profile });
    }
    if (path === '/api/v1/users/me/avatar' && request.method() === 'DELETE') {
      profile.avatarUrl = null;
      return route.fulfill({ status: 204 });
    }
    return route.fulfill({ status: 503, json: { message: 'Stubbed by avatar test' } });
  });

  await page.goto(`${origin}/profile`);
  const profileImage = page.locator('.avatar-image-inner img');
  const menuImage = page.getByRole('button', { name: 'Menu tài khoản' }).locator('img');
  await expect(profileImage).toHaveAttribute('src', '/uploads/avatars/old.png');
  const choosePhoto = () => page.locator('.profile-screen-container input[type=file]').setInputFiles({
    name: 'avatar.png', mimeType: 'image/png', buffer: png,
  });

  await choosePhoto();
  await page.getByRole('button', { name: 'Lưu thay đổi hồ sơ' }).click();
  await expect(page.getByText('Đã cập nhật ảnh đại diện.', { exact: true })).toBeVisible();
  await expect(profileImage).toHaveAttribute('src', '/uploads/avatars/avatar-1.png');
  await expect(menuImage).toHaveAttribute('src', '/uploads/avatars/avatar-1.png');
  expect(profileWrites).toBe(0);

  await page.getByLabel('Họ và tên *').fill('New name');
  await choosePhoto();
  await page.getByRole('button', { name: 'Lưu thay đổi hồ sơ' }).click();
  await expect(page.getByText('Thông tin hồ sơ không hợp lệ', { exact: true })).toBeVisible();
  await expect(profileImage).toHaveAttribute('src', '/uploads/avatars/avatar-2.png');
  await expect(menuImage).toHaveAttribute('src', '/uploads/avatars/avatar-2.png');
  expect(profileWrites).toBe(1);

  await page.reload();
  await expect(profileImage).toHaveAttribute('src', '/uploads/avatars/avatar-2.png');
  await expect.poll(() => profileImage.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBeGreaterThan(0);
  await page.getByRole('button', { name: 'Xóa ảnh đại diện', exact: true }).click();
  await expect(profileImage).toHaveAttribute('src', '/default-avatar.png');
  await expect(menuImage).toHaveAttribute('src', '/default-avatar.png');
});
