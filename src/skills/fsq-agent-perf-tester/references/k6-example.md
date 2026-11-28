<!-- source: wshobson/agents@c96b5f6552dba32e4492307493ee613581430715:plugins/performance-testing-review/agents/performance-engineer.md · MIT · modified: sanitized (S1, S4, S5, S6, S9) -->
<!-- source: msitarzewski/agency-agents@8ae6164602c95ca78828b148b9052460ee426885:testing/testing-performance-benchmarker.md · MIT · modified: sanitized (S1, S3, S4, S5, S6, S9) -->
<!-- Forge Squad authored content: authored/_shared/test-report-contract.md · MIT -->

# k6 load test example with thresholds

## Advanced Performance Testing Suite Example
```javascript
// Comprehensive performance testing with k6
import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate, Trend, Counter } from 'k6/metrics';

// Custom metrics for detailed analysis
const errorRate = new Rate('errors');
const responseTimeTrend = new Trend('response_time');
const throughputCounter = new Counter('requests_per_second');

export const options = {
  stages: [
    { duration: '2m', target: 10 }, // Warm up
    { duration: '5m', target: 50 }, // Normal load
    { duration: '2m', target: 100 }, // Peak load
    { duration: '5m', target: 100 }, // Sustained peak
    { duration: '2m', target: 200 }, // Stress test
    { duration: '3m', target: 0 }, // Cool down
  ],
  thresholds: {
    http_req_duration: ['p(95)<500'], // 95% under 500ms
    http_req_failed: ['rate<0.01'], // Error rate under 1%
    'response_time': ['p(95)<200'], // Custom metric threshold
    checks: ['rate==1'], // Business checks must fail CI, even for HTTP 200
    errors: ['rate<0.01'], // Gate the custom application-error metric too
  },
};

export default function () {
  const baseUrl = __ENV.BASE_URL || 'http://localhost:3000';
  
  // Test critical user journey
  const loginResponse = http.post(`${baseUrl}/api/auth/login`, JSON.stringify({
    email: 'test@example.com',
    password: __ENV.TEST_USER_PASSWORD
  }), { headers: { 'Content-Type': 'application/json' } });

  // A successful HTTP status can still carry invalid JSON or no token.
  let token;
  try { token = loginResponse.json('token'); } catch (_) { /* checked below */ }
  
  const loginOK = check(loginResponse, {
    'login successful': (r) => r.status === 200,
    'login token present': () => typeof token === 'string' && token.length > 0,
    'login response time OK': (r) => r.timings.duration < 200,
  });
  
  errorRate.add(!loginOK);
  responseTimeTrend.add(loginResponse.timings.duration);
  throughputCounter.add(1);
  
  if (loginOK) {
    
    // Test authenticated API performance
    const apiResponse = http.get(`${baseUrl}/api/dashboard`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    
    let data;
    try { data = apiResponse.json('data'); } catch (_) { /* checked below */ }
    const dashboardOK = check(apiResponse, {
      'dashboard load successful': (r) => r.status === 200,
      'dashboard response time OK': (r) => r.timings.duration < 300,
      'dashboard data complete': () => Array.isArray(data) && data.length > 0,
    });
    
    errorRate.add(!dashboardOK);
    responseTimeTrend.add(apiResponse.timings.duration);
  }
  
  sleep(1); // Realistic user think time
}

export function handleSummary(data) {
  return {
    'performance-report.json': JSON.stringify(data),
    'performance-summary.html': generateHTMLReport(data),
  };
}

function generateHTMLReport(data) {
  const number = (metric, key, scale = 1) => {
    const value = data.metrics[metric]?.values?.[key];
    return typeof value === 'number' && Number.isFinite(value)
      ? (value * scale).toFixed(2) : 'N/A (no measurement)';
  };
  return `
    <!DOCTYPE html>
    <html>
    <head><title>Performance Test Report</title></head>
    <body>
      <h1>Performance Test Results</h1>
      <h2>Key Metrics</h2>
      <ul>
        <li>Average Response Time: ${number('http_req_duration', 'avg')}ms</li>
        <li>95th Percentile: ${number('http_req_duration', 'p(95)')}ms</li>
        <li>Error Rate: ${number('http_req_failed', 'rate', 100)}%</li>
        <li>Total Requests: ${number('http_reqs', 'count')}</li>
      </ul>
    </body>
    </html>
  `;
}
```

Adapt the example's nonempty dashboard-data contract and thresholds to the agreed test dataset and SLO. k6 `check()` records results but needs a threshold to affect the process exit status; HTTP failure metrics alone cannot catch a `200` response with a missing token or malformed payload.
