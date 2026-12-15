import { useEffect, useRef, useState } from 'react';
import { ArrowRight, CheckCircle2, Clock3, FileCheck2, Search, Trash2 } from 'lucide-react';
import { createPortal } from 'react-dom';
import { api } from './api';
import type { StudyDrafts } from './studyDrafts';
import { CHAPTERS } from './course';
import { Modal } from './components';
import { useResource } from './useResource';
import type { Attempt, Catalog, Pack, Summary } from './assessment';
import PaperRunner from './PaperRunner';
import './assessment.css';

type Props = {
  mode: 'mock' | 'drill';
  drafts: StudyDrafts;
  onLearn: (topic: string) => void;
  chapter?: string;
  level?: string;
  topicNames?: Record<string, string>;
  initialReport?: string;
  onFocusTopics?: (scope: string[]) => void;
  onReturn?: (id: string | undefined) => void;
};
const fmt = (time: string) =>
  new Date(time).toLocaleString('zh-CN', {
    month: 'numeric',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });

export default function AssessmentShelf({
  mode,
  drafts,
  onLearn,
  chapter = 'all',
  level = 'all',
  topicNames = {},
  initialReport,
  onReturn,
  onFocusTopics,
}: Props) {
  const { data, reload, error } = useResource<Catalog>('/assessments');
  const [attempt, setAttempt] = useState<Attempt>();
  const [busy, setBusy] = useState(false);
  const [issue, setIssue] = useState('');
  const [query, setQuery] = useState('');
  const [band, setBand] = useState(level);
  const [ask, setAsk] = useState<Summary>();
  const [expanded, setExpanded] = useState(false);
  const [page, setPage] = useState(1);
  const running = useRef(false);
  const intro = useRef<HTMLElement>(null);
  const mock = mode === 'mock';
  const errorText = issue || error;

  async function run(work: () => Promise<void>) {
    if (running.current) return;
    running.current = true;
    setBusy(true);
    setIssue('');
    try {
      await work();
    } catch (e) {
      setIssue(e instanceof Error ? e.message : '暂时无法读取答卷，请重试。');
    } finally {
      running.current = false;
      setBusy(false);
    }
  }
  function open(id: string) {
    void run(async () => setAttempt(await api<Attempt>('/assessments/' + id)));
  }
  function start(id: string, retry_of?: string) {
    void run(async () => setAttempt(await api<Attempt>('/assessments', 'POST', { pack_id: id, retry_of })));
  }
  function leave() {
    onReturn?.(undefined);
    setAttempt(undefined);
    setIssue('');
    reload();
  }
  function remove(row: Summary) {
    setAsk(undefined);
    void run(async () => {
      await api('/assessments/' + row.id + '?version=' + row.version, 'DELETE');
      drafts.remove('quiz:paper:' + row.id);
      reload();
    });
  }
  useEffect(() => {
    if (initialReport) open(initialReport);
  }, []);
  useEffect(() => {
    if (!errorText && !attempt) return;
    if (errorText && !attempt) intro.current?.scrollIntoView({ block: 'start' });
  }, [errorText, attempt]);

  const packs = data?.packs.filter((p) => p.mode === mode) || [];
  const visible = packs.filter(
    (p) =>
      (chapter === 'all' || p.chapter === chapter) &&
      (band === 'all' || p.level === band) &&
      [
        p.title,
        p.focus,
        p.level,
        topicNames[p.topic || ''],
        CHAPTERS.find((c) => c.id === p.chapter)?.title,
        p.kind === 'proof' ? '证明题' : '计算题',
      ]
        .join(' ')
        .includes(query.trim()),
  );
  const active = data?.active.filter((p) => (mock ? p.mode !== 'drill' : p.mode === 'drill')) || [];
  const history = data?.history.filter((p) => (mock ? p.mode !== 'drill' : p.mode === 'drill')) || [];
  function tile(pack: Pack) {
    const row = active.find((a) => a.pack_id === pack.pack_id && a.mode === mode);
    const latest = history.find((a) => a.pack_id === pack.pack_id && a.mode === mode);
    const subject = CHAPTERS.find((ch) => ch.id === pack.chapter);
    const letter = pack.pack_id.slice(-1).toUpperCase();
    return (
      <article key={pack.pack_id} className={'assessment-tile ' + (row ? 'resumable' : '')}>
        <div className="assessment-meta">
          <span>{mock ? pack.level : subject?.title}</span>
          <span>{mock ? '100 分' : pack.level + ' · ' + (pack.kind === 'proof' ? '证明' : '计算')}</span>
        </div>
        <h3>{pack.title}</h3>
        <p>{mock ? pack.focus : topicNames[pack.topic || '']}</p>
        {!mock && <p className="drill-description">{pack.focus}</p>}
        {row ? (
          <div className="assessment-meter">
            <progress value={row.answered} max={pack.count} />
            <span>{mock ? '已动笔 ' + row.answered + ' / ' + pack.count : '草稿已保存'}</span>
          </div>
        ) : (
          latest && (
            <button type="button" disabled={busy} className="latest-result" onClick={() => open(latest.id)}>
              <FileCheck2 size={16} />
              上次{scoreText(latest)} · 看解析
            </button>
          )
        )}
        <footer>
          <span>
            <Clock3 size={15} />
            {pack.minutes} 分钟
          </span>
          <button
            type="button"
            disabled={busy}
            className={'button ' + (row || mock ? 'primary' : 'secondary')}
            onClick={() => (row ? open(row.id) : start(pack.pack_id))}
          >
            {mock
              ? (row ? '继续 ' : latest ? '重做 ' : '开始 ') + letter + ' 卷'
              : row
                ? '继续作答'
                : latest
                  ? '重新挑战'
                  : '开始挑战'}
            <ArrowRight size={16} />
          </button>
        </footer>
      </article>
    );
  }

  return (
    <section
      className={'assessment-shelf ' + mode}
      aria-label={mock ? '期末模拟卷' : '分层提高题'}
      ref={intro}
    >
      {mock ? (
        <div className="assessment-intro">
          <div>
            <h2>期末模拟卷</h2>
            <p>六章全覆盖，每卷 18 题。开卷开始计时，退出仍计时，到点可继续。</p>
          </div>
          <div className="exam-blueprint">
            <span>
              <b>6</b> 单选 · 18 分
            </span>
            <span>
              <b>6</b> 填空 · 18 分
            </span>
            <span>
              <b>5</b> 计算 · 52 分
            </span>
            <span>
              <b>1</b> 证明 · 12 分
            </span>
          </div>
          <p>选择、填空和计算结果共 88 分，由系统核验。证明题按评分点自评。交卷后可按需获取 AI 讲解。</p>
        </div>
      ) : (
        <>
          <div className="drill-bands" role="group" aria-label="选择挑战难度">
            {['all', '期末综合', '考研提升', '压轴挑战'].map((id) => (
              <button type="button" key={id} aria-pressed={band === id} onClick={() => setBand(id)}>
                {id === 'all' ? '全部' : id}
              </button>
            ))}
          </div>
          <label className="drill-search">
            <Search size={18} />
            <input
              type="search"
              placeholder="搜题目、专题、证明题"
              aria-label="搜索提高题"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </label>
          <p className="drill-tally" role="status">
            共 {visible.length} 道 · 先试一道，再看分步解析
          </p>
        </>
      )}
      {errorText && (
        <div className="paper-problem" role="alert">
          {errorText}
          <button type="button" className="text-button" onClick={leave}>
            刷新列表
          </button>
        </div>
      )}
      {!data && !errorText && <p role="status">正在读取答卷…</p>}
      {active.length > 0 && (
        <div className="pending-papers">
          <h3>继续上次作答</h3>
          {active.slice(0, expanded ? active.length : 3).map((row) => (
            <div className="paper-row" key={row.id}>
              <button type="button" disabled={busy} onClick={() => open(row.id)}>
                <b>{row.title}</b>
                <small>
                  {fmt(row.updated_at)} · 已动笔 {row.answered}/{row.count}
                </small>
              </button>
              <button
                type="button"
                className="paper-delete"
                disabled={busy}
                onClick={() => setAsk(row)}
                aria-label={'删除草稿 ' + row.title}
              >
                <Trash2 size={17} />
              </button>
            </div>
          ))}
          {active.length > 3 && (
            <button
              type="button"
              className="text-button"
              aria-expanded={expanded}
              onClick={() => setExpanded(!expanded)}
            >
              {expanded ? '收起草稿' : '查看全部 ' + active.length + ' 份草稿'}
            </button>
          )}
        </div>
      )}
      {mock && !!history[0]?.mistake_topics?.length && (
        <section className="mock-recheck">
          <h3>从上次错题接着练</h3>
          <p>{history[0].mistake_topics.map((t) => topicNames[t] || t).join('、')}</p>
          <p>只选了上次已确认答错的专题，未作答和写法未识别的题不算错题。</p>
          {onFocusTopics ? (
            <button
              type="button"
              className="text-button"
              disabled={busy}
              onClick={() => onFocusTopics(history[0].mistake_topics!)}
            >
              按这些专题摸底 <ArrowRight size={15} />
            </button>
          ) : (
            <p>请先完成进行中的章节摸底，再选择新范围。</p>
          )}
        </section>
      )}
      <div className="assessment-list">{visible.map(tile)}</div>
      {!!data && !visible.length && (
        <p className="paper-note">该范围暂无匹配的提高题。试试不同的关键词或难度。</p>
      )}
      {history.length > 0 && (
        <section className="paper-history" aria-label="已交卷记录">
          <h3>
            <CheckCircle2 size={18} />
            最近交卷
          </h3>
          {history.slice(0, page * 5).map((row) => (
            <div key={row.id} className="paper-row">
              <button type="button" onClick={() => open(row.id)} disabled={busy}>
                <b>{row.title}</b>
                <small>
                  {fmt(row.updated_at)} · {scoreText(row)}
                  {row.redo_count > 0 ? ' · 待补 ' + row.redo_count + ' 题' : ''}
                </small>
              </button>
              <button type="button" className="text-button" disabled={busy} onClick={() => open(row.id)}>
                复盘
              </button>
              <button
                type="button"
                className="paper-delete"
                disabled={busy}
                aria-label={'删除记录 ' + row.title}
                onClick={() => setAsk(row)}
              >
                <Trash2 size={17} />
              </button>
            </div>
          ))}
          {history.length > page * 5 && (
            <button type="button" className="text-button" onClick={() => setPage((n) => n + 1)}>
              查看更多
            </button>
          )}
        </section>
      )}
      {ask && (
        <Modal title="删除这份答卷？" close={() => setAsk(undefined)}>
          <div className="paper-confirm">
            <p>将永久移除《{ask.title}》的这一次作答、标记和报告。</p>
            <div className="picture-actions">
              <button type="button" className="button secondary" onClick={() => setAsk(undefined)}>
                取消
              </button>
              <button type="button" className="button primary" onClick={() => remove(ask)}>
                确认删除
              </button>
            </div>
          </div>
        </Modal>
      )}
      {attempt &&
        createPortal(
          <PaperRunner
            key={attempt.id + '-' + attempt.version}
            initial={attempt}
            pending={busy}
            issue={issue}
            exit={leave}
            reopen={open}
            retry={(a) => start(a.pack_id, a.mode === 'drill' ? undefined : a.id)}
            drafts={drafts}
            learn={(id) => {
              onReturn?.(attempt.id);
              onLearn(id);
            }}
          />,
          document.body,
        )}
    </section>
  );
}

function scoreText(row: Summary) {
  return row.total === row.manual
    ? '证明题 · 核对评分点'
    : '确定得分 ' + row.earned + '/' + (row.total - row.manual);
}
