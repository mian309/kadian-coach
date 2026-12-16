import { useEffect, useState } from 'react';
import { ChevronLeft, Search, Trash2, MessagesSquare } from 'lucide-react';
import { chatSnippet } from './aiChat';
import { ChatArchive, labels, titleOf, type SavedChat } from './chatHistory';

function when(time: number) {
  const date = new Date(time);
  return date.toDateString() === new Date().toDateString()
    ? date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
    : date.toLocaleDateString('zh-CN', { month: 'numeric', day: 'numeric' });
}

export function ChatHistoryPanel({
  archive,
  active,
  resume,
  onDelete,
  back,
}: {
  archive: ChatArchive;
  active: string;
  resume: (row: SavedChat) => void;
  onDelete: (id: string) => void;
  back: () => void;
}) {
  const [{ chats, error }, setList] = useState(() => archive.list());
  const [remove, ask] = useState<SavedChat | 'all'>();
  const [query, search] = useState('');
  const [warning, warn] = useState('');
  useEffect(() => {
    function refresh(e: StorageEvent) {
      if (e.key === null || e.key.startsWith(archive.prefix)) setList(archive.list());
    }
    window.addEventListener('storage', refresh);
    return () => window.removeEventListener('storage', refresh);
  }, [archive]);
  const matches = chats.filter((row) =>
    [row.topic?.title, row.draft, ...row.turns.flatMap((t) => [t.question, t.answer])].some((s) =>
      s?.toLowerCase().includes(query.trim().toLowerCase()),
    ),
  );
  function confirm() {
    if (!remove) return;
    if (archive.remove(remove)) {
      onDelete(remove === 'all' ? 'all' : remove.id);
      warn('');
    } else warn('记录已变化或无法删除，已重新读取本机历史。');
    ask(undefined);
    setList(archive.list());
  }
  return (
    <>
      <div className="chat-body chat-history">
        <div className="chat-subhead">
          <button onClick={back} aria-label="返回当前对话">
            <ChevronLeft size={21} />
          </button>
          <h3>历史对话</h3>
          {chats.length > 0 && !remove && <button onClick={() => ask('all')}>清空全部</button>}
        </div>
        {remove ? (
          <div className="chat-info" role="alert">
            <h3>{remove === 'all' ? '清空本机所有对话？' : '删除这段对话？'}</h3>
            {remove !== 'all' && <p className="chat-quote">{titleOf(remove)}</p>}
            <p>删除后无法恢复。练习原稿和成绩不会改变。</p>
          </div>
        ) : (
          <>
            <p className="chat-note">
              仅存本机当前账号，最近 30 天最多 30 段，每段保留 20 轮。退出账号或切换服务会清除。
            </p>
            {(warning || error) && (
              <p role="alert" className="chat-warning">
                {warning || error}
              </p>
            )}
            {chats.length > 0 && (
              <label className="chat-search">
                <Search size={18} />
                <input
                  type="search"
                  aria-label="搜索历史对话"
                  placeholder="搜索题目、问题或回答"
                  value={query}
                  onChange={(e) => search(e.target.value)}
                />
              </label>
            )}
            {matches.map((row) => (
              <div key={row.id} className="chat-record">
                <button
                  className="chat-resume"
                  aria-current={row.id === active}
                  onClick={() => resume(row)}
                >
                  <span>
                    <b>{row.draft.trim() ? '草稿' : row.turns.length + ' 轮'}</b>
                    {row.topic?.title || labels[row.mode]}
                    <time>{when(row.modified)}</time>
                  </span>
                  <strong>{chatSnippet(titleOf(row))}</strong>
                  <small>{chatSnippet(row.draft.trim() || row.turns.at(-1)?.answer || '')}</small>
                </button>
                <button aria-label={'删除对话 ' + titleOf(row).slice(0, 20)} onClick={() => ask(row)}>
                  <Trash2 size={17} />
                </button>
              </div>
            ))}
            {!matches.length && (
              <div className="chat-no-records">
                <MessagesSquare size={28} />
                <p>{query ? '没找到匹配的对话' : '发起提问后，可以在这里接着聊'}</p>
              </div>
            )}
          </>
        )}
      </div>
      {remove && (
        <div className="chat-bottom chat-confirm">
          <button onClick={() => ask(undefined)}>取消</button>
          <button className="chat-danger" onClick={confirm}>
            {remove === 'all' ? '确认清空' : '确认删除'}
          </button>
        </div>
      )}
    </>
  );
}
