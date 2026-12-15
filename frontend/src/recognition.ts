import { api, type Job } from './api';

export async function recognizeSteps(
  id: string,
  mode: 'text' | 'formula',
  crop: number[] | null,
  current: () => boolean,
) {
  const job = await api<Job>('/uploads/' + id + '/recognize', 'POST', { mode, crop });
  for (let i = 0; i < 120; i++) {
    if (!current()) return;
    await new Promise((done) => setTimeout(done, 1500));
    if (!current()) return;
    const result = await api<Job>('/jobs/' + job.id);
    if (!current()) return;
    if (result.status === 'failed') throw new Error(result.error || '识别失败，请手动录入。');
    if (result.status === 'done' && result.result) return result.result;
  }
  throw new Error('识别时间较长，请稍后重试，或先手动填写步骤。');
}
