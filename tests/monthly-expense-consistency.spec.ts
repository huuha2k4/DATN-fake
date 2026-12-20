import { expect, test } from '@playwright/test';

const origin = process.env.FINORA_TEST_WEB_URL || 'http://127.0.0.1:5737';

test('monthly cash-flow cards use the dashboard report and filtered cards use the ledger', async ({ page }) => {
  const reportPeriods: { fromDate: string | null; toDate: string | null }[] = [];
  const ledgerQueries: URLSearchParams[] = [];
  let summaryUnavailable = false;

  await page.addInitScript(() => {
    localStorage.setItem('finora:web-session', 'playwright-session');
  });

  await page.route((url) => url.origin === origin && url.pathname.startsWith('/api/'), async (route) => {
    const url = new URL(route.request().url());
    switch (url.pathname) {
      case '/api/v1/auth/refresh':
        await route.fulfill({ json: { data: {
          access_token: 'playwright-access-token',
          user: { id: 'cashflow-test-user', fullName: 'Cash Flow Test', systemRole: 'USER', emailVerified: true },
        } } });
        break;
      case '/api/v1/transactions/summary':
        reportPeriods.push({ fromDate: url.searchParams.get('fromDate'), toDate: url.searchParams.get('toDate') });
        if (summaryUnavailable) {
          await route.fulfill({ status: 503, json: { message: 'Report unavailable' } });
        } else {
          await route.fulfill({ json: { summary: {
            totalIncome: 1_000_000, totalExpense: 200_000, netCashFlow: 800_000, transactionCount: 2,
          } } });
        }
        break;
      case '/api/v1/transactions': {
        ledgerQueries.push(url.searchParams);
        const allTime = url.searchParams.get('allTimeSummary') === 'true';
        const isExpense = url.searchParams.get('transactionType') === 'EXPENSE';
        const totalIncome = isExpense ? 0 : allTime ? 32_000_000 : 1_000_000;
        const totalExpense = allTime ? 23_000_000 : 600_000;
        await route.fulfill({ json: {
          transactions: [],
          summary: { totalIncome, totalExpense, netCashFlow: totalIncome - totalExpense, transactionCount: allTime ? 95 : 1 },
          pagination: { totalPages: allTime ? 10 : 1, totalItems: allTime ? 95 : 0 },
        } });
        break;
      }
      default:
        await route.fulfill({ status: 503, json: { message: 'Stubbed by the cash-flow browser test' } });
    }
  });

  await page.goto(`${origin}/dashboard`);
  const dashboardExpense = page.locator('article').filter({ hasText: 'TỔNG CHI TIÊU THÁNG' });
  await expect(dashboardExpense).toContainText('200.000');

  await page.goto(`${origin}/transactions`);
  const expenseCard = page.locator('.cashflow-metric-card.is-expense');
  await expect(expenseCard).toContainText('200.000');
  expect(reportPeriods[1]).toEqual(reportPeriods[0]);

  await page.getByRole('button', { name: 'Khoản chi', exact: true }).click();
  await expect(expenseCard).toContainText('600.000');
  await page.getByRole('button', { name: 'Tất cả', exact: true }).click();
  await expect(expenseCard).toContainText('200.000');

  await page.getByRole('button', { name: /^Thời gian:/ }).click();
  await page.getByRole('button', { name: 'Tất cả thời gian', exact: true }).click();
  await expect(page.locator('.cashflow-metric-card.is-income')).toContainText('32.000.000');
  await expect(expenseCard).toContainText('23.000.000');
  await expect(page.locator('.cashflow-metric-card.is-income')).toContainText('95 giao dịch');
  expect(ledgerQueries.at(-1)?.has('fromDate')).toBe(false);
  expect(ledgerQueries.at(-1)?.has('toDate')).toBe(false);

  await page.getByRole('button', { name: 'Khoản chi', exact: true }).click();
  await expect(page.locator('.cashflow-metric-card.is-income h3')).toContainText('+0');
  expect(ledgerQueries.at(-1)?.get('transactionType')).toBe('EXPENSE');
  expect(ledgerQueries.at(-1)?.get('allTimeSummary')).toBe('true');

  summaryUnavailable = true;
  const failedReport = page.waitForResponse((response) => response.url().includes('/transactions/summary?') && response.status() === 503);
  await page.reload();
  await failedReport;
  await expect(expenseCard.locator('h3')).toHaveText('—');
  await expect(expenseCard).not.toContainText('600.000');
});
