import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [{ duration: '1m', target: 20 }, { duration: '3m', target: 20 }, { duration: '30s', target: 0 }],
  thresholds: { http_req_duration: ['p(95)<800'], http_req_failed: ['rate<0.01'] },
  summaryTrendStats: ['avg', 'med', 'p(95)', 'p(99)', 'max'],
};
const stations = ['S-001', 'S-003', 'S-005', 'S-007', 'S-009'];
export default function () {
  const id = stations[Math.floor(Math.random() * stations.length)];
  const res = http.get(`${__ENV.BASE_URL}/v1/stations/${id}/summary?days=30`,
    { headers: { Authorization: `Bearer ${__ENV.TOKEN}` } });
  check(res, { 'status 200': (r) => r.status === 200 });
  sleep(1);
}
export function handleSummary(data) {
  const d = data.metrics.http_req_duration.values;
  const f = data.metrics.http_req_failed.values;
  const r = data.metrics.http_reqs.values;
  const passed = Object.values(data.metrics).flatMap((m) => Object.values(m.thresholds || {})).every((t) => t.ok);
  const ms = (x) => `${x.toFixed(1)} ms`;
  const lines = [
    `throughput : ${r.rate.toFixed(2)} req/s (${r.count} requests)`,
    `p50/p95/p99: ${ms(d.med)} / ${ms(d['p(95)'])} / ${ms(d['p(99)'])}`,
    `error rate : ${(f.rate * 100).toFixed(2)} %`,
    `threshold  : ${passed ? 'PASS' : 'FAIL'}`,
  ];
  return { stdout: lines.join('\n') + '\n', [__ENV.OUT || 'summary.json']: JSON.stringify(data, null, 2) };
}
