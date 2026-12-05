import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
} from "react";
import {
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Check,
  CheckCheck,
  ChevronRight,
  CircleHelp,
  Clock3,
  FileText,
  Flag,
  Focus,
  History,
  LayoutDashboard,
  Lightbulb,
  LoaderCircle,
  LockKeyhole,
  LogOut,
  Menu,
  Plus,
  ScanLine,
  Settings,
  ShieldCheck,
  Target,
  Trash2,
  Upload,
  X,
  Camera,
  PenLine,
  Keyboard,
  Download,
  CheckCircle2,
  CircleDashed,
  AlertCircle,
  Braces,
  GraduationCap,
  CalendarDays,
} from "lucide-react";
import {
  api,
  APIError,
  backend,
  setBackend,
  token,
  setToken,
  watchIdentityChanges,
  privateFile,
  shareOrOpenFile,
  saveJSON,
  type User,
  type Exercise,
  type Session,
  type Variant,
  type Progress,
  type Knowledge,
  type Document,
  type Health,
  type Job,
  type Hint,
  type Citation,
  type OCRResult,
} from "./api";
import { MathBlock, Modal, Handwriting, CropImage } from "./components";

import { ExerciseLibrary, KnowledgeStudio, LearningRoutes } from "./LearningLibrary";

import { ReviewDesk, NextSteps } from "./ReviewDesk";
import { ExamCenter, ExamEntry } from "./ExamCenter";
import type { ExamAction } from "./exam";
import { CHAPTERS } from "./course";

type Page = "exam" | "review" | "library" | "learn" | "overview" | "workspace" | "practice" | "history" | "materials";
const NAV = [
  { id: "overview", title: "学习概览", icon: LayoutDashboard },
  { id: "exam", title: "期末复习", icon: CalendarDays },
  { id: "library", title: "练习题库", icon: BookOpen },
  { id: "learn", title: "知识实验室", icon: GraduationCap },
  { id: "workspace", title: "卡点诊断", icon: Focus },
  { id: "practice", title: "独立练习", icon: Target },
  { id: "review", title: "错题复盘", icon: Focus },
  { id: "history", title: "学习记录", icon: History },
  { id: "materials", title: "课程资料", icon: BookOpen },
] as const;
const LABELS: Record<string, string> = {
  verified: "已核验",
  needs_revision: "待修正",
  uncertain: "待核对",
  in_progress: "继续推导",
  dependent: "受前步影响",
  incorrect: "这里卡住了",
};
const fmt = (value: string) =>
  new Date(value).toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
const delay = (ms: number) =>
  new Promise((resolve) => window.setTimeout(resolve, ms));
const Brand = () => (
  <div className="brand">
    <span className="brand-mark">
      <Braces size={28} />
      <i />
    </span>
    <div>
      卡点教练<small>把思路，走通。</small>
    </div>
  </div>
);

export default function App() {
  const [page, setPage] = useState<Page>("overview");
  const [learnConcept, setLearnConcept] = useState("determinant");
  const [lessonReturn, setLessonReturn] = useState<Page | null>(null);
  const [examReturn, setExamReturn] = useState(false);
  const [user, setUser] = useState<User | null>(null);
  const [health, setHealth] = useState<Health | null>(null);
  const [exercises, setExercises] = useState<Exercise[]>([]);
  const [knowledge, setKnowledge] = useState<Knowledge[]>([]);
  const [records, setRecords] = useState<Session[]>([]);
  const [variants, setVariants] = useState<Variant[]>([]);
  const [documents, setDocuments] = useState<Document[]>([]);
  const [stats, setStats] = useState<Progress | null>(null);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState("");
  const [sidebar, setSidebar] = useState(false);
  const [settings, setSettings] = useState(false);
  const [authMode, setAuthMode] = useState<"register" | "login">("register");
  const [server, setServer] = useState(backend());
  const [selected, setSelected] = useState("det-01");
  const [session, setSession] = useState<Session | null>(null);
  const [steps, setSteps] = useState(["", ""]);
  const [dirty, setDirty] = useState(false);
  const [inputMode, setInputMode] = useState<
    "text" | "photo" | "handwriting" | "sample"
  >("text");
  const [uploadId, setUploadId] = useState<string | null>(null);
  const [image, setImage] = useState("");
  const [crop, setCrop] = useState<number[] | null>(null);
  const [ocrMode, setOCRMode] = useState<"text" | "formula">("text");
  const [ocr, setOCR] = useState<OCRResult | null>(null);
  const [confirmed, setConfirmed] = useState(false);
  const [citation, setCitation] = useState<Citation | null>(null);
  const [activeVariant, setActiveVariant] = useState<Variant | null>(null);
  const [answer, setAnswer] = useState("");
  const [answerResult, setAnswerResult] = useState<{
    correct: boolean;
    message: string;
  } | null>(null);
  const [thinkEnd, setThinkEnd] = useState(0);
  const [countdown, setCountdown] = useState(0);
  const [appeal, setAppeal] = useState(false);
  const [inspect, setInspect] = useState<Session | null>(null);
  const [confirm, setConfirm] = useState<{
    title: string;
    text: string;
    action: () => Promise<void>;
  } | null>(null);
  const init = useRef(false);
  const workVersion = useRef(0);
  const navigationVersion = useRef(0);
  const photoInput = useRef<HTMLInputElement>(null);
  const docInput = useRef<HTMLInputElement>(null);
  const exercise = exercises.find((e) => e.id === selected);

  const refresh = useCallback(async () => {
    const [progress, sessions, practice, docs] = await Promise.all([
      api<Progress>("/progress"),
      api<Session[]>("/sessions"),
      api<Variant[]>("/variants"),
      api<Document[]>("/documents"),
    ]);
    setStats(progress);
    setRecords(sessions);
    setVariants(practice);
    setDocuments(docs);
  }, []);
  useEffect(() => watchIdentityChanges(() => {
    workVersion.current += 1;
    setSession(null); setImage(""); setUser(null); setReady(false);
    setConfirm(null); setSettings(false); setCitation(null); setInspect(null);
    window.location.reload();
  }), []);
  useEffect(() => {
    if (init.current) return;
    init.current = true;
    void (async () => {
      try {
        if (!token()) {
          const identity = await api<{ token: string; user: User }>(
            "/auth/guest",
            "POST",
            { name: "同学" },
          );
          setToken(identity.token);
        }
        const [me, status, problems, cards] = await Promise.all([
          api<User>("/me"),
          api<Health>("/health"),
          api<Exercise[]>("/exercises"),
          api<Knowledge[]>("/knowledge"),
        ]);
        setUser(me);
        setHealth(status);
        setExercises(problems);
        setKnowledge(cards);
        await refresh();
        setReady(true);
      } catch (e) {
        setError(e instanceof Error ? e.message : "加载失败");
        if (e instanceof APIError && e.status === 401) {
          setAuthMode("login");
          setSettings(true);
        }
      }
    })();
  }, [refresh]);
  useEffect(
    () => () => {
      if (image) URL.revokeObjectURL(image);
    },
    [image],
  );
  useEffect(() => {
    if (!thinkEnd) return;
    const timer = window.setInterval(() => {
      const remaining = Math.max(0, Math.ceil((thinkEnd - Date.now()) / 1000));
      setCountdown(remaining);
      if (!remaining) {
        setThinkEnd(0);
        if (session)
          void api("/sessions/" + session.id + "/events", "POST", {
            kind: "think_finished",
          })
            .then(() =>
              setNotice("30 秒到了。把你的新想法写进步骤，再核验一次。"),
            )
            .catch(() => {});
      }
    }, 250);
    return () => clearInterval(timer);
  }, [thinkEnd, session]);

  const run = async (name: string, action: () => Promise<void>) => {
    if (busy) return;
    setBusy(name);
    setError("");
    setNotice("");
    try {
      await action();
    } catch (e) {
      setError(e instanceof Error ? e.message : "操作没有完成，请重试。");
      if (e instanceof APIError && e.status === 401) {
        setAuthMode("login");
        setSettings(true);
      }
    } finally {
      setBusy("");
    }
  };
  const navigate = (next: Page) => {
    navigationVersion.current += 1;
    setPage(next);
    setSidebar(false);
    setNotice("");
    setError("");
    window.scrollTo({ top: 0, behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? "instant" : "smooth" });
  };
  const openLesson = (conceptId: string) => {
    setLearnConcept(conceptId);
    setLessonReturn(page);
    navigate("learn");
  };
  const resetWork = (id = selected) => {
    workVersion.current += 1;
    setSelected(id);
    setSession(null);
    setSteps(["", ""]);
    setDirty(false);
    setUploadId(null);
    setImage("");
    setCrop(null);
    setOCR(null);
    setConfirmed(false);
    setInputMode("text");
    setThinkEnd(0);
    setCountdown(0);
    setActiveVariant(null);
    setAnswerResult(null);
  };
  const start = (id = "det-01") => {
    setExamReturn(false);
    resetWork(id);
    navigate("workspace");
  };
  const updateStep = (index: number, text: string) => {
    setSteps((old) => old.map((s, i) => (i === index ? text : s)));
    setDirty(true);
  };
  const diagnose = () =>
    run("diagnose", async () => {
      const version = workVersion.current;
      const nonempty = steps.map((s) => s.trim()).filter(Boolean);
      if (!nonempty.length)
        throw new Error("先写下你的推导，每一行填写一个步骤。");
      if (uploadId && !confirmed)
        throw new Error("请先对照原稿，勾选确认识别结果。");
      const result = await api<Session>(
        session ? `/sessions/${session.id}/revise` : "/sessions",
        "POST",
        session
          ? { steps: nonempty, expected_revision: session.revision_count }
          : {
              exercise_id: selected,
              steps: nonempty,
              input_mode: inputMode,
              upload_id: uploadId,
              ocr_confirmed: confirmed,
            },
      );
      if (version !== workVersion.current) return;
      setSession(result);
      setSteps(result.steps);
      setDirty(false);
      await refresh();
    });
  const readHint = (level: number) =>
    run("hint", async () => {
      if (!session) return;
      const version = workVersion.current;
      const hint = await api<Hint>(`/sessions/${session.id}/hints`, "POST", {
        level,
      });
      if (version !== workVersion.current) return;
      setSession((old) =>
        old && old.id === session.id
          ? {
              ...old,
              max_hint: Math.max(old.max_hint, level),
              hints: [...old.hints.filter((h) => h.level !== level), hint],
            }
          : old,
      );
      await refresh();
    });
  const openVariant = (value: Variant) => {
    workVersion.current += 1;
    setActiveVariant(value);
    setAnswer("");
    setAnswerResult(null);
    navigate("practice");
  };
  const examAction = (action: ExamAction) => {
    if (action.kind === "exercise") { start(action.id); setExamReturn(true); }
    else if (action.kind === "session") { void loadSession(action.id); setExamReturn(true); }
    else if (["variant", "generate", "retest"].includes(action.kind)) {
      void run("exam-action", async () => {
        const version = workVersion.current;
        const navigation = navigationVersion.current;
        const item = action.kind === "variant"
          ? (await api<Variant[]>("/variants")).find(v => v.id === action.id)
          : await api<Variant>(action.kind === "generate" ? `/sessions/${action.id}/variant` : `/variants/${action.id}/retest`, "POST", {});
        if (version !== workVersion.current || navigation !== navigationVersion.current) return;
        if (!item) throw new Error("这道练习已不存在，请刷新复习计划后继续。");
        openVariant(item); setExamReturn(true); await refresh();
      });
    }
  };
  const getVariant = () =>
    run("variant", async () => {
      if (session) {
        const version = workVersion.current;
        const variant = await api<Variant>(`/sessions/${session.id}/variant`, "POST", {});
        if (version !== workVersion.current) return;
        openVariant(variant);
        await refresh();
      }
    });
  const submitAnswer = (event: FormEvent) => {
    event.preventDefault();
    void run("answer", async () => {
      if (!activeVariant) return;
      const version = workVersion.current;
      const result = await api<{
        correct: boolean;
        completed: boolean;
        attempts: number;
        first_correct: boolean;
        due_at: string | null;
        message: string;
      }>(`/variants/${activeVariant.id}/answer`, "POST", { answer });
      if (version !== workVersion.current) return;
      setAnswerResult(result);
      setActiveVariant({ ...activeVariant, ...result });
      await refresh();
    });
  };
  const loadSession = (id: string) =>
    run("load", async () => {
      const version = workVersion.current;
      const navigation = navigationVersion.current;
      const value = await api<Session>("/sessions/" + id);
      if (version !== workVersion.current || navigation !== navigationVersion.current) return;
      resetWork(value.exercise_id);
      const loadedVersion = workVersion.current;
      setSession(value);
      setSteps(value.steps);
      setInputMode(value.input_mode as typeof inputMode);
      setUploadId(value.upload_id);
      setConfirmed(true);
      if (value.upload_id) {
        const source = await privateFile(`/uploads/${value.upload_id}/image`);
        if (loadedVersion !== workVersion.current || navigation !== navigationVersion.current) { URL.revokeObjectURL(source); return; }
        setImage(source);
      }
      navigate("workspace");
    });
  const recognize = async (
    id: string,
    mode = ocrMode,
    region: number[] | null = crop,
    version = workVersion.current,
  ) => {
    const job = await api<Job>(`/uploads/${id}/recognize`, "POST", {
      mode,
      crop: region,
    });
    for (let i = 0; i < 120; i++) {
      if (version !== workVersion.current) return;
      await delay(1500);
      const result = await api<Job>("/jobs/" + job.id);
      if (version !== workVersion.current) return;
      if (result.status === "failed")
        throw new Error(result.error || "识别失败，请手动录入。");
      if (result.status === "done" && result.result) {
        setOCR(result.result);
        setConfirmed(false);
        if (result.result.steps.length) {
          setSteps(result.result.steps.slice(0, 30));
          setDirty(true);
        } else
          setNotice(
            "图片中没有读到清晰的公式。请框选完整公式、矩阵或方程组重试，或对照原稿手动录入。",
          );
        return;
      }
    }
    throw new Error("识别时间较长，请稍后重试，或先手动填写步骤。");
  };
  const uploadPhoto = (file: File, mode: "photo" | "handwriting") =>
    run("ocr", async () => {
      const version = workVersion.current;
      if (file.size > 10 * 1024 * 1024) throw new Error("图片不能超过 10 MB。");
      const form = new FormData();
      form.append("file", file);
      const uploaded = await api<{ id: string }>("/uploads", "POST", form);
      if (version !== workVersion.current) return;
      setSession(null);
      setUploadId(uploaded.id);
      setImage(URL.createObjectURL(file));
      setCrop(null);
      setInputMode(mode);
      setOCR(null);
      setConfirmed(false);
      setDirty(true);
      await recognize(uploaded.id, ocrMode, null, version);
    });
  const openPDF = (id: string, pageNumber = 1) =>
    run("pdf", async () => {
      await shareOrOpenFile(
        `/documents/${id}/file`,
        "课程资料.pdf",
        "application/pdf",
        pageNumber,
      );
    });
  const auth = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    void run("auth", async () => {
      const body = {
        username: String(form.get("username")),
        password: String(form.get("password")),
        name: String(form.get("name") || "同学"),
      };
      if (authMode === "register") {
        if (!token()) {
          const guest = await api<{ token: string }>("/auth/guest", "POST", {});
          setToken(guest.token);
        }
        setUser(await api<User>("/auth/register", "POST", body));
        setNotice("账号已建立，当前访客记录已保留。");
        setSettings(false);
        if (!ready) window.location.reload();
      } else {
        const result = await api<{ token: string }>(
          "/auth/login",
          "POST",
          body,
        );
        setToken(result.token);
        window.location.reload();
      }
    });
  };
  const saveServer = (event: FormEvent) => {
    event.preventDefault();
    try {
      setBackend(server);
      window.location.reload();
    } catch (e) {
      setError((e as Error).message);
    }
  };
  const exportData = () =>
    run("export", async () => {
      saveJSON(await api("/export"), "卡点教练-学习记录.json");
      setNotice("学习记录已导出。");
    });
  const sourceModal = citation && (
    <Modal title={citation.title} close={() => setCitation(null)}>
      <span className="eyebrow">
        {citation.source} · {citation.section}
      </span>
      <p className="body-copy">{citation.text}</p>
      {knowledge.find((k) => k.id === citation.id)?.formula && (
        <MathBlock
          value={knowledge.find((k) => k.id === citation.id)!.formula}
        />
      )}
      <div className="source-note">
        <BookOpen size={18} />
        <p>这张卡片由项目编写，用于核对概念和使用条件。</p>
      </div>
      {citation.document && (
        <div className="pdf-citation">
          <strong>
            {citation.document.name} · 第 {citation.document.page} 页
          </strong>
          <blockquote>{citation.document.excerpt}</blockquote>
          <p className="subtle">{citation.document.note}</p>
          <button
            className="button secondary"
            onClick={() =>
              void openPDF(citation.document!.id, citation.document!.page)
            }
          >
            查看原文 <ArrowRight size={15} />
          </button>
        </div>
      )}
    </Modal>
  );

  return (
    <div className="app-shell">
      <a className="skip-content" href="#learning-content">跳到学习内容</a>
      {sidebar && (
        <button
          className="nav-scrim"
          aria-label="收起导航"
          onClick={() => setSidebar(false)}
        />
      )}
      <aside className={"sidebar " + (sidebar ? "is-open" : "")}>
        <Brand />
        <div className="space-label">我的学习空间</div>
        <nav aria-label="主导航">
          {NAV.map((item) => (
            <button
              key={item.id}
              className={"nav-item " + (page === item.id ? "active" : "")}
              aria-current={page === item.id ? "page" : undefined}
              onClick={() => navigate(item.id)}
            >
              <item.icon size={19} />
              <span>{item.title}</span>
              {item.id === "practice" && !!stats?.due_count && (
                <b>{stats.due_count}</b>
              )}
            </button>
          ))}
        </nav>
        <div className="sidebar-note">
          <span className="small-icon">
            <Lightbulb size={20} />
          </span>
          <strong>不急着看答案</strong>
          <p>
            先找到卡住的一步，
            <br />
            再试着自己向前走。
          </p>
          <div className="note-line" />
        </div>
        <div className="sidebar-bottom">
          <button className="nav-item" onClick={() => setSettings(true)}>
            <Settings size={18} />
            <span>账号与设置</span>
          </button>
          <div className="account-chip">
            <span className="avatar">{user?.name.charAt(0) || "同"}</span>
            <div>
              <strong>{user?.name || "同学"}</strong>
              <small>
                {user?.guest ? "访客空间 · 可注册保存登录" : "专属学习空间"}
              </small>
            </div>
          </div>
        </div>
      </aside>
      <nav className="mobile-rail" aria-label="手机快捷导航">{([{id:"overview",label:"首页",icon:LayoutDashboard},{id:"library",label:"题库",icon:BookOpen},{id:"learn",label:"知识",icon:GraduationCap},{id:"review",label:"复盘",icon:Focus},{id:"history",label:"记录",icon:History}] as const).map(item=><button key={item.id} aria-label={"手机导航："+item.label} aria-current={page===item.id?"page":undefined} onClick={()=>navigate(item.id)}><item.icon size={21}/><span>{item.label}</span></button>)}</nav>
      <div className="main-shell">
        <header className="topbar">
          <div className="breadcrumb">
            <button
              className="mobile-menu icon-button"
              aria-label="展开导航"
              onClick={() => setSidebar(true)}
            >
              <Menu size={21} />
            </button>
            <span>线性代数</span>
            <ChevronRight size={14} />
            <strong>{NAV.find((item) => item.id === page)?.title}</strong>
          </div>
          <div className="topbar-right">
            <span className="local-status">
              <i />
              {health?.providers.semantic.ready
                ? "本地双通道就绪"
                : "本地规则核验"}
            </span>
            <button
              className="icon-button help-button"
              aria-label="使用说明"
              onClick={() =>
                setCitation({
                  id: "",
                  title: "怎样使用卡点教练",
                  source: "使用说明",
                  section: "矩阵与初等变换",
                  text: "选择一道题，用文字、图片或手写记录步骤。图片识别后要先对照原稿修改；诊断只指出当前可验证的首个问题。你可以逐层查看提示，修改后重新核验，最后做一道独立变式。无法核验的写法会标为待核对。系统不会替你完成整道题。",
                })
              }
            >
              <CircleHelp size={20} />
            </button>
          </div>
        </header>
        <main id="learning-content" tabIndex={-1}>
          {(error || notice) && (
            <div
              className={"message " + (error ? "error" : "success")}
              role={error ? "alert" : "status"}
            >
              {error ? <AlertCircle size={18} /> : <CheckCircle2 size={18} />}
              <span>{error || notice}</span>
              <button
                aria-label="关闭消息"
                onClick={() => {
                  setError("");
                  setNotice("");
                }}
              >
                <X size={16} />
              </button>
            </div>
          )}
          {!ready ? (
            <div className="connection-state">
              <Brand />
              {error ? (
                <>
                  <h1>连接你的学习空间</h1>
                  <p>
                    先在电脑运行项目启动脚本。手机使用时，填写电脑的局域网地址。
                  </p>
                  <form onSubmit={saveServer}>
                    <label htmlFor="initial-server">服务地址</label>
                    <input
                      id="initial-server"
                      placeholder="http://192.168.1.10:8765"
                      value={server}
                      onChange={(e) => setServer(e.target.value)}
                    />
                    <button className="button primary" type="submit">
                      连接服务 <ArrowRight size={16} />
                    </button>
                  </form>
                  <button
                    className="text-button"
                    onClick={() => window.location.reload()}
                  >
                    重新连接
                  </button>
                  <button
                    className="text-button"
                    onClick={() => {
                      setAuthMode("login");
                      setSettings(true);
                    }}
                  >
                    登录已有账号
                  </button>
                </>
              ) : (
                <>
                  <LoaderCircle className="spin" size={28} />
                  <p>正在打开学习空间…</p>
                </>
              )}
            </div>
          ) : (
            <>
              {examReturn && (page === "workspace" || page === "practice") && <div className="exam-return-bar"><span><CalendarDays size={16} />正在执行复习任务</span><button className="text-button" onClick={() => { setExamReturn(false); navigate("exam"); }}>返回复习安排 <ArrowRight size={15} /></button></div>}
              {page === "exam" && <ExamCenter key={user?.id} onAction={examAction} onLearn={openLesson} />}
              {page === "review" && <ReviewDesk onLearn={openLesson} records={records} exercises={exercises} onSession={id=>void loadSession(id)} onStart={start} onInspect={id=>void run("inspect", async()=>setInspect(await api<Session>("/sessions/"+id)))}/>}
              {page === "library" && <ExerciseLibrary exercises={exercises} knowledge={knowledge} records={records} onStart={start}/>}
              {page === "learn" && <KnowledgeStudio onReturn={lessonReturn ? () => navigate(lessonReturn) : undefined} returnLabel={lessonReturn === "workspace" ? "继续当前推导" : lessonReturn === "exam" ? "返回期末复习" : "返回复盘"} initialConcept={learnConcept} knowledge={knowledge} exercises={exercises} records={records} onStart={start}/>}
              {page === "overview" && (
                <div className="overview page-enter">
                  <div className="page-heading">
                    <div>
                      <span className="eyebrow">我的学习工作台</span>
                      <h1>
                        {user?.name === "同学"
                          ? "今天，也把思路走通。"
                          : `${user?.name}，今天也把思路走通。`}
                      </h1>
                      <p>写下思路，找到卡点，再试着独立完成。</p>
                    </div>
                    <span className="chapter-pill">
                      <BookOpen size={15} />
                      线性代数 · 六章核心专题
                    </span>
                  </div>
                  <section className="hero">
                    <div className="hero-copy">
                      <span className="hero-label">
                        <span />
                        从你的推导开始
                      </span>
                      <h2>
                        这一步，
                        <br />
                        为什么？
                      </h2>
                      <p>
                        把不确定的推导写下来。先定位需要核对的一步，再用提示把思路接起来。
                      </p>
                      <button
                        className="button primary"
                        onClick={() => start()}
                      >
                        开始一次练习 <ArrowRight size={17} />
                      </button>
                      <small>拍照、手写或文字输入都可以</small>
                      <ol className="hero-workflow" aria-label="练习过程"><li>写下思路</li><li>找到卡点</li><li>自己修正</li></ol>
                    </div>
                    <div
                      className="hero-paper"
                      aria-label="示意：发现卡点，提示后自己修正"
                    >
                      <div className="paper-header">
                        <span>推导草稿 / 二阶行列式</span>
                        <PenLine size={16} />
                      </div>
                      <MathBlock value={String.raw`A=\begin{bmatrix}2&3\\1&4\end{bmatrix}`} />
                      <div className="paper-step">
                        <span>01</span>
                        <MathBlock inline value={String.raw`|A|=2\times 4-3\times 1`} />
                        <Check size={17} />
                      </div>
                      <div className="paper-step marked">
                        <span>02</span>
                        <MathBlock inline value="=8-3=6" />
                        <Focus size={17} />
                      </div>
                      <div className="coach-bubble">
                        <span>
                          <Lightbulb size={17} />
                        </span>
                        <strong>先核对这里</strong>
                        <p>展开方法没问题。8 − 3 的结果，再算一次？</p>
                      </div>
                      <div className="paper-footer">
                        <span>含错误的教学示意</span>
                        <span>你的思路，值得保留</span>
                      </div>
                    </div>
                  </section>
                  <ExamEntry key={user?.id} onOpen={() => navigate("exam")} />
                  <LearningRoutes count={exercises.length} onLibrary={()=>navigate("library")} onLearn={()=>navigate("learn")}/>
                  <NextSteps records={records} variants={variants} exercises={exercises} onSession={id=>void loadSession(id)} onStart={start} onPractice={()=>navigate("practice")}/>
                  <section className="stat-grid" aria-label="真实学习统计">
                    {[
                      {
                        icon: PenLine,
                        value: stats?.sessions || 0,
                        name: "记录过的练习",
                        sub: "每一份思路都有迹可循",
                      },
                      {
                        icon: CheckCheck,
                        value: stats?.corrected || 0,
                        name: "完成核验",
                        sub: "已走通本题要求的结果",
                      },
                      {
                        icon: Target,
                        value: `${stats?.independent_correct || 0} / ${stats?.independent_attempted || 0}`,
                        name: "独立首答正确",
                        sub: "换一道题，检验是否会了",
                      },
                      {
                        icon: Clock3,
                        value: stats?.due_count || 0,
                        name: "待三日复测",
                        sub: "隔几天，还能自己做吗",
                      },
                    ].map((stat, i) => (
                      <div className="stat-card" key={stat.name}>
                        <div>
                          <span className={"stat-icon color-" + i}>
                            <stat.icon size={19} />
                          </span>
                          <span className="stat-label">{stat.name}</span>
                        </div>
                        <strong>{stat.value}</strong>
                        <small>{stat.sub}</small>
                      </div>
                    ))}
                  </section>
                  <div className="overview-bottom">
                    <section className="panel chapter-panel">
                      <div className="section-heading">
                        <div>
                          <h2>从这里开始</h2>
                          <p>六个章节，17 个核心知识点</p>
                        </div>
                        <span className="muted-label">{exercises.length} 道引导练习</span>
                      </div>
                      <div className="topic-list">
                        {CHAPTERS.map((chapter, index) => (
                            <button
                              className="topic-row"
                              key={chapter.id}
                              onClick={() => openLesson(knowledge.find(k => k.chapter_id === chapter.id)?.id || 'determinant')}
                            >
                              <span className="topic-number">0{index + 1}</span>
                              <div>
                                <strong>{chapter.title}</strong>
                                <small>{chapter.summary}</small>
                              </div>
                              <span className="topic-duration">
                                {exercises.filter(e => e.chapter_id === chapter.id).length} 道练习
                              </span>
                              <ArrowRight size={17} />
                            </button>
                          ))}
                      </div>
                    </section>
                    <section className="panel recent-panel">
                      <div className="section-heading">
                        <div>
                          <h2>最近的思路</h2>
                          <p>继续上一次的小进步</p>
                        </div>
                        <button
                          className="text-button"
                          onClick={() => navigate("history")}
                        >
                          全部 <ChevronRight size={14} />
                        </button>
                      </div>
                      {records.length ? (
                        <div className="recent-list">
                          {records.slice(0, 3).map((record) => (
                            <button
                              key={record.id}
                              onClick={() => void loadSession(record.id)}
                            >
                              <span
                                className={
                                  "record-dot " + record.diagnosis.status
                                }
                              />
                              <div>
                                <strong>{record.title}</strong>
                                <small>
                                  {fmt(record.updated_at)} ·{" "}
                                  {record.revision_count} 次修订
                                </small>
                              </div>
                              <ChevronRight size={16} />
                            </button>
                          ))}
                        </div>
                      ) : (
                        <div className="empty-state compact">
                          <span className="empty-illustration">
                            <FileText size={30} />
                            <i>
                              <Plus size={13} />
                            </i>
                          </span>
                          <h3>第一份思路，等你写下</h3>
                          <p>
                            完成一次诊断后，
                            <br />
                            这里会记住你的卡点与修正。
                          </p>
                          <button
                            className="text-button"
                            onClick={() => start()}
                          >
                            去写第一步 <ArrowRight size={15} />
                          </button>
                        </div>
                      )}
                      <div className="quiet-note">
                        <ShieldCheck size={16} />
                        <p>记录仅对你可见，支持导出和删除。</p>
                      </div>
                    </section>
                  </div>
                </div>
              )}
              {page === "workspace" && exercise && (
                <div className="workspace page-enter">
                  <div className="page-heading compact-heading">
                    <div>
                      <span className="eyebrow">
                        先定位，再提示，最后自己做
                      </span>
                      <h1>把卡住的一步，找出来。</h1>
                    </div>
                    <button
                      className="button secondary"
                      disabled={!!busy}
                      onClick={() => {
                        if (session || steps.some(Boolean))
                          setConfirm({
                            title: "开始新的练习",
                            text: "已诊断的步骤会保留在学习记录里。尚未提交的草稿会被清空。",
                            action: async () => resetWork(),
                          });
                        else resetWork();
                      }}
                    >
                      <Plus size={16} />
                      新练习
                    </button>
                  </div>
                  <section className="problem-strip">
                    <div className="problem-title">
                      <span className="problem-tag">当前题目</span>
                      <select
                        aria-label="选择练习题目"
                        value={selected}
                        disabled={!!busy || !!session}
                        onChange={(e) => resetWork(e.target.value)}
                      >
                        {CHAPTERS.map(chapter => <optgroup key={chapter.id} label={chapter.title}>{exercises.filter(e => e.chapter_id === chapter.id).map(e => <option value={e.id} key={e.id}>{e.title}</option>)}</optgroup>)}
                      </select>
                      <p>{exercise.prompt}</p>
                    </div>
                    <MathBlock value={exercise.latex} />
                    <span className="difficulty">{exercise.difficulty}</span>
                  </section>
                  <div className="workspace-grid">
                    <section className="panel original-panel">
                      <div className="section-heading">
                        <h2>
                          <FileText size={17} />
                          你的原稿
                        </h2>
                        <span className="muted-label">始终保留</span>
                      </div>
                      <div className="segmented">
                        {[
                          { id: "text", icon: Keyboard, label: "文字" },
                          { id: "photo", icon: Camera, label: "拍照" },
                          { id: "handwriting", icon: PenLine, label: "手写" },
                        ].map((tab) => (
                          <button
                            key={tab.id}
                            className={
                              inputMode === tab.id ||
                              (inputMode === "sample" && tab.id === "text")
                                ? "active"
                                : ""
                            }
                            disabled={!!busy || !!session}
                            onClick={() =>
                              setInputMode(tab.id as typeof inputMode)
                            }
                          >
                            <tab.icon size={15} />
                            {tab.label}
                          </button>
                        ))}
                      </div>
                      {image ? (
                        <div className="image-input">
                          <CropImage src={image} onChange={setCrop} />
                          <button
                            className="text-button full"
                            disabled={!!busy}
                            onClick={() =>
                              void run("save-image", async () => {
                                if (uploadId)
                                  await shareOrOpenFile(
                                    `/uploads/${uploadId}/image`,
                                    "学习原稿.png",
                                    "image/png",
                                  );
                              })
                            }
                          >
                            <Download size={13} />
                            保存原稿
                          </button>
                          <label className="field-label" htmlFor="ocr-mode">
                            识别方式
                          </label>
                          <select
                            id="ocr-mode"
                            value={ocrMode}
                            onChange={(e) =>
                              setOCRMode(e.target.value as typeof ocrMode)
                            }
                          >
                            <option value="text">文字与多行步骤</option>
                            <option value="formula" disabled={health?.providers.formula_ocr_installed === false}>
                              {health?.providers.formula_ocr_installed === false ? "公式 / 矩阵 · 当前服务未启用" : "公式 / 矩阵 · 建议框选"}
                            </option>
                          </select>
                          <button
                            className="button secondary full"
                            disabled={!!busy || !!session}
                            onClick={() =>
                              void run("ocr", async () => {
                                if (uploadId) await recognize(uploadId);
                              })
                            }
                          >
                            <ScanLine size={16} />
                            {busy === "ocr" ? "本地识别中…" : "重新识别选区"}
                          </button>
                          {!session && (
                            <button
                              className="text-button full"
                              disabled={!!busy}
                              onClick={() => photoInput.current?.click()}
                            >
                              更换原稿
                            </button>
                          )}
                        </div>
                      ) : inputMode === "handwriting" ? (
                        <Handwriting
                          busy={!!busy}
                          onSave={(file) =>
                            void uploadPhoto(file, "handwriting")
                          }
                        />
                      ) : inputMode === "photo" ? (
                        <button
                          className="upload-zone"
                          disabled={!!busy}
                          onClick={() => photoInput.current?.click()}
                        >
                          <span>
                            <Camera size={29} />
                          </span>
                          <strong>拍照或上传原稿</strong>
                          <small>
                            PNG / JPEG / WebP
                            <br />
                            10 MB 以内，尽量清晰、平整
                          </small>
                        </button>
                      ) : (
                        <div className="text-input-guide">
                          <div className="guide-graphic">
                            <PenLine size={30} />
                            <span />
                            <span />
                            <span />
                          </div>
                          <h3>沿着你的思路写</h3>
                          <p>
                            在右侧逐行记录推导，
                            <br />
                            不需要一次就做对。
                          </p>
                          <div className="syntax-box">
                            <span>本题可识别的写法</span>
                            <code>{exercise.input_help}</code>
                          </div>
                          <button
                            className="text-button"
                            disabled={!!busy || !!session}
                            onClick={() => {
                              setSteps(exercise.sample_steps);
                              setInputMode("sample");
                              setDirty(true);
                            }}
                          >
                            先体验一个教学示例 <ArrowRight size={14} />
                          </button>
                          {inputMode === "sample" && (
                            <p className="sample-label">
                              当前为教学示例，不是真实作业。
                            </p>
                          )}
                        </div>
                      )}
                      <input
                        ref={photoInput}
                        type="file"
                        className="sr-only"
                        accept="image/png,image/jpeg,image/webp"
                        capture="environment"
                        onChange={(e) => {
                          if (e.target.files?.[0])
                            void uploadPhoto(e.target.files[0], "photo");
                          e.target.value = "";
                        }}
                      />
                      <div className="original-foot">
                        <ShieldCheck size={15} />
                        <span>原稿私有保存，30 天后自动清理</span>
                      </div>
                    </section>
                    <section className="panel steps-panel">
                      <div className="section-heading">
                        <h2>
                          <PenLine size={17} />
                          推导步骤
                        </h2>
                        <span className="muted-label">{steps.length} 步</span>
                      </div>
                      {ocr && (
                        <div className="ocr-note">
                          <ScanLine size={16} />
                          <div>
                            <strong>识别完成，请先核对</strong>
                            <p>{ocr.note}</p>
                            {ocr.warnings?.map((warning) => (
                              <p className="warning-text" key={warning}>{warning}</p>
                            ))}
                            {!!ocr.alternatives?.length && (
                              <details>
                                <summary>对照备选识别结果</summary>
                                <p>请以原图为准。需要采用备选内容时，可复制到下方步骤并修改。</p>
                                {ocr.alternatives.map((alternative) => (
                                  <div key={alternative.label}>
                                    <strong>{alternative.label}</strong>
                                    <p style={{ overflowWrap: "anywhere", userSelect: "text" }}>{alternative.text}</p>
                                  </div>
                                ))}
                              </details>
                            )}
                            {ocr.lines.some((l) => l.uncertain) && (
                              <span className="warning-text">
                                有低置信度文本，请特别检查负号、分数和行列。
                              </span>
                            )}
                          </div>
                        </div>
                      )}
                      <div className="step-list">
                        {steps.map((step, index) => {
                          const result = session?.diagnosis.steps[index];
                          const valid = result?.text === step;
                          const state = valid ? result.status : "";
                          return (
                            <div className={"step-item " + state} key={index}>
                              <div className="step-number">
                                {String(index + 1).padStart(2, "0")}
                              </div>
                              <div className="step-content">
                                <div className="step-input-wrap">
                                  <textarea
                                    aria-label={`第 ${index + 1} 步`}
                                    value={step}
                                    maxLength={800}
                                    placeholder={
                                      index === 0
                                        ? "写下你的第一步，例如 det(A) = 2*4 - 3*1"
                                        : "接着写下一步…"
                                    }
                                    onChange={(e) =>
                                      updateStep(index, e.target.value)
                                    }
                                    rows={2}
                                    disabled={!!busy}
                                  />
                                  {steps.length > 1 && (
                                    <button
                                      className="remove-step"
                                      aria-label={`删除第 ${index + 1} 步`}
                                      disabled={!!busy}
                                      onClick={() => {
                                        setSteps((old) =>
                                          old.filter((_, i) => i !== index),
                                        );
                                        setDirty(true);
                                      }}
                                    >
                                      <X size={13} />
                                    </button>
                                  )}
                                </div>
                                {valid && (
                                  <div className={"step-verdict " + state}>
                                    {state === "verified" ? (
                                      <CheckCircle2 size={15} />
                                    ) : state === "dependent" ? (
                                      <ArrowDown size={14} />
                                    ) : (
                                      <Focus size={15} />
                                    )}
                                    <div>
                                      <strong>{LABELS[state]}</strong>
                                      <p>{result.reason}</p>
                                    </div>
                                  </div>
                                )}
                              </div>
                            </div>
                          );
                        })}
                      </div>
                      <button
                        className="add-step"
                        disabled={!!busy || steps.length >= 30}
                        onClick={() => {
                          setSteps((old) => [...old, ""]);
                          setDirty(true);
                        }}
                      >
                        <Plus size={16} />
                        再写一步
                      </button>
                      {uploadId && (
                        <label className="check-label">
                          <input
                            type="checkbox"
                            checked={confirmed}
                            disabled={!!busy}
                            onChange={(e) => setConfirmed(e.target.checked)}
                          />
                          <span>我已对照原稿检查，并修改了识别错误。</span>
                        </label>
                      )}
                      <div className="steps-actions">
                        <span>
                          {session
                            ? `已保存 · ${session.revision_count} 次修订${dirty ? " · 有未核验修改" : ""}`
                            : "每行一步，先保留你的完整思路"}
                        </span>
                        <button
                          className="button primary"
                          disabled={
                            !!busy ||
                            !steps.some((s) => s.trim()) ||
                            (!!uploadId && !confirmed)
                          }
                          onClick={() => void diagnose()}
                        >
                          {busy === "diagnose" ? (
                            <LoaderCircle className="spin" size={17} />
                          ) : (
                            <Focus size={17} />
                          )}{" "}
                          {busy === "diagnose"
                            ? "正在核验…"
                            : session
                              ? "修改好了，再核验"
                              : "找到我的卡点"}
                        </button>
                      </div>
                      {session && (
                        <div className="diagnosis-foot">
                          <span>
                            {session.diagnosis.semantic.state === "checked"
                              ? "符号与本地语义双通道已核对"
                              : session.diagnosis.semantic.state ===
                                  "unavailable"
                                ? "语义通道未完成，本次使用规则核验"
                                : "确定性规则核验 · 语义通道未启用"}
                          </span>
                          <button
                            className="text-button"
                            onClick={() => setAppeal(true)}
                          >
                            <Flag size={13} />
                            对判断有异议
                          </button>
                        </div>
                      )}
                    </section>
                    <aside className="coach-panel">
                      <div className="coach-heading">
                        <span className="coach-icon">
                          <Lightbulb size={22} />
                        </span>
                        <div>
                          <h2>教练在这里</h2>
                          <p>只给你下一步需要的提示</p>
                        </div>
                      </div>
                      <div
                        className={
                          "coach-summary " + (session?.diagnosis.status || "")
                        }
                      >
                        <span className="eyebrow">
                          {!session
                            ? "准备好了就开始"
                            : dirty
                              ? "新思路，值得再核验"
                              : session.diagnosis.status === "verified"
                                ? "这次，你走通了"
                                : "先关注这一步"}
                        </span>
                        <h3>
                          {!session
                            ? "思路先写下来，\n我们一起找卡点。"
                            : dirty
                              ? "改完后，点一下\n「再核验」。"
                              : session.diagnosis.summary}
                        </h3>
                        <p>
                          {!session
                            ? "没有标准的起步方式。先把你已经想到的写出来。"
                            : session.diagnosis.status === "uncertain"
                              ? "证据不足时，我会保留判断。先确认原稿与输入是否一致。"
                              : session.diagnosis.status === "verified"
                                ? "换一组数字，独立试试，看看是否真的掌握了。"
                                : "不用推翻所有步骤，先核对眼前的这一处。"}
                        </p>
                      </div>
                      <button className="text-button" onClick={() => openLesson(exercise.concept_id)}><BookOpen size={16} />回到概念讲解</button>
                      {session?.diagnosis.status === "verified" && !dirty ? (
                        <div className="completion-card">
                          <CheckCheck size={30} />
                          <strong>现在，靠自己试一题</strong>
                          <p>
                            同一知识点，新的数字，
                            <br />
                            不提供提示。
                          </p>
                          <button
                            className="button primary full"
                            disabled={!!busy}
                            onClick={() => void getVariant()}
                          >
                            进入独立检验 <ArrowRight size={16} />
                          </button>
                        </div>
                      ) : (
                        <>
                          <div className="hint-list">
                            {["回忆概念", "看看方法", "关键一步"].map(
                              (name, i) => {
                                const level = i + 1;
                                const hint = session?.hints?.find(
                                  (h) => h.level === level,
                                );
                                const locked =
                                  !session || level > session.max_hint + 1;
                                return (
                                  <div
                                    className={
                                      "hint-card " + (hint ? "opened" : "")
                                    }
                                    key={name}
                                  >
                                    <button
                                      className="hint-trigger"
                                      onClick={() => {
                                        if (!hint) void readHint(level);
                                      }}
                                      disabled={
                                        !!busy || locked || !!hint || dirty
                                      }
                                    >
                                      <span className="hint-number">
                                        {level}
                                      </span>
                                      <div>
                                        <strong>{name}</strong>
                                        <small>
                                          {
                                            [
                                              "想起一个定义或条件",
                                              "找到运算的方向",
                                              "聚焦眼前的一小步",
                                            ][i]
                                          }
                                        </small>
                                      </div>
                                      {hint ? (
                                        <Check size={16} />
                                      ) : locked ? (
                                        <LockKeyhole size={15} />
                                      ) : (
                                        <Plus size={16} />
                                      )}
                                    </button>
                                    {hint && (
                                      <div className="hint-content">
                                        <p>{hint.text}</p>
                                        <button
                                          className="citation-link"
                                          onClick={() => {
                                            setCitation(hint.citation);
                                            if (session)
                                              void api(
                                                `/sessions/${session.id}/events`,
                                                "POST",
                                                { kind: "source_opened" },
                                              ).catch(() => {});
                                          }}
                                        >
                                          <BookOpen size={13} />
                                          {hint.citation.document
                                            ? `资料第 ${hint.citation.document.page} 页`
                                            : hint.citation.title}
                                          <ChevronRight size={13} />
                                        </button>
                                      </div>
                                    )}
                                  </div>
                                );
                              },
                            )}
                          </div>
                          <button
                            className="think-button"
                            disabled={!session || !!busy || !!thinkEnd}
                            onClick={() =>
                              void run("think", async () => {
                                if (session) {
                                  await api(
                                    `/sessions/${session.id}/events`,
                                    "POST",
                                    { kind: "think_started" },
                                  );
                                  setThinkEnd(Date.now() + 30000);
                                  setCountdown(30);
                                }
                              })
                            }
                          >
                            <Clock3 size={17} />
                            {thinkEnd
                              ? `留给自己 ${countdown} 秒`
                              : "先让我自己再想 30 秒"}
                          </button>
                          <p className="coach-footer">
                            提示可以帮你跨过卡点，
                            <br />
                            下一步，还是留给你自己。
                          </p>
                        </>
                      )}
                    </aside>
                  </div>
                </div>
              )}
              {page === "practice" && (
                <div className="practice page-enter">
                  <div className="page-heading">
                    <div>
                      <span className="eyebrow">理解，经过独立完成才算数</span>
                      <h1>换一道题，自己试试看。</h1>
                      <p>首次作答单独记录，三天后再做一次复测。</p>
                    </div>
                    <span className="chapter-pill">
                      <Target size={15} />
                      无提示练习
                    </span>
                  </div>
                  {activeVariant ? (
                    <div className="practice-layout">
                      <section className="panel practice-paper">
                        <button
                          className="text-button"
                          onClick={() => {
                            setActiveVariant(null);
                            setAnswerResult(null);
                          }}
                        >
                          <ArrowLeft size={15} />
                          返回练习列表
                        </button>
                        <div className="practice-meta">
                          <span className="problem-tag">
                            {activeVariant.is_retest ? "三日复测" : "独立变式"}
                          </span>
                          <span>已尝试 {activeVariant.attempts} 次</span>
                        </div>
                        <h2>{activeVariant.title}</h2>
                        <p>{activeVariant.instruction}</p>
                        <MathBlock value={activeVariant.latex} />
                        <form onSubmit={submitAnswer}>
                          <label htmlFor="variant-answer">你的答案</label>
                          <input
                            id="variant-answer"
                            autoComplete="off"
                            value={answer}
                            maxLength={800}
                            onChange={(e) => setAnswer(e.target.value)}
                            placeholder="填写数值、分数或 [[第一行],[第二行]]"
                            disabled={activeVariant.completed || !!busy}
                          />
                          <button
                            className="button primary"
                            type="submit"
                            disabled={
                              !!busy ||
                              !answer.trim() ||
                              activeVariant.completed
                            }
                          >
                            {activeVariant.completed ? (
                              <CheckCheck size={17} />
                            ) : (
                              <Check size={17} />
                            )}{" "}
                            {activeVariant.completed
                              ? "已完成本题"
                              : "提交我的答案"}
                          </button>
                        </form>
                        {answerResult && (
                          <div
                            className={
                              "answer-result " +
                              (answerResult.correct ? "correct" : "")
                            }
                            role="status"
                          >
                            {answerResult.correct ? (
                              <CheckCircle2 size={22} />
                            ) : (
                              <CircleDashed size={22} />
                            )}
                            <div>
                              <strong>
                                {answerResult.correct
                                  ? "这一次，独立完成了。"
                                  : "还有一处需要再看看。"}
                              </strong>
                              <p>{answerResult.message}</p>
                            </div>
                          </div>
                        )}
                        {activeVariant.completed && (
                          <p className="subtle">
                            {activeVariant.first_correct
                              ? "本题计入「独立首答正确」。"
                              : "记录为多次尝试后答对，不计入首答正确。"}
                            {activeVariant.due_at &&
                              `复测开放：${fmt(activeVariant.due_at)}`}
                          </p>
                        )}
                      </section>
                      <aside className="practice-aside">
                        <div className="study-badge">
                          <GraduationCap size={40} />
                        </div>
                        <h3>让理解多停留一会儿</h3>
                        <p>
                          刚看完提示会做，
                          <br />
                          和过几天还能做，是两件事。
                        </p>
                        <ol>
                          <li>
                            <span>现在</span>独立完成同类题
                          </li>
                          <li>
                            <span>三天后</span>换题，无提示复测
                          </li>
                          <li>
                            <span>每一周</span>回顾卡点的变化
                          </li>
                        </ol>
                        <div className="quiet-note">
                          <ShieldCheck size={17} />
                          <p>答案由服务端计算核验，不提前展示完整解题过程。</p>
                        </div>
                      </aside>
                    </div>
                  ) : variants.length ? (
                    <div className="variant-grid">
                      {variants.map((item) => (
                        <section className="panel variant-card" key={item.id}>
                          <div>
                            <span className="problem-tag">
                              {item.is_retest ? "三日复测" : "独立变式"}
                            </span>
                            <span
                              className={
                                "status-badge " +
                                (item.completed ? "verified" : "in_progress")
                              }
                            >
                              {item.completed
                                ? "已完成"
                                : item.attempts
                                  ? "继续尝试"
                                  : "待作答"}
                            </span>
                          </div>
                          <h3>{item.title}</h3>
                          <MathBlock value={item.latex} />
                          <p>
                            {item.first_correct === true
                              ? "首次独立作答正确"
                              : item.completed
                                ? "多次尝试后完成"
                                : "先自己完成，再核验结果"}
                          </p>
                          <button
                            className="button secondary full"
                            onClick={() => openVariant(item)}
                          >
                            {item.completed ? "查看本题记录" : "开始独立练习"}
                            <ArrowRight size={15} />
                          </button>
                          {item.due_at && !item.is_retest && (
                            <button
                              className="text-button full"
                              disabled={
                                new Date(item.due_at).getTime() > Date.now() ||
                                !!busy
                              }
                              onClick={() =>
                                void run("retest", async () => {
                                  openVariant(
                                    await api<Variant>(
                                      `/variants/${item.id}/retest`,
                                      "POST",
                                      {},
                                    ),
                                  );
                                  await refresh();
                                })
                              }
                            >
                              <Clock3 size={14} />
                              {new Date(item.due_at).getTime() > Date.now()
                                ? `${fmt(item.due_at)} 开放复测`
                                : "进入三日复测"}
                            </button>
                          )}
                        </section>
                      ))}
                    </div>
                  ) : (
                    <section className="panel empty-state spacious">
                      <span className="empty-illustration">
                        <Target size={36} />
                      </span>
                      <h2>先走通一道题，再独立检验</h2>
                      <p>
                        在卡点诊断里完成修正，教练会给你一道
                        <br />
                        相同知识点、不同数字的独立练习。
                      </p>
                      <button
                        className="button primary"
                        onClick={() => start()}
                      >
                        先做一次卡点诊断 <ArrowRight size={16} />
                      </button>
                    </section>
                  )}
                </div>
              )}
              {page === "history" && (
                <div className="history-page page-enter">
                  <div className="page-heading">
                    <div>
                      <span className="eyebrow">进步，藏在一次次修正里</span>
                      <h1>回头看看，思路走了多远。</h1>
                      <p>只展示你的真实练习记录，保留最近 30 天。</p>
                    </div>
                    <button
                      className="button secondary"
                      disabled={!!busy}
                      onClick={() => void exportData()}
                    >
                      <Download size={16} />
                      导出记录
                    </button>
                  </div>
                  <div className="history-summary">
                    <section className="panel weekly-panel">
                      <div className="section-heading">
                        <div>
                          <h2>最近七天</h2>
                          <p>每天留下的练习</p>
                        </div>
                        <span className="problem-tag">
                          {stats?.sessions || 0} 份记录
                        </span>
                      </div>
                      <div className="week-chart" aria-label="最近七天练习数量">
                        {stats?.week.map((day) => (
                          <div key={day.date}>
                            <span>{day.count}</span>
                            <div className="bar-track">
                              <i
                                style={{
                                  height: day.count
                                    ? `${Math.max(8, (day.count / Math.max(...stats.week.map((x) => x.count), 1)) * 100)}%`
                                    : "3px",
                                }}
                              />
                            </div>
                            <small>
                              {new Date(
                                day.date + "T12:00:00",
                              ).toLocaleDateString("zh-CN", {
                                weekday: "short",
                              })}
                            </small>
                          </div>
                        ))}
                      </div>
                    </section>
                    <section className="panel weak-panel">
                      <div className="section-heading">
                        <div>
                          <h2>值得再看一眼</h2>
                          <p>卡点与首次独立作答，一起看</p>
                        </div>
                        <Focus size={19} />
                      </div>
                      {stats?.concepts.filter((c) => c.sessions).length ? (
                        stats.concepts
                          .filter((c) => c.sessions)
                          .sort((a, b) => b.issues - a.issues)
                          .map((concept) => (
                            <div className="weak-row" key={concept.id}>
                              <div>
                                <strong>{concept.title}</strong>
                                <small>
                                  出现卡点 {concept.issues} 次 · 查看提示{" "}
                                  {concept.hints} 层
                                </small>
                              </div>
                              <span>
                                {concept.independent_correct}/
                                {concept.independent_attempted}
                                <small>独立首答</small>
                              </span>
                            </div>
                          ))
                      ) : (
                        <div className="empty-state compact">
                          <CircleDashed size={30} />
                          <p>
                            练习后，这里会呈现
                            <br />
                            你需要巩固的概念。
                          </p>
                        </div>
                      )}
                    </section>
                  </div>
                  <section className="panel record-panel">
                    <div className="section-heading">
                      <h2>每一次思考的轨迹</h2>
                      <span className="muted-label">{records.length} 条</span>
                    </div>
                    {records.length ? (
                      <div className="record-table">
                        <div className="record-table-head">
                          <span>题目与时间</span>
                          <span>当前进展</span>
                          <span>提示 / 修订</span>
                          <span>操作</span>
                        </div>
                        {records.map((record) => (
                          <div className="record-table-row" key={record.id}>
                            <div>
                              <strong>{record.title}</strong>
                              <small>
                                {fmt(record.created_at)}
                                {record.input_mode === "sample" &&
                                  " · 教学示例"}
                              </small>
                            </div>
                            <span
                              className={
                                "status-badge " + record.diagnosis.status
                              }
                            >
                              {LABELS[record.diagnosis.status]}
                            </span>
                            <span className="record-count">
                              {record.max_hint} 层 / {record.revision_count} 次
                            </span>
                            <div className="record-actions">
                              <button
                                className="text-button"
                                disabled={!!busy}
                                onClick={() => void loadSession(record.id)}
                              >
                                继续
                              </button>
                              <button
                                className="icon-button"
                                aria-label={"查看修订 " + record.title}
                                onClick={() =>
                                  void run("inspect", async () =>
                                    setInspect(
                                      await api<Session>(
                                        "/sessions/" + record.id,
                                      ),
                                    ),
                                  )
                                }
                              >
                                <History size={16} />
                              </button>
                              <button
                                className="icon-button"
                                aria-label={"删除练习 " + record.title}
                                disabled={!!busy}
                                onClick={() =>
                                  setConfirm({
                                    title: "删除这份练习？",
                                    text: "原稿、修订历史和关联的独立练习将一并删除，无法恢复。",
                                    action: async () => {
                                      await api(
                                        "/sessions/" + record.id,
                                        "DELETE",
                                      );
                                      if (session?.id === record.id)
                                        resetWork();
                                      if (
                                        activeVariant?.session_id === record.id
                                      )
                                        setActiveVariant(null);
                                      await refresh();
                                    },
                                  })
                                }
                              >
                                <Trash2 size={16} />
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="empty-state compact">
                        <History size={28} />
                        <p>还没有记录。写下第一份推导，就从今天开始。</p>
                      </div>
                    )}
                  </section>
                  <p className="subtle stats-note">{stats?.note}</p>
                </div>
              )}
              {page === "materials" && (
                <div className="materials-page page-enter">
                  <div className="page-heading">
                    <div>
                      <span className="eyebrow">让每一次提示，都有据可查</span>
                      <h1>把概念，放回原来的位置。</h1>
                      <p>先看定义，再核对它成立的条件。</p>
                    </div>
                    <button
                      className="button secondary"
                      disabled={!!busy}
                      onClick={() => docInput.current?.click()}
                    >
                      <Upload size={16} />
                      {busy === "document" ? "正在整理资料…" : "导入课程 PDF"}
                    </button>
                    <input
                      className="sr-only"
                      type="file"
                      accept="application/pdf"
                      ref={docInput}
                      onChange={(e) => {
                        const file = e.target.files?.[0];
                        if (file)
                          void run("document", async () => {
                            const form = new FormData();
                            form.append("file", file);
                            await api("/documents", "POST", form);
                            await refresh();
                            setNotice(
                              "资料已导入，后续提示会检索相关原文页码。",
                            );
                          });
                        e.target.value = "";
                      }}
                    />
                  </div>
                  <div className="knowledge-grid">
                    {knowledge.map((card, i) => (
                      <button
                        className="panel knowledge-card"
                        key={card.id}
                        onClick={() =>
                          setCitation({
                            id: card.id,
                            title: card.title,
                            text: card.body,
                            source: card.source,
                            section: card.section,
                          })
                        }
                      >
                        <div>
                          <span className="topic-number">0{i + 1}</span>
                          <ArrowRight size={17} />
                        </div>
                        <h2>{card.title}</h2>
                        <MathBlock value={card.formula} />
                        <p>{card.body}</p>
                        <span className="source-label">
                          <BookOpen size={13} />
                          {card.source} · {card.section}
                        </span>
                      </button>
                    ))}
                  </div>
                  <section className="panel document-panel">
                    <div className="section-heading">
                      <div>
                        <h2>我的课程资料</h2>
                        <p>
                          提示会引用你导入的真实页码；未导入时使用自编知识卡。
                        </p>
                      </div>
                    </div>
                    {documents.length ? (
                      documents.map((doc) => (
                        <div className="document-row" key={doc.id}>
                          <span className="document-icon">
                            <FileText size={23} />
                          </span>
                          <div>
                            <strong>{doc.name}</strong>
                            <small>
                              {doc.pages} 页 · {fmt(doc.created_at)}
                            </small>
                          </div>
                          <button
                            className="text-button"
                            onClick={() => void openPDF(doc.id)}
                          >
                            查看原文
                          </button>
                          <button
                            className="icon-button"
                            aria-label={"删除资料 " + doc.name}
                            onClick={() =>
                              setConfirm({
                                title: "删除课程资料？",
                                text: "这份 PDF 和它的检索索引会被删除。以前保存的引用文字仍保留在作业记录中。",
                                action: async () => {
                                  await api("/documents/" + doc.id, "DELETE");
                                  await refresh();
                                },
                              })
                            }
                          >
                            <Trash2 size={16} />
                          </button>
                        </div>
                      ))
                    ) : (
                      <div className="empty-state compact">
                        <BookOpen size={28} />
                        <p>还没有导入课程资料。</p>
                        <span className="subtle">
                          支持有文字层、未加密的 PDF，最多 20 MB / 150 页。
                        </span>
                      </div>
                    )}
                  </section>
                </div>
              )}
            </>
          )}
          <footer className="page-footer">
            <span>
              卡点教练 <span className="footer-dot">·</span> 把思路，走通。
            </span>
            <span>线性代数六章 · 学习辅助原型</span>
          </footer>
        </main>
      </div>
      {busy && (
        <div className="activity-pill" role="status">
          <LoaderCircle size={15} className="spin" />
          {busy === "ocr"
            ? "本地识别中，请稍候…"
            : busy === "diagnose"
              ? "正在核对步骤…"
              : "正在处理…"}
        </div>
      )}
      {sourceModal}
      {settings && (
        <Modal title="账号与设置" close={() => setSettings(false)}>
          <div className="settings-section">
            <h3>学习账号</h3>
            {user && !user.guest ? (
              <div className="registered-user">
                <span className="avatar">{user.name.charAt(0)}</span>
                <div>
                  <strong>{user.name}</strong>
                  <small>@{user.username}</small>
                </div>
                <button
                  className="button secondary"
                  disabled={!!busy}
                  onClick={() =>
                    void run("logout", async () => {
                      await api("/auth/logout", "POST", {});
                      setToken("");
                      window.location.reload();
                    })
                  }
                >
                  <LogOut size={15} />
                  退出
                </button>
              </div>
            ) : (
              <>
                <div className="segmented">
                  <button
                    className={authMode === "register" ? "active" : ""}
                    onClick={() => setAuthMode("register")}
                  >
                    注册并保留记录
                  </button>
                  <button
                    className={authMode === "login" ? "active" : ""}
                    onClick={() => setAuthMode("login")}
                  >
                    登录已有账号
                  </button>
                </div>
                <p className="subtle">
                  访客记录保存在当前浏览器身份下。注册后可在其他设备登录查看。
                </p>
                <form className="auth-form" onSubmit={auth}>
                  {authMode === "register" && (
                    <label>
                      怎么称呼你
                      <input
                        name="name"
                        defaultValue={user?.name || ""}
                        maxLength={30}
                        placeholder="你的名字"
                        required
                      />
                    </label>
                  )}
                  <label>
                    用户名
                    <input
                      name="username"
                      pattern="[a-zA-Z0-9_-]{3,32}"
                      autoComplete="username"
                      placeholder="3–32 位字母、数字、下划线"
                      required
                    />
                  </label>
                  <label>
                    密码
                    <input
                      name="password"
                      type="password"
                      minLength={8}
                      maxLength={128}
                      autoComplete={
                        authMode === "register"
                          ? "new-password"
                          : "current-password"
                      }
                      placeholder="至少 8 位"
                      required
                    />
                  </label>
                  <button
                    className="button primary"
                    disabled={!!busy}
                    type="submit"
                  >
                    {authMode === "register" ? "建立我的账号" : "登录学习空间"}
                    <ArrowRight size={16} />
                  </button>
                </form>
              </>
            )}
          </div>
          <div className="settings-section">
            <h3>本地服务</h3>
            <p className="subtle">
              当前网页默认使用同源服务。Android App 填电脑局域网地址，例如
              http://192.168.1.10:8765。改变服务后需要重新登录。
            </p>
            <form onSubmit={saveServer}>
              <label htmlFor="server-url">后端服务地址</label>
              <div className="inline-form">
                <input
                  id="server-url"
                  value={server}
                  onChange={(e) => setServer(e.target.value)}
                  placeholder="留空使用当前网站"
                />
                <button className="button secondary" type="submit">
                  保存
                </button>
              </div>
            </form>
            <div className="provider-list">
              <span>
                文字 OCR{" "}
                <b>
                  {health?.providers.text_ocr_installed ? "已安装" : "未安装"}
                </b>
              </span>
              <span>
                公式 OCR{" "}
                <b>
                  {health?.providers.formula_ocr_installed
                    ? "已安装"
                    : "未安装"}
                </b>
              </span>
              <span>
                本地语义核验{" "}
                <b>
                  {health?.providers.semantic.ready
                    ? "已就绪"
                    : health?.providers.semantic.enabled
                      ? "不可用"
                      : "未启用"}
                </b>
              </span>
            </div>
            <p className="subtle">
              已安装不代表模型已加载。首次识别可能需要下载模型；默认配置使用本地模型服务。
            </p>
          </div>
          {user && (
            <div className="settings-section">
              <h3>你的数据，你做主</h3>
              <p className="subtle">
                原稿、学习记录与课程资料自动保留 30
                天，不用于训练。导出文件包含文字记录；原图可在原稿区保存。
              </p>
              <div className="button-row">
                <button
                  className="button secondary"
                  disabled={!!busy}
                  onClick={() => void exportData()}
                >
                  <Download size={16} />
                  导出学习记录
                </button>
                <button
                  className="button danger"
                  disabled={!!busy}
                  onClick={() =>
                    setConfirm({
                      title: "永久删除账号与全部数据？",
                      text: "所有作业、原图、课程资料和学习记录会被删除，当前登录也会失效。此操作无法恢复。",
                      action: async () => {
                        await api("/account", "DELETE", { account_id: user.id });
                        setToken("");
                        window.location.reload();
                      },
                    })
                  }
                >
                  <Trash2 size={16} />
                  删除全部数据
                </button>
              </div>
            </div>
          )}
          {error && (
            <p className="form-error" role="alert">
              {error}
            </p>
          )}
        </Modal>
      )}
      {appeal && (
        <Modal title="记录一条判断异议" close={() => setAppeal(false)}>
          <p className="subtle">
            写下你认为有问题的步骤与理由，保留给自己或老师核对。目前没有人工审核团队接单。
          </p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const value = String(new FormData(e.currentTarget).get("reason"));
              void run("appeal", async () => {
                if (session) {
                  const response = await api<{ message: string }>(
                    `/sessions/${session.id}/appeal`,
                    "POST",
                    { reason: value },
                  );
                  setNotice(response.message);
                  setAppeal(false);
                }
              });
            }}
          >
            <label htmlFor="appeal-reason">你的理由</label>
            <textarea
              id="appeal-reason"
              name="reason"
              rows={5}
              minLength={5}
              maxLength={1000}
              required
              placeholder="例如：第 2 步的负号被识别成了加号…"
            />
            <button className="button primary" type="submit" disabled={!!busy}>
              保存这条异议
            </button>
          </form>
        </Modal>
      )}
      {inspect && (
        <Modal title="这份思路的修订轨迹" close={() => setInspect(null)} wide>
          <h3>{inspect.title}</h3>
          {[
            ...inspect.revisions,
            {
              steps: inspect.steps,
              diagnosis: inspect.diagnosis,
              at: inspect.updated_at,
            },
          ].map((revision, index) => (
            <div className="revision" key={index}>
              <div>
                <strong>
                  {index === 0 ? "第一次提交" : `第 ${index} 次修订`}
                </strong>
                <span>{fmt(revision.at)}</span>
                <span className={"status-badge " + revision.diagnosis.status}>
                  {LABELS[revision.diagnosis.status]}
                </span>
              </div>
              <ol>
                {revision.steps.map((step, i) => (
                  <li key={i}>
                    <code>{step}</code>
                  </li>
                ))}
              </ol>
            </div>
          ))}
          {inspect.appeals?.length > 0 && (
            <div className="appeal-history">
              <h3>保留的异议</h3>
              {inspect.appeals.map((item, i) => (
                <p key={i}>
                  {fmt(item.at)} · {item.reason}
                </p>
              ))}
            </div>
          )}
        </Modal>
      )}
      {confirm && (
        <Modal title={confirm.title} close={() => setConfirm(null)}>
          <p className="body-copy">{confirm.text}</p>
          <div className="modal-actions">
            <button
              className="button secondary"
              onClick={() => setConfirm(null)}
            >
              取消
            </button>
            <button
              className="button primary"
              disabled={!!busy}
              onClick={() =>
                void run("confirm", async () => {
                  await confirm.action();
                  setConfirm(null);
                })
              }
            >
              确认
            </button>
          </div>
        </Modal>
      )}
    </div>
  );
}
