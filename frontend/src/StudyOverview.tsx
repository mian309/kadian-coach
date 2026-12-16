import { useState } from 'react';
import {
  ArrowRight, BookOpen, CalendarDays, ChevronRight, ClipboardCheck, Focus,
  Layers3, PenLine, RefreshCw, RotateCcw, Shapes, Target,
} from 'lucide-react';
import type { Exercise, Progress, Session, Variant } from './api';
import { CHAPTERS } from './course';
import { daysBetween, type ExamAction, type ExamDashboard } from './exam';
import { latestAttempts } from './review';
import { recommended, sequence, todayRows, type ExamLink, type TodayRow, type VisualQuestion } from './study';
import { ChapterGlyph } from './StudyDiagram';
import { Comparison, type OpenVisual } from './VisualStudy';
import { useResource } from './useResource';
import { OfflineCards } from './ProcessCoach';

type Props = {
  preference:string;
  name: string; questions: VisualQuestion[]; issue: string; reload: () => void;
  records: Session[]; variants: Variant[]; exercises: Exercise[]; stats: Progress;
  onStart: (id?: string) => void; onLearn: (id: string) => void; onOpen: OpenVisual;
  onExam: (link: ExamLink) => void; onAction: (action: ExamAction, planned: boolean) => void;
  onPage: (page: 'library' | 'history' | 'learn' | 'review') => void;
};

function Spotlight({ questions, onOpen, onStart, issue, reload }: Pick<Props, 'questions' | 'onOpen' | 'onStart' | 'issue' | 'reload'>) {
  const [preview, setPreview] = useState('');
  const [phase, setPhase] = useState<0 | 1>(0);
  const suggested = recommended(questions);
  const q = questions.find(item => item.id === preview) || suggested || questions[0];
  if (!q) return <section className="spotlight loading" role="status">
    {issue ? <><span>暂时无法读取图解题，其他练习仍可使用。</span><button onClick={reload}>重新加载图解</button></> : '正在绘制图解…'}
  </section>;
  const chapter = CHAPTERS.find(ch => ch.id === q.chapter_id);
  const wrong = sequence(questions, 'wrong');
  const titleBreak = q.title.indexOf('，')+1;
  return <section className="spotlight" aria-label="图解一题">
    <div className="spot-copy">
      <div className="spot-kicker"><Shapes size={18}/>图解一题 <i/> {chapter?.title}</div>
      <h2 aria-live="polite">{titleBreak ? <>{q.title.slice(0,titleBreak)}<wbr/>{q.title.slice(titleBreak)}</> : q.title}</h2>
      <div className="spot-actions">
        <button className="spot-start" onClick={() => suggested ? onOpen({id:q.id,filter:'all',phase}) : onStart(q.exercise_id)}>
          {!suggested ? '自己写推导' : q.result ? q.result.is_correct ? '回看解析' : '再想一想' : '开始答题'} <ArrowRight size={17}/>
        </button>
        <button className="spot-switch" onClick={() => {setPhase(0); setPreview(questions[(questions.indexOf(q)+1)%questions.length].id);}}>
          <RefreshCw size={14}/>换一题
        </button>
      </div>
    </div>
    <Comparison question={q} key={q.id} compact onPhase={setPhase}/>
    <div className="spot-foot">
      <button onClick={() => onOpen({id:q.id,filter:'all'})}><Layers3 size={16}/>
        {suggested ? '全部图解' : '全部答对 · 回看'} <span>已答 {questions.filter(item=>item.result).length} / {questions.length}</span><ChevronRight size={15}/></button>
      {wrong.length > 0 && <button onClick={() => onOpen({id:wrong[0].id,filter:'wrong'})}><RotateCcw size={14}/>重练 {wrong.length} 题</button>}
    </div>
  </section>;
}

const rowIcons = { due: RotateCcw, draft: ClipboardCheck, task: PenLine, resume: PenLine,
  variant: Target, check: ClipboardCheck, schedule: CalendarDays, library: BookOpen, repair: Focus };

function Today({ records, variants, onAction, onExam, onPage, hide }: Pick<Props, 'records' | 'variants' | 'onAction' | 'onExam' | 'onPage'> & {hide:()=>void}) {
  const { data, error, reload } = useResource<ExamDashboard>('/exam');
  const rows = data ? todayRows(data, records, variants) : [];
  const plan = data?.plan;
  const days = plan && data ? daysBetween(data.today,plan.exam_date) : null;
  function follow(row: TodayRow) {
    const action = row.action;
    if (action?.kind === 'card') onExam({tab:'cards',id:action.id});
    else if (action?.kind === 'check') onExam({tab:'check',scope:action.scope});
    else if (action) onAction(action, row.kind === 'task' || row.kind === 'due' || row.kind === 'repair');
    else if (row.kind === 'library') onPage('library');
    else onExam({tab:row.kind === 'schedule' || row.kind === 'repair' ? row.kind : 'check'});
  }
  return <section className="today-box" aria-label="今日安排">
    <header><h2>今日安排</h2><span>{days === null ? '建议从这里开始' : days < 0 ? '待更新' : days ? '距考试 '+days+' 天' : '今天考试'}</span></header>
    {!data && <div role="status">{error ? <button className="text-button" onClick={reload}>重新加载复习安排</button> : '正在读取复习安排…'}</div>}
    <details className="today-why"><summary>为什么这样安排？</summary>
      <p>根据最近作答、未交答卷、已到期的三日复测和当天可用时间安排。打开页面时更新，具体原因见各项说明。{plan?.paused?'当前计划的日期和顺序已暂停调整。':''}</p>
      <button className="text-button" onClick={hide}>关闭今日推荐</button>
    </details>
    <div className="today-list">
      {rows.map((row,i) => {
        const Icon = rowIcons[row.kind];
        return <button key={i} onClick={()=>follow(row)} title={row.detail}>
          <i><Icon size={19}/></i><div><strong>{row.title}</strong><small>{row.detail}</small></div><ChevronRight size={16}/>
        </button>;
      })}
    </div>
    {data?.insights && <div className="home-insights">
      <button onClick={()=>onExam({tab:'map'})}><Layers3 size={15}/>掌握度地图</button>
      <button onClick={()=>onExam({tab:'errors'})}><Focus size={15}/>错因档案{data.insights.open>0 && <b>{data.insights.open}</b>}</button>
    </div>}
    <button className="home-mock" onClick={()=>onExam({tab:'mock',id:data?.mock?.id})}>
      <ClipboardCheck size={18}/><span>
        {data?.mock ? (data.mock.earned===null?'继续 ':'复盘 ')+data.mock.title : '期末模拟卷'}
        <small>{data?.mock ? data.mock.earned===null ? '已动笔 '+data.mock.answered+' / '+data.mock.count+' 题'
          : data.mock.redo_count ? '还有 '+data.mock.redo_count+' 题待补' : '查看逐题解析'
          : '3 套卷 · 选择、填空、计算、证明'}</small>
      </span><ChevronRight size={16}/>
    </button>
    <button className="exam-door" onClick={()=>onExam({tab:'today'})}>进入期末复习 <ArrowRight size={16}/></button>
  </section>;
}

function Activity({stats, onPage}: Pick<Props, 'stats' | 'onPage'>) {
  const total = stats.week.reduce((n, d) => n+d.count,0);
  const max = Math.max(1,...stats.week.map(w=>w.count));
  return <section className="activity-box" aria-label="学习记录摘要">
    <header><h2>近七天</h2><button className="text-button" onClick={()=>onPage('history')}>学习记录 <ChevronRight size={14}/></button></header>
    <p><strong>{total}</strong> 次推导 <small>{stats.excludes_samples ? '自主练习' : '含教学示例'} · 北京时间</small></p>
    <div className="activity-bars">
      {!total && <small className="activity-empty">写下第一次推导后，这里会出现每天的练习次数。</small>}
      {stats.week.map((d,i)=><div key={d.date} aria-label={d.date+'，'+d.count+' 次推导'} title={d.date+' · '+d.count+' 次'}>
        <span>{d.count || ''}</span><i style={{height:d.count ? 58*d.count/max+3 : 3}}/>
        <small>{i===6 ? d.date.slice(5).replace('-','/') : '日一二三四五六'[new Date(d.date).getUTCDay()]}</small>
      </div>)}
    </div>
    <div className="activity-scores" aria-label="近 30 天首答记录">
      <div><strong>{stats.independent_correct} / {stats.independent_attempted}</strong>30 天独立首答正确</div>
      <div><strong>{stats.retest_correct} / {stats.retest_attempted}</strong>30 天复测首答正确</div>
    </div>
    <button className="activity-link" onClick={()=>onPage('review')}>查看错题复盘 <ChevronRight size={15}/></button>
  </section>;
}

export function StudyOverview(props: Props) {
  const { exercises, records, questions, name, onOpen, onLearn, onStart, onPage } = props;
  const [hidden, setHidden]=useState(()=>{try{return localStorage.getItem(props.preference)==='1'}catch{return false}});
  const [temporary,setTemporary]=useState(false);
  function switchToday(next:boolean){
    setHidden(next);
    try {
      if(next)localStorage.setItem(props.preference,'1');else localStorage.removeItem(props.preference);
      setTemporary(false);
    } catch { setTemporary(true); }
  }
  const latest = latestAttempts(records);
  const verified = new Set(latest.filter(r=>r.diagnosis.status==='verified').map(r=>r.exercise_id));
  return <div className="study-home page-enter">
    <header className="study-welcome">
      <div><h1>你好，{name}</h1><p>先看图想一想，再动笔写出每一步。</p></div>
      <button className="button primary" onClick={()=>onStart()}><PenLine size={17}/>开始一次练习</button>
    </header>
    <div className="home-tools"><OfflineCards/>{temporary && <small>浏览器未允许保存本次偏好。</small>}</div>
    <div className="study-columns">
      <Spotlight key={questions.reduce((n,q)=>n+(q.result?.attempts??0),0)} {...props}/>{hidden?
        <section className="today-box"><h2>今日推荐已关闭</h2><p>本机当前账号不展示今日推荐。可以在期末复习里查看自己的日程。</p>
          <button className="text-button" onClick={()=>props.onExam({tab:'schedule'})}>查看复习日程</button>
          <button className="text-button" onClick={()=>switchToday(false)}>恢复今日推荐</button>
        </section>:<Today {...props} hide={()=>switchToday(true)}/>}
      <section className="chapter-area">
        <header><h2>章节学习</h2>
          <button className="text-button" onClick={()=>onPage('learn')}>知识实验室 <ArrowRight size={15}/></button>
        </header>
        <div className="chapter-tiles">
          {CHAPTERS.map((chapter,i)=>{
            const items=exercises.filter(e=>e.chapter_id===chapter.id);
            const completed=items.filter(e=>verified.has(e.id)).length;
            const group=sequence(questions,chapter.id);
            const q=recommended(group)??group[0];
            return <article key={chapter.id}>
              <button className="chapter-read" onClick={()=>onLearn(items[0].concept_id)} disabled={!items.length}>
                <div><span>第 {i+1} 章</span><ChapterGlyph index={i}/></div>
                <h3>{chapter.title}</h3>
                <p>{chapter.summary}</p>
              </button>
              <div className="chapter-progress">
                <span>已核验 {completed}/{items.length}</span>
                {q && <button onClick={()=>onOpen({id:q.id,filter:chapter.id})} aria-label={chapter.title+'图解练习'}>
                  图解 <ChevronRight size={13}/></button>}
              </div>
            </article>;
          })}
        </div>
        <p className="chapter-note">按最近 200 条推导中每题最近一次自主作答统计，图解与教学示例单独记录。</p>
      </section>
      <Activity {...props}/>
    </div>
    {latest.length>0 && <section className="recent-study"><header><h2>最近的推导</h2>
      <button className="text-button" onClick={()=>onPage('history')}>查看全部 <ArrowRight size={14}/></button></header>
      {latest.slice(0,3).map(item=><button key={item.id} onClick={()=>props.onAction({kind:'session',id:item.id},false)}>
        <PenLine size={16}/><strong>{item.title}</strong><span>{item.diagnosis.status==='verified'?'已核验':'继续推导'}</span><ChevronRight size={15}/>
      </button>)}
    </section>}
  </div>;
}
