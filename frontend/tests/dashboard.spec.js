import { test, expect } from '@playwright/test';

test.describe('CyberShield Security Operations Center (SOC) Multi-Module E2E Test Suite', () => {
  
  test.beforeEach(async ({ page }) => {
    // Go to the dashboard local URL
    await page.goto('http://127.0.0.1:3000');
  });

  test('should display dashboard title and verify initial WebSocket loading state', async ({ page }) => {
    // 1. Assert header title exists
    await expect(page.locator('h1')).toContainText('CYBERSHIELD');
    
    // 2. Verify API Key field defaults to the development token
    const apiKeyInput = page.locator('#api-key-input');
    await expect(apiKeyInput).toHaveValue('CYBERSHIELD_SECRET_KEY');

    // 3. Verify SIEM Broadcast shows connected or connecting
    const statusHeader = page.locator('h3:has-text("connected"), h3:has-text("connecting")');
    await expect(statusHeader).toBeVisible();
  });

  test('should submit a phishing message attack, trigger a WebSocket alert, and render the critical badge', async ({ page }) => {
    // 1. Navigate to Message Panel Tab (Phishing & Scam Detection)
    const messageTab = page.locator('button:has-text("Phishing & Scam Detection")');
    await messageTab.click();

    // 2. Fill in the phishing indicators
    await page.fill('#msg-userid', 'playwright_attacker_id');
    await page.fill('#msg-url', 'http://paypa1.com');
    await page.fill('#msg-content', 'URGENT: login to secure your funds now. Input your OTP code.');

    // 3. Run analysis
    const submitButton = page.locator('button[type="submit"]');
    await submitButton.click();

    // 4. Wait for the API JSON Response Terminal to appear
    const responseTerminal = page.locator('pre');
    await expect(responseTerminal).toBeVisible();
    await expect(responseTerminal).toContainText('Critical');
  });

  test('should toggle to CIST tab, load POI selector, and run evidence correlation query', async ({ page }) => {
    // 1. Toggle tab to Criminal Intelligence (CIST)
    const cistTab = page.locator('button:has-text("Criminal Intelligence (CIST)")');
    await cistTab.click();

    // 2. Assert POI dropdown exists
    const suspectSelector = page.locator('#suspect-selector');
    await expect(suspectSelector).toBeVisible();

    // 3. Verify Custom Leaflet Graph and GIS elements render
    const graphHeader = page.locator('span:has-text("Association Map")');
    await expect(graphHeader).toBeVisible();
    
    const timelineHeader = page.locator('span:has-text("Geographic Tracking")').first();
    await expect(timelineHeader).toBeVisible();

    // 4. Run cross-table evidence correlation query
    const searchInput = page.locator('#correlator-search-input');
    await expect(searchInput).toBeVisible();
    
    await page.fill('#correlator-search-input', 'paypa1.com');
    const correlateBtn = page.locator('button:has-text("Correlate")');
    await correlateBtn.click();

    // 5. Verify search results are resolved (correlation card appears in list)
    const correlationResults = page.locator('span:has-text("message")').first();
    await expect(correlationResults).toBeVisible();
  });
});
