import { Component, Suspense, type ReactNode } from 'react';

// A failed module download must not remove navigation or erase a draft.
// A full reload is an explicit choice, since the deployment may have changed.
export class LazyContent extends Component<{ children: ReactNode; plain?: ReactNode }> {
  componentDidCatch() {
    if (this.props.plain) window.dispatchEvent(new Event('coach-math-error'));
  }
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() {
    const { children, plain } = this.props;
    if (this.state.failed) return plain ?? <div className="module-status" role="alert">
      暂时无法打开此页面，请检查连接。刷新会清除尚未提交的输入。
      <button className="text-button" onClick={() => window.location.reload()}>刷新页面</button>
    </div>;
    return <Suspense fallback={plain ?? <div className="module-status" role="status">正在加载学习内容…</div>}>
      {children}
    </Suspense>;
  }
}
