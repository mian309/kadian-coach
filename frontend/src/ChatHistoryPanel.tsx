import { useEffect, useState } from 'react';
import { Cloud, CloudOff, RefreshCw, ChevronLeft, Search, Trash2, MessagesSquare } from 'lucide-react';
import { useChatSync } from './ChatSyncProvider';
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
  const sync = useChatSync();
  const [choice, choose] = useState<'enable' | 'disable'>();
  const syncing = sync.status === 'pending' || sync.status === 'checking';
  const trouble = sync.status === 'offline' || sync.status === 'failed';
  const guest = sync.status === 'guest';
  const label = {
    guest: '仅存本机',
    local: '云同步未开启',
    merge: '发现云端历史',
    checking: '检查云端…',
    synced: '已同步到云端',
    pending: '正在同步…',
    failed: '同步未完成',
    offline: '离线，联网后重试',
  }[sync.status];
  const [{ chats, error }, setList] = useState(() => archive.list());
  const [remove, ask] = useState<SavedChat | 'all'>();
  const [query, search] = useState('');
  const [warning, warn] = useState('');
  useEffect(() => {
    function refresh(e: StorageEvent) {
      if (e.key === null || e.key.startsWith(archive.prefix)) setList(archive.list());
    }
    const reread = () => setList(archive.list());
    window.addEventListener('storage', refresh);
    window.addEventListener('coach-chat-updated', reread);
    window.addEventListener('coach-chat-removed', reread);
    return () => {
      window.removeEventListener('storage', refresh);
      window.removeEventListener('coach-chat-updated', reread);
      window.removeEventListener('coach-chat-removed', reread);
    };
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
          {chats.length > 0 && !remove && !choice && <button onClick={() => ask('all')}>清空全部</button>}
        </div>
        {choice ? (
          <div className="chat-info" role="alert">
            <h3>{choice === 'enable' ? '在同一账号的设备间续问？' : '关闭同步并清空云端？'}</h3>
            {choice === 'enable' ? (
              <>
                <p>
                  本机已有和今后的问答、输入草稿、题目及确认发送的解题步骤会保存到学习服务器。同一账号登录后可查看、续问和删除。
                </p>
                <p>只同步文字，不含原图或笔迹。同步不会调用 AI，提问仍需主动发送。请先去掉个人信息。</p>
                <p>最多保留最近 30 天内的 30 段对话，每段 20 轮。</p>
              </>
            ) : (
              <p>云端对话会永久删除，本机副本保留。其他设备下次联网同步时会清除同步记录。</p>
            )}
          </div>
        ) : remove ? (
          <div className="chat-info" role="alert">
            <h3>
              {remove === 'all'
                ? sync.enabled
                  ? '清空所有设备的对话？'
                  : '清空本机所有对话？'
                : '删除这段对话？'}
            </h3>
            {remove !== 'all' && <p className="chat-quote">{titleOf(remove)}</p>}
            <p>{sync.enabled && '同步后，其他设备也会删除。'}删除后无法恢复。练习原稿和成绩不会改变。</p>
          </div>
        ) : (
          <>
            <div className="chat-cloud" data-error={trouble}>
              <div className="chat-cloud-row">
                <strong role="status">
                  {sync.enabled && !trouble ? <Cloud size={18} /> : <CloudOff size={18} />}
                  {label}
                </strong>
                {!guest &&
                  (trouble || sync.enabled ? (
                    <button disabled={syncing} onClick={() => sync.run()}>
                      <RefreshCw size={15} />
                      {trouble ? '重试' : '立即同步'}
                    </button>
                  ) : (
                    <button disabled={syncing} onClick={() => choose('enable')}>
                      {sync.status === 'merge' ? '合并记录' : '开启同步'}
                    </button>
                  ))}
              </div>
              {guest && <p>注册或登录后，可在手机和电脑间同步对话。</p>}
              {trouble && <p role="alert">请保留本机记录，联网后重试。同步完成前请勿退出账号。</p>}
              {sync.notice && <p role="status">{sync.notice}</p>}
              <div className="chat-cloud-row">
                <span>最近 30 天 · 30 段 · 每段 20 轮</span>
                {sync.enabled && (
                  <button disabled={syncing || trouble} onClick={() => choose('disable')}>
                    关闭同步
                  </button>
                )}
              </div>
            </div>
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
      {choice && (
        <div className="chat-bottom chat-confirm">
          <button onClick={() => choose(undefined)}>取消</button>
          <button
            disabled={syncing}
            className={choice === 'enable' ? 'chat-primary' : 'chat-danger'}
            onClick={() => {
              sync.run(choice);
              choose(undefined);
            }}
          >
            {choice === 'enable' ? '同意并同步' : '关闭并清空'}
          </button>
        </div>
      )}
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
