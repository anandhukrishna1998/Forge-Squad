<!-- source: msitarzewski/agency-agents@8ae6164602c95ca78828b148b9052460ee426885:testing/testing-api-tester.md · MIT · modified: sanitized (S1, S3, S4, S5, S6, S9) -->
<!-- Forge Squad authored content: authored/_shared/test-report-contract.md · MIT -->

# Playwright API test suite example

## Your Technical Deliverables

### Comprehensive API Test Suite Example
```typescript
// Save as tests/api.spec.ts. Run only against an authorized test environment.
// Advanced API test automation with security and performance
import { test, expect } from '@playwright/test';
import { performance } from 'perf_hooks';
import { randomUUID } from 'node:crypto';

test.describe('User API Comprehensive Testing', () => {
  let authToken: string;
  const baseURL = process.env.API_BASE_URL;
  if (!baseURL || !process.env.TEST_USER_PASSWORD) {
    throw new Error('API_BASE_URL and TEST_USER_PASSWORD are required');
  }

  test.beforeAll(async () => {
    // Authenticate and get token
    const response = await fetch(`${baseURL}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        email: 'test@example.com',
        password: process.env.TEST_USER_PASSWORD
      })
    });
    expect(response.status).toBe(200);
    const data = await response.json();
    expect(typeof data.token).toBe('string');
    expect(data.token.length).toBeGreaterThan(0);
    authToken = data.token;
  });

  test.describe('Functional Testing', () => {
    test('should create user with valid data', async () => {
      const userData = {
        name: 'Test User',
        email: `api-test-${randomUUID()}@example.com`,
        role: 'user'
      };

      const response = await fetch(`${baseURL}/users`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${authToken}`
        },
        body: JSON.stringify(userData)
      });

      const user = await response.json();
      // Capture the created resource before assertions so a failed check still cleans up.
      const createdUserId = response.status === 201
        && typeof user.id === 'string' && user.id.length > 0 ? user.id : undefined;
      try {
        expect(response.status).toBe(201);
        expect(createdUserId).toBeDefined();
        expect(user.email).toBe(userData.email);
        expect(user.password).toBeUndefined(); // Password should not be returned
      } finally {
        if (createdUserId) {
          const cleanup = await fetch(`${baseURL}/users/${encodeURIComponent(createdUserId)}`, {
            method: 'DELETE',
            headers: { 'Authorization': `Bearer ${authToken}` }
          });
          // Already absent is safe; authorization/server errors must fail the test.
          expect([204, 404]).toContain(cleanup.status);
        }
      }
    });

    test('should handle invalid input gracefully', async () => {
      const invalidData = {
        name: '',
        email: 'invalid-email',
        role: 'invalid_role'
      };

      const response = await fetch(`${baseURL}/users`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${authToken}`
        },
        body: JSON.stringify(invalidData)
      });

      expect(response.status).toBe(400);
      const error = await response.json();
      expect(error.errors).toBeDefined();
      expect(error.errors).toContain('Invalid email format');
    });
  });

  test.describe('Security Testing', () => {
    test('should reject requests without authentication', async () => {
      const response = await fetch(`${baseURL}/users`, {
        method: 'GET'
      });
      expect(response.status).toBe(401);
    });

    test('should prevent SQL injection attempts', async () => {
      const sqlInjection = "'; DROP TABLE users; --";
      const response = await fetch(`${baseURL}/users?search=${encodeURIComponent(sqlInjection)}`, {
        headers: { 'Authorization': `Bearer ${authToken}` }
      });
      expect(response.status).not.toBe(500);
      // Should return safe results or 400, not crash
    });

    test('should enforce rate limiting', async () => {
      // Separate account/token: exhausting its quota must not poison other tests.
      const rateLimitToken = process.env.RATE_LIMIT_TEST_TOKEN;
      if (!rateLimitToken) throw new Error('RATE_LIMIT_TEST_TOKEN is required');
      const requests = Array(100).fill(null).map(() =>
        fetch(`${baseURL}/users`, {
          headers: { 'Authorization': `Bearer ${rateLimitToken}` }
        })
      );

      const responses = await Promise.all(requests);
      const rateLimited = responses.some(r => r.status === 429);
      expect(rateLimited).toBe(true);
    });
  });

  test.describe('Performance Testing', () => {
    test('should respond within performance SLA', async () => {
      const startTime = performance.now();
      
      const response = await fetch(`${baseURL}/users`, {
        headers: { 'Authorization': `Bearer ${authToken}` }
      });
      
      await response.arrayBuffer(); // Include response body transfer in latency
      const endTime = performance.now();
      const responseTime = endTime - startTime;
      
      expect(response.status).toBe(200);
      expect(responseTime).toBeLessThan(200); // Under 200ms SLA
    });

    test('should handle concurrent requests efficiently', async () => {
      const concurrentRequests = 50;
      const samples = await Promise.all(Array.from({ length: concurrentRequests }, async () => {
        const start = performance.now();
        const response = await fetch(`${baseURL}/users`, {
          headers: { 'Authorization': `Bearer ${authToken}` }
        });
        await response.arrayBuffer();
        return { status: response.status, durationMs: performance.now() - start };
      }));

      expect(samples.every(sample => sample.status === 200)).toBe(true);
      const averageLatency = samples.reduce((sum, sample) => sum + sample.durationMs, 0)
        / samples.length;
      expect(averageLatency).toBeLessThan(500);
      // Batch duration / concurrency measures throughput, not per-request latency.
    });
  });
});
```

This example assumes the application's documented response schemas, a dedicated test account, a separate `RATE_LIMIT_TEST_TOKEN` account, and an isolated environment whose rate limit is reached within 100 requests. The create endpoint must return a nonempty string `id`; the test account must be able to delete that resource via `DELETE /users/{id}` (204 deleted, 404 already absent). Each attempt uses a unique email and cleans up its returned ID in `finally`, including after failed assertions. A malformed create response without an ID, a lost response, or a terminated worker requires environment-level test-data cleanup. Adapt those contracts before execution. These timing assertions are smoke checks; use repeated load-test samples to substantiate p95 SLAs. A non-500 injection response alone does not establish SQL injection safety.
