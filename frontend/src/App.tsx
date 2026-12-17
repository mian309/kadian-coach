import {
  lazy,
  useCallback,
  useMemo,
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
  NotebookPen,
  LibraryBig,
  ScanSearch,
  GraduationCap,
  CalendarDays,
  GitBranch,
} from "lucide-react";
import {
  api,
  APIError,
  backend,
  bundledApp,
  cloudBackend,
  prepareBackend,
  startGuest,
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
  type Hint,
  type Citation,
  type OCRResult,
} from "./api";
import { revisionLocked, variantLocked } from "./review";
import { DraftEdit } from "./draftEdit";
import { MathBlock, Modal, Handwriting, CropImage, type Stroke } from "./components";

import { DraftShelf } from "./DraftShelf";
import { StudyOverview } from "./StudyOverview";
import { VisualStudy, type VisualFocus } from "./VisualStudy";
import { LazyContent } from "./LazyContent";
import { useResource } from "./useResource";
import type { VisualQuestion, ExamLink } from "./study";
import type { ExamAction } from "./exam";
import { CHAPTERS } from "./course";
import { inputCue } from "./guideSteps";
import { choosePhoto, writingCue } from "./writing";
import { preparePhoto } from "./photo";
import { FormulaPreview, OCRControls, ReviewPrompt } from "./OCRControls";
import { recognizeSteps } from "./recognition";
import { AnalyzeOnSubmit, startAnalysis, type PendingAnalysis } from "./StepAnalysis";
import { MethodCheck, LearningEvidence, OfflineCards, FixSymbol, NetworkNotice, type CoachAction } from "./ProcessCoach";
import { preferenceKey } from "./coachTools";
import { MathKeys } from "./MathKeys";
import { TutorDock } from "./TutorDock";
import { ChatSyncProvider } from "./ChatSyncProvider";
import { exerciseTopic } from "./aiChat";

import { StudyDrafts, workKey } from "./studyDrafts";
import { useWorkDraft } from "./useWorkDraft";
import "./study-saving.css";
import "./connection.css";
const AiReview = lazy(() => import("./AiReview"));
const ProblemGuide = lazy(() => import("./ProblemGuide"));
const loadLibrary = () => import("./LearningLibrary");
const ExerciseLibrary = lazy(() => loadLibrary().then(m => ({default:m.ExerciseLibrary})));
const KnowledgeStudio = lazy(() => loadLibrary().then(m => ({default:m.KnowledgeStudio})));
const ReviewDesk = lazy(() => import("./ReviewDesk").then(m => ({default:m.ReviewDesk})));
const ExamCenter = lazy(() => import("./ExamCenter").then(m => ({default:m.ExamCenter})));

type Page = "exam" | "review" | "library" | "learn" | "overview" | "workspace" | "practice" | "history" | "materials";
const NAV = [
  { id: "overview", title: "学习概览", icon: LayoutDashboard },
  { id: "exam", title: "期末复习", icon: CalendarDays },
  { id: "library", title: "练习题库", icon: BookOpen },
  { id: "learn", title: "知识实验室", icon: GraduationCap },
  { id: "workspace", title: "卡点诊断", icon: ScanSearch },
  { id: "practice", title: "独立练习", icon: Target },
  { id: "review", title: "错题复盘", icon: NotebookPen },
  { id: "history", title: "学习记录", icon: History },
  { id: "materials", title: "课程资料", icon: LibraryBig },
] as const;
const LABELS: Record<string, string> = {
  verified: "已核验",
  needs_revision: "待修正",
  uncertain: "待核对",
  in_progress: "继续推导",
  dependent: "受前步影响",
  incorrect: "这里卡住了",
  narration: "过程说明",
};
const fmt = (value: string) =>
  new Date(value).toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
const Avatar = ({ name, url }: { name?: string; url?: string }) => (
  <span className="avatar">
    {url ? <img src={url} alt="" /> : name?.charAt(0) || "同"}
  </span>
);
const Brand = () => (
  <div className="brand">
    <span className="brand-mark">
      <svg width="34" height="34" viewBox="0 0 36 36" fill="none" aria-hidden="true">
        <path d="M3 22 18 30 33 22M3 16 18 24 33 16" stroke="#8cebc6" strokeWidth="3" strokeLinejoin="round"/>
        <path d="m3 10 15-7 15 7-15 8z" fill="white"/>
        <path d="M19 9 32 4m-6-1 6 1-3 6" stroke="#ffca71" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"/>
      </svg>
    </span>
    <div>
      卡点教练
    </div>
  </div>
);

export default function App() {
  const [page, setPage] = useState<Page>("overview");
  const [learnConcept, setLearnConcept] = useState("determinant");
  const [lessonVisit, setLessonVisit] = useState(0);
  const [mathFailed, setMathFailed] = useState(false);
  const variantDrafts = useRef(new Map<string,string>());
  const variantEdit = useRef<DraftEdit<string> | null>(null);
  const ink = useRef<Stroke[]>([]);
  const uploadedInk = useRef<Stroke[]>([]);
  const [lessonReturn, setLessonReturn] = useState<Page | null>(null);
  const [examReturn, setExamReturn] = useState(false);
  const [user, setUser] = useState<User | null>(null);
  const [avatarUrl, setAvatarUrl] = useState("");
  const drafts = useMemo(()=>new StudyDrafts(user?.id ?? "", backend() || document.querySelector<HTMLMetaElement>('meta[name="coach-api-base"]')?.content || location.origin), [user?.id]);
  useEffect(()=>{drafts.clean();},[drafts]);
  const [health, setHealth] = useState<Health | null>(null);
  const [exercises, setExercises] = useState<Exercise[]>([]);
  const [visualFocus, setVisualFocus] = useState<VisualFocus | null>(null);
  const drillReport = useRef<string | undefined>(undefined);
  const returnToExam = useRef<ExamLink | undefined>(undefined);
  const [examLink, setExamLink] = useState<ExamLink>({tab:"today"});
  const [records, setRecords] = useState<Session[]>([]);
  const [variants, setVariants] = useState<Variant[]>([]);
  const [documents, setDocuments] = useState<Document[]>([]);
  const [stats, setStats] = useState<Progress | null>(null);
  const [ready, setReady] = useState(false);
  const needsServer = bundledApp && !backend();
  const [startupFailure, setStartupFailure] = useState<"unavailable" | "expired" | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState("");
  const [sidebar, setSidebar] = useState(false);
  const [settings, setSettings] = useState(false);
  const [authMode, setAuthMode] = useState<"register" | "login">("register");
  const [server, setServer] = useState(backend());
  const [selected, setSelected] = useState("det-01");
  const [session, setSession] = useState<Session | null>(null);
  const [guideVisit, setGuideVisit] = useState(0);
  const [analysis, setAnalysis] = useState<PendingAnalysis>();
  const [steps, setSteps] = useState(["", ""]);
  const [dirty, setDirty] = useState(false);
  const [inputMode, setInputMode] = useState<
    "text" | "photo" | "handwriting" | "sample"
  >("text");
  const [uploadId, setUploadId] = useState<string | null>(null);
  const [image, setImage] = useState("");
  const [crop, setCrop] = useState<number[] | null>(null);
  const [ocrMode, setOCRMode] = useState<"text" | "formula">("text");
  const [ocr, setOCR] = useState<(OCRResult & {mode: "text" | "formula"}) | null>(null);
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
    // Only synchronous navigation can interrupt a pending diagnosis or OCR job.
    localSwitch?: boolean;
    title: string;
    text: string;
    action: () => Promise<void>;
  } | null>(null);
  const init = useRef(false);
  const workVersion = useRef(0);
  type GuideOpener = (which?: 'method' | 'result') => void;
  const showGuide = useRef<GuideOpener>(null);
  const stepFields = useRef<(HTMLTextAreaElement | null)[]>([]);
  const activeStep = useRef(0);
  const writingIndex = () => Math.min(activeStep.current, steps.length - 1);
  const focusStep = (index: number) => requestAnimationFrame(() => {
    const box = stepFields.current[index];
    box?.focus({preventScroll: true});
    box?.scrollIntoView({block: 'nearest'});
  });
  const pendingGuide = useRef<number | null>(null);
  // The guide is a lazy chunk. A frame after navigation can still be too early on a cold load.
  const guideReady = useCallback((open: GuideOpener | null) => {
    showGuide.current = open;
    if (open && pendingGuide.current === workVersion.current) {
      pendingGuide.current = null;
      open();
    }
  }, []);
  const navigationVersion = useRef(0);
  const photoInput = useRef<HTMLInputElement>(null);
  const avatarInput = useRef<HTMLInputElement>(null);
  const docInput = useRef<HTMLInputElement>(null);
  const atRevisionLimit = !!session && revisionLocked(session);
  const exercise = exercises.find((e) => e.id === selected);
  const scratch = useWorkDraft(drafts, selected, session, steps, dirty, inputMode !== "sample" && !uploadId);
  const [variantSaved, setVariantSaved] = useState("");
  // Preserve verdicts on an unchanged prefix only. Later lines can depend on a changed row.
  const changedAt = session && dirty ? steps.findIndex((step, i) => session.steps[i] !== step) : -1;

  const needsKnowledge = page === "library" || page === "learn" || page === "materials";
  const course = useResource<Knowledge[]>("/knowledge", ready && (needsKnowledge || !!citation?.id));
  const knowledge = course.data ?? [];
  const visual = useResource<VisualQuestion[]>("/visual-study", ready);
  const questions = visual.data ?? [];
  useEffect(() => {
    const onMathError = () => setMathFailed(true);
    window.addEventListener("coach-math-error", onMathError);
    return () => window.removeEventListener("coach-math-error", onMathError);
  }, []);
  useEffect(() => {
    if (!sidebar) return;
    const viewport = window.matchMedia("(max-width: 760px)");
    const onResize = () => { if (!viewport.matches) setSidebar(false); };
    viewport.addEventListener("change", onResize);
    document.querySelector<HTMLButtonElement>(".sidebar .nav-item.active")?.focus();
    const escape = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !document.querySelector("dialog[open]")) {
        setSidebar(false);

      }
    };
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("keydown", escape);
      viewport.removeEventListener("change", onResize);
      if (viewport.matches) document.querySelector<HTMLButtonElement>(".mobile-menu")?.focus({preventScroll:true});
    };
  }, [sidebar]);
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
    drafts.clean(true);
    setAnalysis(undefined);
    setSession(null); setImage(""); setUser(null); setReady(false);
    setConfirm(null); setSettings(false); setCitation(null); setInspect(null);
    window.location.reload();
  }), [drafts]);
  useEffect(() => {
    if (init.current || needsServer) return;
    init.current = true;
    void (async () => {
      try {
        if (!token()) await startGuest();
        const [me, status, problems] = await Promise.all([
          api<User>("/me"),
          api<Health>("/health"),
          api<Exercise[]>("/exercises"),
          refresh(),
        ]);
        setUser(me);
        setHealth(status);
        setExercises(problems);
        setReady(true);
      } catch (e) {
        const expired = !!token() && e instanceof APIError && e.status === 401;
        setStartupFailure(expired ? "expired" : "unavailable");
        setError(e instanceof Error ? e.message : "加载失败");
        if (expired) {
          setAuthMode("login");
          setSettings(true);
        }
      }
    })();
  }, [refresh, needsServer]);
  useEffect(
    () => () => {
      if (image) URL.revokeObjectURL(image);
    },
    [image],
  );
  useEffect(() => {
    if (!user?.has_avatar) {
      setAvatarUrl("");
      return;
    }
    let cancelled = false;
    let created = "";
    void privateFile("/me/avatar")
      .then((url) => {
        created = url;
        if (cancelled) {
          URL.revokeObjectURL(url);
          return;
        }
        setAvatarUrl(url);
      })
      .catch(() => {
        if (!cancelled) setAvatarUrl("");
      });
    return () => {
      cancelled = true;
      if (created) URL.revokeObjectURL(created);
    };
  }, [user?.id, user?.has_avatar, user?.avatar_version]);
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
  const navigate = (next: Page, link: ExamLink = {tab:"today"}) => {
    if (next !== "workspace") pendingGuide.current = null;
    if (next !== "learn" && !(page === "learn" && next === "library")) drillReport.current = undefined;
    if (next === "exam") {
      setExamLink(link);
      returnToExam.current = undefined;
    }
    if ((next === "library" || next === "learn") && !course.data) void loadLibrary().catch(() => {});
    if (next === "learn" && page === "learn") setLessonReturn(null);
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
  const resetWork = (id = selected, restore = true) => {
    workVersion.current += 1;
    setAnalysis(undefined);
    setGuideVisit(n => n + 1);
    setSelected(id);
    ink.current = [];
    uploadedInk.current = [];
    setSession(null);
    const saved = restore ? scratch.restore(id) : undefined;
    if (!restore) scratch.clear();
    activeStep.current = 0;
    setSteps(saved?.steps ?? ["", ""]);
    setDirty(!!saved?.steps.some(s=>s.trim()));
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
  const protectDraft = (action: () => void | Promise<void>, localSwitch = false) => {
    if (!dirty && !ink.current.length && (!uploadId || session) && !scratch.unsafe) { void action(); return; }
    setConfirm({ localSwitch, title: "切换练习？", text: ink.current.length
      ? "切换练习将清空未上传的手写笔迹。需要保留时请先取消，回到手写面板保存。"
      : scratch.started && scratch.status && !scratch.unsafe ? "未核验的推导已保存在本机。回到这道题可以继续。" : "切换后未核验的内容可能丢失。取消后可从卡点诊断继续。",
      action: async () => { await action(); } });
  };
  const start = (id = "det-01", planned = false) => protectDraft(() => {
    setExamReturn(planned);
    resetWork(id);
    navigate("workspace");
  }, true);
  const updateStep = (index: number, text: string) => {
    if (ocr?.review) setOCR(null);
    if (uploadId) setConfirmed(false);
    setSteps((old) => old.map((s, i) => (i === index ? text : s)));
    setDirty(true);
  };
  const appendStep = () => {
    if (busy || atRevisionLimit || steps.length >= 30) return;
    setSteps(old => [...old, ""]);
    setDirty(true);
    focusStep(steps.length);
  };
  const diagnose = (textOnlyConfirmed = false, withAnalysis = false): Promise<void> =>
    run("diagnose", async () => {
      const version = workVersion.current;
      const nonempty = steps.map((s) => s.trim()).filter(Boolean);
      if (!nonempty.length)
        throw new Error("先写下你的推导，每一行填写一个步骤。");
      if (!uploadId && ink.current.length && !textOnlyConfirmed) {
        setConfirm({
          title: "仅核验文字步骤？",
          text: "本题还有未识别的手写笔迹。确认后仅提交文字，核验成功后会清除笔迹。取消后可回到手写区保存并识别。",
          localSwitch: true,
          action: () => diagnose(true, withAnalysis),
        });
        return;
      }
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
              input_mode: uploadId || inputMode === "sample" ? inputMode : "text",
              upload_id: uploadId,
              ocr_confirmed: confirmed,
            },
      );
      if (version !== workVersion.current) return;
      scratch.clear();
      if (!session && !uploadId && inputMode !== "sample") {
        ink.current = [];
        setInputMode("text");
      }
      setAnalysis(withAnalysis ? startAnalysis(result.id, result.revision_count) : undefined);
      setSession(result);
      setSteps(result.steps);
      setDirty(false);
      const firstIssue = result.diagnosis.first_issue;
      requestAnimationFrame(() => {
        if (version !== workVersion.current) return;
        if (withAnalysis) return;
        if (firstIssue === null) {
          document.querySelector(".method-check")?.scrollIntoView({block:"center", behavior:"instant"});
          return;
        }
        const verdict = document.querySelectorAll<HTMLElement>(".answer-sheet .step-verdict")[firstIssue];
        if (!verdict) return;
        const bounds = verdict.getBoundingClientRect();
        if (bounds.top < 75 || bounds.bottom > window.innerHeight - 84) {
          verdict.scrollIntoView({block:"center", behavior:"instant"});
        }
      });
      await refresh();
    });
  async function respond(action:CoachAction) {
    let saved=false;
    await run("coach", async ()=>{
      if (!session?.diagnosis.coach || dirty) return;
      const version=workVersion.current;
      const updated=await api<Session>('/sessions/'+session.id+'/coach',"POST",{
        revision:session.revision_count,version:session.diagnosis.coach.version,...action,
      });
      if (workVersion.current !== version) return;
      setSession(updated);
      saved=true;
      await refresh();
    });
    return saved;
  }
  async function readCrop(){
    let value:string|undefined;
    await run("crop",async()=>{
      if(!uploadId||!crop) throw new Error('请先在原稿上框选要重读的小区域。');
      const version=workVersion.current;
      const read=await recognizeSteps(uploadId,ocrMode,crop,()=>version===workVersion.current);
      if(!read || version!==workVersion.current)return;
      if(read.review || read.steps.length!==1 || !read.steps[0].trim()){
        throw new Error('这块区域没有得到唯一的清晰结果，请对照原稿手动修改。');
      }
      value=read.steps[0];
      setNotice('已读出局部候选。核对预览后点「确认替换」，其他步骤保持不变。');
    });
    return value;
  }
  const readHint = (level: number) =>
    run("hint", async () => {
      if (!session) return;
      const version = workVersion.current;
      const hint = await api<Hint>(`/sessions/${session.id}/hints`, "POST", {
        level, expected_revision: session.revision_count,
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
    variantEdit.current = new DraftEdit<string>(drafts, "independent:" + value.id);
    const raw = variantEdit.current.open();
    const saved = typeof raw === "string" ? raw : undefined;
    const fallback = variantDrafts.current.get(value.id);
    setAnswer(value.completed ? "" : saved ?? fallback ?? "");
    setVariantSaved(value.completed ? "" : saved ? "已恢复本机草稿" : fallback ? "草稿未保存，请勿离开" : "");
    setAnswerResult(null);
    navigate("practice");
  };
  const homeAction = (action: ExamAction, planned: boolean) => {
    returnToExam.current = undefined;
    if (planned) examAction(action);
    else if (action.kind === "exercise") start(action.id);
    else if (action.kind === "session") loadSession(action.id);
    else {
      const variant = variants.find(v => v.id === action.id);
      if (variant) { setExamReturn(false); openVariant(variant); }
    }
  };
  const examAction = (action: ExamAction) => {
    if (action.kind === "exercise") start(action.id, true);
    else if (action.kind === "session") loadSession(action.id, true, action.focusIssue);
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
        const navigation = navigationVersion.current;
        const variant = await api<Variant>(`/sessions/${session.id}/variant`, "POST", {});
        if (version !== workVersion.current) return;
        if (navigation === navigationVersion.current) openVariant(variant);
        await refresh();
      }
    });
  const submitAnswer = (event: FormEvent) => {
    event.preventDefault();
    void run("answer", async () => {
      if (!activeVariant || activeVariant.completed || variantLocked(activeVariant)) return;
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
      variantDrafts.current.delete(activeVariant.id);
      if (variantEdit.current?.matches(drafts, "independent:" + activeVariant.id)) variantEdit.current.save(undefined);
      setVariantSaved("");
      setAnswerResult(result);
      setActiveVariant({ ...activeVariant, ...result });
      await refresh();
    });
  };
  const loadSession = (id: string, planned = false, focusIssue = false) => {
    if (session?.id === id && dirty) {
      setExamReturn(planned);
      navigate("workspace");
      return;
    }
    if (busy) {
      setNotice("正在处理上一项任务，完成后可以打开学习记录。");
      return;
    }
    protectDraft(() => run("load", async () => {
      const version = workVersion.current;
      const navigation = navigationVersion.current;
      const value = await api<Session>("/sessions/" + id);
      if (version !== workVersion.current || navigation !== navigationVersion.current) return;
      resetWork(value.exercise_id);
      const loadedVersion = workVersion.current;
      setSession(value);
      const saved = !revisionLocked(value) && value.input_mode === "text" && !value.upload_id ? scratch.restore(value.exercise_id, value) : undefined;
      if (value.upload_id || value.input_mode !== "text") scratch.setForm({first:'',entries:{},choice:null,width:0,panel:null});
      setSteps(saved?.steps ?? value.steps);
      setDirty(!!saved && JSON.stringify(saved.steps) !== JSON.stringify(value.steps));
      setInputMode(value.input_mode as typeof inputMode);
      setUploadId(value.upload_id);
      setConfirmed(true);
      if (value.upload_id) {
        const source = await privateFile(`/uploads/${value.upload_id}/image`);
        if (loadedVersion !== workVersion.current || navigation !== navigationVersion.current) { URL.revokeObjectURL(source); return; }
        setImage(source);
      }
      setExamReturn(planned);
      pendingGuide.current = focusIssue && !saved && value.diagnosis.first_issue !== null ? loadedVersion : null;
      navigate("workspace");
    }));
  };
  const recognize = async (
    id: string,
    mode = ocrMode,
    region: number[] | null = crop,
    version = workVersion.current,
  ) => {
    const result = await recognizeSteps(id, mode, region, () => version === workVersion.current);
    if (!result || version !== workVersion.current) return;
    setOCR({...result, mode});
    setConfirmed(false);
    if (result.steps.length) {
      setSteps(result.steps.slice(0, 30));
      setDirty(true);
    } else if (result.review) {
      // A review never replaces a typed step. Clear only an untouched old OCR result.
      if (!hasOwnSteps) setSteps(["", ""]);
      else setNotice("新选区需要核对，已保留你修改过的步骤。");
    } else {
      setNotice("没有读到清晰内容。请框选完整的步骤或公式重试，也可以对照原稿手动输入。");
    }
  };
  const hasOwnSteps = steps.some(s => s.trim()) &&
    (!uploadId || JSON.stringify(steps) !== JSON.stringify(ocr?.steps.slice(0,30)));
  const reread = () => {
    const read = () => run("ocr", async () => {
      if (uploadId) await recognize(uploadId);
    });
    if (hasOwnSteps) {
      setConfirm({ title: "替换手动修改的步骤？", localSwitch:true,
        text:"重新识别会用识别结果替换下方步骤。取消后可继续修改现有步骤。", action:read });
    } else void read();
  };
  const uploadPhoto = (file: File, mode: "photo" | "handwriting", replace = false):Promise<void> =>
    run("ocr", async () => {
      const version = workVersion.current;
      if (!replace && (hasOwnSteps || scratch.started || (mode === "photo" && ink.current.length))) {
        setConfirm({title:"用图片识别结果替换当前内容？", localSwitch:true,
          text:"上传成功后会清空编辑区的文字和未识别笔迹，再填入新图片的识别结果。取消可继续原来的推导。",
          action:() => uploadPhoto(file,mode,true)});
        return;
      }
      const original = mode === "photo" ? await preparePhoto(file) : file;
      if (version !== workVersion.current) return;
      const form = new FormData();
      form.append("file", original);
      const uploaded = await api<{ id: string }>("/uploads", "POST", form);
      if (version !== workVersion.current) return;
      setSession(null);
      scratch.setForm({first:'',entries:{},choice:null,width:0,panel:null});
      // Never pair a new original with stale steps if recognition fails or returns no lines.
      setSteps(["", ""]);
      uploadedInk.current = mode === "handwriting" ? ink.current : [];
      ink.current = [];
      setUploadId(uploaded.id);
      setImage(URL.createObjectURL(original));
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
        if (!token()) await startGuest();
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
        drafts.clean(true);
        setToken(result.token);
        window.location.reload();
      }
    });
  };
  const uploadAvatar = (file: File) =>
    run("avatar", async () => {
      if (file.size > 5 * 1024 * 1024) throw new Error("头像图片不能超过 5 MB。");
      if (!file.type.startsWith("image/")) throw new Error("请选择图片文件。");
      const form = new FormData();
      form.append("file", file);
      const updated = await api<User>("/me/avatar", "POST", form);
      setUser(updated);
      setNotice("头像已更新。");
    });
  const removeAvatar = () =>
    run("avatar", async () => {
      const updated = await api<User>("/me/avatar", "DELETE");
      setUser(updated);
      setNotice("头像已移除。");
    });
  const saveServer = (event: FormEvent) => {
    event.preventDefault();
    void run("server", async () => {
      const candidate = await prepareBackend(server);
      if (!candidate) {
        if (!ready) window.location.reload();
        else setNotice("已在使用这个服务。");
        return;
      }
      const apply = async () => {
        candidate.apply();
        drafts.clean(true);
        window.location.reload();
      };
      if (token()) {
        setConfirm({
          title: "切换学习服务？",
          text: "将连接到 " + candidate.address + "。切换后需重新登录，并清除本机草稿和 AI 对话。访客请先注册以保留当前学习记录。",
          action: apply,
        });
      } else await apply();
    });
  };
  const fillCloud = bundledApp && (
    <button type="button" className="text-button" disabled={!!busy} onClick={() => setServer(cloudBackend)}>
      填入云端地址
    </button>
  );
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
    <ChatSyncProvider prefix={drafts.chatPrefix} owner={ready && user?.username ? user.id : undefined}>
    <div className={ready ? "app-shell" : "app-shell is-connecting"}>
      <a inert={sidebar} className="skip-content" href="#learning-content">跳到学习内容</a>
      {sidebar && (
        <button
          className="nav-scrim"
          aria-label="收起导航"
          onClick={() => setSidebar(false)}
        />
      )}
      <aside className={"sidebar " + (sidebar ? "is-open" : "")}>
        <Brand />
        <div className="space-label">学习空间</div>
        <nav aria-label="主导航">
          {NAV.map((item) => (
            <button
              key={item.id}
              className={"nav-item " + (page === item.id ? "active" : "")}
              aria-current={page === item.id ? "page" : undefined}
              onClick={() => {
                if (item.id === "learn") setLessonReturn(null);
                if (item.id === "workspace" && page !== "workspace" && !session && !dirty && !scratch.started &&
                    !uploadId && inputMode === "text" && !steps.some(Boolean) && drafts.read(workKey(selected))) {
                  resetWork(selected);
                }
                navigate(item.id);
              }}
            >
              <item.icon size={19} />
              <span>{item.title}</span>
              {item.id === "practice" && !!stats?.due_count && (
                <b>{stats.due_count}</b>
              )}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <button className="nav-item" onClick={() => {setSidebar(false); setSettings(true);}}>
            <Settings size={18} />
            <span>账号与设置</span>
          </button>
          <button
            type="button"
            className="account-chip account-chip-button"
            aria-label="打开账号与设置"
            onClick={() => { setSidebar(false); setSettings(true); }}
          >
            <Avatar name={user?.name} url={avatarUrl} />
            <span className="account-chip-text">
              <strong>{user?.name || "同学"}</strong>
              <small>
                {user?.guest ? "访客空间 · 可注册保存登录" : "专属学习空间"}
              </small>
            </span>
          </button>
        </div>
      </aside>
      <nav inert={sidebar} className="mobile-rail" aria-label="手机快捷导航">{([{id:"overview",label:"首页",icon:LayoutDashboard},{id:"library",label:"题库",icon:BookOpen},{id:"learn",label:"知识",icon:GraduationCap},{id:"review",label:"复盘",icon:Focus},{id:"history",label:"记录",icon:History}] as const).map(item=><button key={item.id} aria-label={"手机导航："+item.label} aria-current={page===item.id?"page":undefined} onClick={()=>{if (item.id === "learn") setLessonReturn(null); navigate(item.id);}}><item.icon size={21}/><span>{item.label}</span></button>)}</nav>
      <div inert={sidebar} className="main-shell">
        <header className="topbar">
          <div className={"breadcrumb" + (page === "overview" ? " home-crumb" : "")}>
            <button
              className="mobile-menu icon-button"
              aria-label="展开导航"
              aria-expanded={sidebar}
              onClick={() => setSidebar(true)}
            >
              <Menu size={21} />
            </button>
            {page === "overview" && <div className="phone-brand"><Brand/></div>}
            <span>线性代数</span>
            <ChevronRight size={14} />
            <strong>{NAV.find((item) => item.id === page)?.title}</strong>
          </div>
          <div className="topbar-right">
            <span className="study-date"><CalendarDays size={16}/>
              {new Date().toLocaleDateString("zh-CN",{month:"long", day:"numeric",weekday:"long",timeZone:"Asia/Shanghai"})}
            </span>
            <button
              className="icon-button help-button"
              aria-label="使用说明"
              onClick={() =>
                setCitation({
                  id: "",
                  title: "怎样使用卡点教练",
                  source: "使用说明",
                  section: "线性代数",
                  text: "在首页切换图形、预测答案，读完反馈后可以自己写推导。图解不计入独立练习或摸底成绩。选择一道题，用文字、图片或手写记录步骤。图片识别后要先对照原稿修改；诊断只指出当前可验证的首个问题。你可以逐层查看提示，修改后重新核验，最后做一道独立变式。无法核验的写法会标为待核对。系统不会替你完成整道题。",
                })
              }
            >
              <CircleHelp size={20} />
            </button>
          </div>
        </header>
        <main id="learning-content" tabIndex={-1}>
          {mathFailed && <div className="message error" role="alert">
            公式组件未能加载，已显示公式原文。请先保存输入，恢复联网后再刷新页面。
            <button className="text-button" onClick={()=>window.location.reload()}>刷新页面</button>
          </div>}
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
              <div className="connection-heading">
                <Brand />
                <svg width="85" height="62" viewBox="0 0 85 62" aria-hidden="true">
                  <path stroke="#c2dcd6" fill="none" d="M0 49h85M15 62V0M0 16h85M0 33h85M32 62V0M49 62V0M66 62V0"/>
                  <path stroke="#168373" fill="#d4f0e6" fillOpacity=".7" strokeWidth="1.5" d="M15 49l43 -7 14 -33 -43 7z"/>
                  <path stroke="#0a665b" fill="none" strokeWidth="2.4" d="M15 49l43 -7m-7 -3 7 3 -5 5M15 49l14 -33m-6 4 6 -4 1 7"/>
                  <circle cx="15" cy="49" r="3" fill="#0a665b"/>
                </svg>
              </div>
              <OfflineCards/>
              {startupFailure || needsServer ? (
                <>
                  <h1>连接你的学习空间</h1>
                  <p>
                    {bundledApp
                      ? "填入云端地址后点「连接服务」，无需启动电脑。也可以在同一 Wi-Fi 下填写电脑启动脚本显示的地址。"
                      : "使用当前网站时请留空。如需连接自己的电脑，请先启动项目并填写服务地址。"}
                  </p>
                  <form onSubmit={saveServer}>
                    <div className="connection-label">
                      <label htmlFor="initial-server">服务地址</label>
                      {fillCloud}
                    </div>
                    <input
                      id="initial-server"
                      placeholder={bundledApp ? "http://192.168.1.10:8765" : "留空使用当前网站"}
                      disabled={!!busy}
                      value={server}
                      onChange={(e) => setServer(e.target.value)}
                    />
                    <button className="button primary" type="submit" disabled={!!busy}>
                      {busy==="server" ? "正在检查连接…" : "连接服务"}
                    </button>
                  </form>
                  {!needsServer && <div className="connection-retry">
                  <button
                    className="text-button" disabled={!!busy}
                    onClick={() => window.location.reload()}
                  >
                    重新连接
                  </button>
                  <button
                    className="text-button" disabled={!!busy}
                    onClick={() => {
                      setAuthMode("login");
                      setSettings(true);
                    }}
                  >
                    登录已有账号
                  </button>
                  </div>}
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
              <NetworkNotice/>
              {examReturn && (page === "workspace" || page === "practice") && <div className="exam-return-bar"><span><CalendarDays size={16} />正在执行复习任务</span><button className="text-button" onClick={() => { setExamReturn(false); navigate("exam", returnToExam.current); }}>返回复习安排 <ArrowRight size={15} /></button></div>}
              {needsKnowledge && !course.data && <div className="module-status" role="status">
                {course.error ? <>讲义暂时无法加载。<button className="text-button" onClick={course.reload}>重试加载讲义</button></> : "正在读取课程…"}
              </div>}
              <LazyContent key={page}>
              {page === "exam" && <ExamCenter key={user?.id} drafts={drafts} guest={!!user?.guest} initial={examLink}
                onAction={(action, origin) => {
                  returnToExam.current = origin;
                  if (origin?.fromWork === action && ((action.kind === 'session' && session?.id === action.id)
                    || (action.kind === 'exercise' && !session && selected === action.id))) {
                    setExamReturn(false); navigate('workspace');
                  } else examAction(action);
                }}
                onLearn={(id, origin) => { returnToExam.current = origin; openLesson(id); }} />}
              {page === "review" && <ReviewDesk onLearn={openLesson} records={records} exercises={exercises} onSession={id=>void loadSession(id)} onStart={start} onInspect={id=>void run("inspect", async()=>setInspect(await api<Session>("/sessions/"+id)))}/>}
              {page === "library" && course.data && <ExerciseLibrary key={user?.id} exercises={exercises} knowledge={knowledge} records={records} onStart={start}
                drafts={drafts} report={drillReport.current} remember={id=>{drillReport.current=id;}}
                onLearn={openLesson} onMock={()=>navigate("exam",{tab:"mock"})}/>}
              {page === "learn" && course.data && <KnowledgeStudio key={learnConcept+lessonVisit}
                visualTopics={questions.map(q => q.concept_id)}
                onVisual={id => {
                  const selected = questions.find(q=>q.concept_id===id && !q.result?.is_correct) ?? questions.find(q=>q.concept_id===id);
                  if (selected) setVisualFocus({id:selected.id,filter:selected.chapter_id});
                }}
                onReturn={lessonReturn ? () => navigate(lessonReturn, lessonReturn==='exam' ? returnToExam.current : undefined) : undefined} returnLabel={!lessonReturn ? undefined : lessonReturn === "workspace" ? "继续当前推导" : lessonReturn === "exam" ? "返回期末复习" : lessonReturn === "overview" ? "返回学习概览" : "返回复盘"} initialConcept={learnConcept} knowledge={knowledge} exercises={exercises} records={records}
                onStart={id=>start(id, lessonReturn==="exam" && !!returnToExam.current)}/>}
              </LazyContent>
              {page === "overview" && stats && <DraftShelf drafts={drafts} exercises={exercises}
                records={records} variants={variants} onWork={item=>{
                  if (item.session) loadSession(item.session);
                  else if (selected===item.exercise && scratch.started && !session) {
                    setExamReturn(false);
                    navigate("workspace");
                  } else start(item.exercise);
                }} onVariant={item=>{setExamReturn(false); openVariant(item);}}/>}
              {page === "overview" && stats && <StudyOverview key={user?.id} preference={preferenceKey(user?.id??"",backend()||location.origin+location.pathname)} name={user?.name || "同学"}
                questions={questions} issue={visual.error} reload={visual.reload}
                records={records} exercises={exercises} variants={variants} stats={stats}
                onOpen={setVisualFocus} onStart={start}
                onPage={next=>{setLessonReturn(null);navigate(next);}} onLearn={openLesson}
                onExam={link=>navigate("exam",link)} onAction={homeAction}/>}
              {visualFocus && visual.data && <VisualStudy questions={questions} focus={visualFocus}
                close={()=>setVisualFocus(null)} reload={visual.reload}
                onResult={(id,result)=>visual.setData(old=>old?.map(q=>q.id===id ? {...q,result} : q))}
                onPractice={start}
                onLearn={id=>{
                  if(page==="learn") {setLearnConcept(id); setLessonVisit(n=>n+1); if(!lessonReturn) setLessonReturn("overview");}
                  else openLesson(id);
                }}/>}
              {page === "workspace" && exercise && (
                <div className="workspace page-enter">
                  <div className="page-heading compact-heading">
                    <div>
                      <h1>分步练习</h1>
                    </div>
                    <button
                      className="button secondary"
                      disabled={!!busy}
                      onClick={() => {
                        if (session || uploadId || ink.current.length || steps.some(Boolean) || scratch.started)
                          setConfirm({
                            title: "开始新的练习",
                            text: "已诊断的步骤会保留在学习记录里。尚未提交的草稿会被清空。",
                            action: async () => resetWork(selected, false),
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
                        onChange={(e) => {const id=e.target.value; protectDraft(()=>resetWork(id));}}
                      >
                        {CHAPTERS.map(chapter => <optgroup key={chapter.id} label={chapter.title}>{exercises.filter(e => e.chapter_id === chapter.id).map(e => <option value={e.id} key={e.id}>{e.title}</option>)}</optgroup>)}
                      </select>
                      <p>{exercise.prompt}</p>
                    </div>
                    <MathBlock value={exercise.latex} />
                    <span className="difficulty">{exercise.difficulty}</span>
                  </section>
                  {scratch.conflict && <div className="study-save has-error" role="alert">
                    <span>其他页面已更改或清空草稿。核验只提交本页内容，刷新可读取本机最新草稿。</span>
                    <button type="button" className="text-button" disabled={!!busy} onClick={() => setConfirm({
                      title:"用本页内容更新本机草稿？", text:"将覆盖其他页面刚才保存的内容。取消会保留本页输入，暂不写入本机。",
                      localSwitch:true, action:async()=>scratch.replace(),
                    })}>保留本页草稿</button>
                  </div>}
                  <div className="workspace-grid">
                    <section className="panel original-panel steps-panel answer-sheet" aria-label="作答区">
                      <div className="section-heading">
                        <h2>你的作答</h2>
                        <span className="writing-state" role="status">
                          {inputMode === "sample" ? "教学示例" : uploadId ? "已上传原稿" :
                            scratch.started ? scratch.status : session ? "已提交" : "每行写一步"}
                        </span>
                      </div>
                      <div className="segmented" role="group" aria-label="作答方式">
                        {[
                          { id: "text", icon: Keyboard, label: "文字" },
                          { id: "photo", icon: Camera, label: "拍照" },
                          { id: "handwriting", icon: PenLine, label: "手写" },
                        ].map((tab) => (
                          <button
                            key={tab.id}
                            type="button"
                            aria-pressed={inputMode === tab.id || (inputMode === "sample" && tab.id === "text")}
                            className={
                              inputMode === tab.id ||
                              (inputMode === "sample" && tab.id === "text")
                                ? "active"
                                : ""
                            }
                            disabled={!!busy || !!session}
                            onClick={() => {
                              if (uploadId && tab.id !== inputMode) {
                                setConfirm({title:"切换原稿？", localSwitch:true,
                                  text:"当前图片和识别步骤将从编辑区移除。之前保存在本机的文字草稿会恢复。",
                                  action:async()=>{ resetWork(); setInputMode(tab.id as typeof inputMode); }});
                              } else if (inputMode !== "sample") setInputMode(tab.id as typeof inputMode);
                              else if (tab.id !== "text") {
                                setConfirm({ title:"退出教学示例？", localSwitch:true,
                                  text:"切换输入方式将清空教学错例和对它的修改。取消可继续检查示例。",
                                  action:async () => { resetWork(); setInputMode(tab.id as typeof inputMode); } });
                              }
                            }}
                          >
                            <tab.icon size={15} />
                            {tab.label}
                          </button>
                        ))}
                      </div>
                      {!session && (image || inputMode === "photo" || inputMode === "handwriting") && (
                        <OCRControls mode={ocrMode} onChange={mode => { setOCRMode(mode); if (ocr?.review) setOCR(null); }} busy={!!busy} picture={!!image}
                          enabled={health?.providers.formula_ocr_installed} />
                      )}
                      {image ? (
                        <div className="image-input">
                          <CropImage key={image} src={image} crop={crop} busy={!!busy} onChange={region => { setCrop(region); if (ocr?.review) setOCR(null); }} />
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
                          <button
                            className="button secondary full"
                            disabled={!!busy || !!session}
                            onClick={reread}
                          >
                            <ScanLine size={16} />
                            {busy === "ocr" ? "正在识别…" : "重新识别选区"}
                          </button>
                          {!session && (
                            <div className="picture-actions">
                              {inputMode === "handwriting" && uploadedInk.current.length > 0 ? (
                                <button type="button" className="text-button" disabled={!!busy}
                                  onClick={() => {
                                    const restore = async () => {
                                      ink.current = uploadedInk.current;
                                      uploadedInk.current = [];
                                      setImage(""); setUploadId(null); setOCR(null); setCrop(null);
                                      setConfirmed(false); setSteps(["", ""]); setDirty(true);
                                    };
                                    if (hasOwnSteps) setConfirm({title:"回到手写板？", localSwitch:true,
                                      text:"笔迹会保留，手动改过的识别步骤会移除。", action:restore});
                                    else void restore();
                                  }}>继续手写</button>
                              ) : <button type="button" className="text-button" disabled={!!busy}
                                onClick={() => choosePhoto(photoInput.current, true)}>重新拍照</button>}
                              <button type="button" className="text-button" disabled={!!busy}
                                onClick={() => choosePhoto(photoInput.current, false)}>更换原稿</button>
                            </div>
                          )}
                        </div>
                      ) : inputMode === "handwriting" ? (
                        <Handwriting
                          strokes={ink} busy={!!busy}
                          onSave={(file) =>
                            void uploadPhoto(file, "handwriting")
                          }
                        />
                      ) : inputMode === "photo" ? (
                        <div className="picture-prompt">
                          <strong>拍下纸上的解题步骤</strong>
                          <p>每行一步，拍清负号、分数线和矩阵边界。</p>
                          <div className="picture-actions">
                            <button className="button primary" disabled={!!busy}
                              onClick={() => choosePhoto(photoInput.current, true)}>
                              <Camera size={18} /> 打开相机
                            </button>
                            <button className="button secondary" disabled={!!busy}
                              onClick={() => choosePhoto(photoInput.current, false)}>
                              <Upload size={17} /> 从相册选
                            </button>
                          </div>
                          <small>支持 JPEG、PNG、WebP。大图会在本机缩小后上传。</small>
                        </div>
                      ) : null}
                      <input
                        ref={photoInput}
                        type="file"
                        className="sr-only"
                        accept="image/png,image/jpeg,image/webp"
                        onChange={(e) => {
                          if (e.target.files?.[0])
                            void uploadPhoto(e.target.files[0], "photo");
                          e.target.value = "";
                        }}
                      />
                      {(inputMode === "photo" || inputMode === "handwriting") && (
                        <div className="original-foot"><ShieldCheck size={15} />
                          <span>原稿由当前学习服务器识别，仅自己可见，30 天后清理</span>
                        </div>
                      )}
                      {ocr?.review && !steps.some(s => s.trim()) && (
                        <ReviewPrompt review={ocr.review} disabled={!!busy || atRevisionLimit}
                          onManual={() => { setOCR(null); setConfirmed(false); focusStep(0); }}
                          onChoose={value => {
                            const lines = value.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
                            setSteps(lines);
                            setDirty(true);
                            setConfirmed(false);
                            setOCR({...ocr, review: undefined, steps: lines, text: value,
                              note: ocr.review?.fragment ? "仅采用可见片段，请补全缺失符号后再确认。" : "已采用候选，请对照原图修改后再确认。"});
                            focusStep(0);
                          }} />
                      )}
                      {ocr?.mode === "formula" && (
                        <FormulaPreview text={ocr.steps.length > 1 ? steps.join("\n") : steps[0]} original={ocr.text} alternate={ocr.case_alternative}
                          disabled={!!busy || atRevisionLimit}
                          onChoose={text => { updateStep(0, text); setConfirmed(false); }} />
                      )}
                      {ocr && !ocr.review && (
                        <div className="ocr-note">
                          <ScanLine size={16} />
                          <div>
                            <strong>{ocr.steps.length ? (ocr.mode === "formula" ? "公式识别完成，请先核对" : "文字识别完成，请先核对") : "未读到内容，请重新框选或手动输入"}</strong>
                            <p>{ocr.note}</p>
                            {ocr.warnings?.map((warning) => (
                              <p className="warning-text" key={warning}>{warning}</p>
                            ))}
                            {!!ocr.alternatives?.length && !ocr.case_alternative && (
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
                      <div className="writing-hint">
                        <label htmlFor="work-step-0">
                          {image ? "核对并修改识别步骤" : inputMode === "sample" ? "找出错例中的问题" :
                            inputMode !== "text" ? "也可以直接输入文字" : "写下你的算式或答案"}
                        </label>
                        {!atRevisionLimit && inputMode !== "sample" &&
                          (dirty || !session || session.diagnosis.status === "in_progress") &&
                          <button type="button" disabled={!!busy} onClick={() => showGuide.current?.("result")}>
                            {exercise.kind === "assumption" ? "整理判断" : "填格作答"} <ChevronRight size={15} />
                          </button>}
                      </div>
                      <div className="step-list">
                        {steps.map((step, index) => {
                          const result = session?.diagnosis.steps[index];
                          const valid = (changedAt === -1 || index < changedAt) && result?.text === step;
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
                                    ref={box => { stepFields.current[index] = box; }}
                                    id={"work-step-" + index}
                                    spellCheck={false}
                                    autoCapitalize="off"
                                    autoComplete="off"
                                    enterKeyHint="next"
                                    onFocus={() => { activeStep.current = index; }}
                                    onKeyDown={event => {
                                      if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing
                                          || event.keyCode === 229) return;
                                      event.preventDefault();
                                      if (index + 1 < steps.length) focusStep(index + 1);
                                      else if (steps.length < 30) appendStep();
                                    }}
                                    placeholder={writingCue(exercise.kind, exercise.goal, index)}
                                    onChange={(e) =>
                                      updateStep(index, e.target.value)
                                    }
                                    rows={index === 0 || step.length > 25 ? 2 : 1}
                                    disabled={!!busy || atRevisionLimit}
                                  />
                                  {steps.length > 1 && !atRevisionLimit && (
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
                                {uploadId && !atRevisionLimit && !!step && <FixSymbol key={step} value={step} disabled={!!busy}
                                  readCrop={session ? undefined : readCrop}
                                  onChange={value=>{updateStep(index,value);focusStep(index);}}/>}
                                {valid && (
                                  <div className={"step-verdict " + state} role="status">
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
                      {!atRevisionLimit && <MathKeys
                        field={() => stepFields.current[writingIndex()]}
                        onEdit={text => updateStep(writingIndex(), text)}
                        prefix={exercise.kind === "assumption" ? undefined : exercise.goal}
                        disabled={!!busy} />}
                      <div className="writing-more">
                        <button className="add-step" disabled={!!busy || atRevisionLimit || steps.length >= 30}
                          onClick={appendStep}>
                          <Plus size={16} /> 再写一步
                        </button>
                        <button className="text-button" disabled={!!busy} onClick={() => showGuide.current?.()}>
                          <Lightbulb size={16} /> 不会起步
                        </button>
                      </div>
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
                        {(session || atRevisionLimit) && <span>
                          {atRevisionLimit ? "已达 100 次修订上限，原推导保留在学习记录中。" : session
                            ? `已保存 · ${session.revision_count} 次修订${dirty ? " · 有未核验修改" : ""}`
                            : ""}
                        </span>}
                        {atRevisionLimit ? (
                          <button className="button primary" disabled={!!busy} onClick={()=>start(selected,examReturn)}>重练原题</button>
                        ) : <button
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
                        </button>}
                        {!dirty && session && session.diagnosis.status !== "verified" && (
                          <button className="solve-return" disabled={!!busy} onClick={() => showGuide.current?.()}>
                            {session.diagnosis.first_issue !== null
                              ? "查看第 " + (session.diagnosis.first_issue + 1) + " 步的指引"
                              : "这一步通过了，继续看指引"}
                          </button>
                        )}
                      </div>
                      {(!session || dirty) && inputMode !== "sample" && !atRevisionLimit &&
                        steps.some(s => s.trim()) && (!uploadId || confirmed) &&
                        <AnalyzeOnSubmit steps={steps} disabled={!!busy} onConfirm={() => diagnose(false,true)} />}
                      {session?.diagnosis.coach && !dirty && <MethodCheck key={session.id+":"+session.revision_count}
                        session={session} coach={session.diagnosis.coach} busy={!!busy} onAction={respond}
                        edit={()=>focusStep(Math.max(0,steps.length-1))}/>}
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
                      {session && !dirty && inputMode !== "sample" && (
                        <LazyContent><AiReview source="session" key={session.id + ':' + session.revision_count}
                          id={session.id} version={session.revision_count}
                          onLocate={atRevisionLimit ? undefined : focusStep}
                          pending={analysis?.id === session.id && analysis.version === session.revision_count ? analysis : undefined}/></LazyContent>
                      )}
                      {!session && (inputMode === "text" || inputMode === "sample") && (
                        <div className="writing-example">
                          <p>{inputCue(exercise.kind, exercise.goal)}</p>
                          <button
                            className="text-button"
                            disabled={!!busy || !!session}
                            onClick={() => {
                              const showSample = async () => {
                                setGuideVisit(n => n + 1);
                                scratch.setForm({first:'',entries:{},choice:null,width:0,panel:null});
                                setSteps(exercise.sample_steps);
                                setInputMode("sample");
                                setDirty(true);
                              };
                              if (steps.some(s => s.trim()) || scratch.started) {
                                setConfirm({title:"用错例替换当前推导？", localSwitch:true,
                                  text:"示例会替换编辑区的推导和填格。已保存的文字草稿仍可从首页恢复。", action:showSample});
                              } else void showSample();
                            }}
                          >
                            先体验一个教学示例 <ArrowRight size={14} />
                          </button>
                          {inputMode === "sample" && (
                            <p className="sample-label">
                              这是含有错误的教学示例，请找出并修正。
                            </p>
                          )}
                        </div>
                      )}
                    </section>
                    <div className="work-support">
                      <LazyContent>
                        <ProblemGuide draftStatus={scratch.started ? scratch.status : ''} form={scratch.form} setForm={scratch.setForm} ref={guideReady} key={guideVisit + "-" + exercise.id + "-" + (uploadId ?? "text")}
                          exercise={exercise} steps={steps} diagnosis={session?.diagnosis ?? null}
                          dirty={dirty} busy={!!busy || atRevisionLimit} sample={inputMode === "sample"}
                          pendingPhoto={!!uploadId && !confirmed}
                          write={next => { setSteps(next); setDirty(true); }}/>
                      </LazyContent>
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
                          "coach-summary " + (dirty ? "" : session?.diagnosis.status || "")
                        }
                      >
                        <span className="eyebrow">
                          {!session
                            ? "准备好了就开始"
                            : dirty
                              ? "新思路，值得再核验"
                              : session.diagnosis.status === "verified"
                                ? (session.diagnosis.coach?.process==="supported" ? "关键步骤已核对" : "结果已核对")
                                : session.diagnosis.status === "in_progress" ? (session.diagnosis.steps.some((s) => s.status === "verified") ? "这一步成立" : "还有推导没写") : "先关注这一步"}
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
                            ? "还没想好第一步？点题目下方的“带我起步”，也可以先试一道同类题。"
                            : dirty ? "本次修改还没核验，请确认前后几步仍然一致。"
                            : session.diagnosis.status === "in_progress" ? (session.diagnosis.steps.some((s) => s.status === "verified") ? "已写的步骤成立。回到做题指引，看看下一步怎么推，或整理你的结果。" : "过程说明已记录。请继续写出第一步等式或结果，我会逐行核验。")
                            : session.diagnosis.status === "uncertain"
                              ? "证据不足时，我会保留判断。先确认原稿与输入是否一致。"
                              : session.diagnosis.status === "verified"
                                ? "换一组数字，独立试试，看看是否真的掌握了。"
                                : "不用推翻所有步骤，先核对眼前的这一处。"}
                        </p>
                      </div>
                      <div className="work-reference">
                        <button className="text-button" onClick={() => openLesson(exercise.concept_id)}><BookOpen size={16} />回到概念讲解</button>
                      {session && session.input_mode !== 'sample' && session.diagnosis.status !== 'verified' && (
                        <button className="text-button" disabled={!!busy} onClick={() => navigate("exam", {
                          tab:"map", id:exercise.concept_id, fromWork:{kind:'session',id:session.id,focusIssue:true}
                        })}><GitBranch size={16}/>追溯前置知识</button>
                      )}
                      </div>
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
                            {activeVariant.teaching_example && "教学示例 · "}{activeVariant.is_retest ? "三日复测" : "独立变式"}
                          </span>
                          <span>已尝试 {activeVariant.attempts} 次</span>
                        </div>
                        <h2>{activeVariant.title}</h2>
                        <p>{activeVariant.instruction}</p>
                        <MathBlock value={activeVariant.latex} />
                        {variantLocked(activeVariant) ? <div role="status">
                          <p>已达到 30 次作答上限。重练原题通过后，可以再生成一道独立练习。</p>
                          <button className="button primary" disabled={!!busy}
                            onClick={()=>start(activeVariant.exercise_id,examReturn)}>重练原题</button>
                        </div> : <form onSubmit={submitAnswer}>
                          <label htmlFor="variant-answer">你的答案</label>
                          <input
                            id="variant-answer"
                            autoComplete="off"
                            value={answer}
                            maxLength={800}
                            onChange={(e) => {
                              const value = e.target.value;
                              setAnswer(value);
                              const result = variantEdit.current?.save(value || undefined);
                              if (result === "unavailable") variantDrafts.current.set(activeVariant.id,value);
                              else variantDrafts.current.delete(activeVariant.id);
                              setVariantSaved(result === "conflict" ? "其他页面已更改答案，本页暂未保存"
                                : result !== "saved" ? "草稿未保存，请勿离开" : value ? "已自动保存到本机" : "");
                            }}
                            placeholder="填写数值、分数或 [[第一行],[第二行]]"
                            disabled={activeVariant.completed || !!busy}
                          />
                          {variantSaved && <small className="practice-save" role="status">{variantSaved}</small>}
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
                        </form>}
                        {answerResult && !variantLocked(activeVariant) && (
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
                            {activeVariant.teaching_example ? "本题来自教学示例，保留记录，不计入学习进度。" : activeVariant.first_correct
                              ? activeVariant.is_retest ? "本题计入「复测首答正确」。" : "本题计入「独立首答正确」。"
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
                              {item.teaching_example && "教学示例 · "}{item.is_retest ? "三日复测" : "独立变式"}
                            </span>
                            <span
                              className={
                                "status-badge " +
                                (item.completed ? "verified" : "in_progress")
                              }
                            >
                              {item.completed
                                ? "已完成"
                                : variantLocked(item) ? "次数已用完" : item.attempts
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
                                : variantLocked(item) ? "重练原题后可再生成独立练习" : "先自己完成，再核验结果"}
                          </p>
                          <button
                            className="button secondary full"
                            onClick={() => openVariant(item)}
                          >
                            {item.completed || variantLocked(item) ? "查看本题记录" : item.is_retest ? "继续复测" : "开始独立练习"}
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
                                  const version = workVersion.current;
                                  const navigation = navigationVersion.current;
                                  const retry = await api<Variant>(`/variants/${item.id}/retest`, "POST", {});
                                  if (version !== workVersion.current) return;
                                  if (navigation === navigationVersion.current) openVariant(retry);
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
                  {stats && <LearningEvidence stats={stats}/>}
                  <div className="history-summary">
                    <section className="panel weekly-panel">
                      <div className="section-heading">
                        <div>
                          <h2>最近七天</h2>
                          <p>{stats?.excludes_samples ? "按创建日期统计自主练习，不含教学示例" : "按创建日期统计练习"}</p>
                        </div>
                        <span className="problem-tag">
                          {stats?.week.reduce((total,day)=>total+day.count,0) || 0} 份记录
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
                              {record.total_hints ?? record.max_hint} 次 / {record.revision_count} 次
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
                                      drafts.remove(workKey(record.exercise_id,record.id));
                                      for (const v of variants) if (v.session_id===record.id) drafts.remove("independent:"+v.id);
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
            ? (ocrMode === "formula" ? "公式识别中，请保留页面…" : "正在识别，请稍候…")
            : busy === "diagnose"
              ? "正在核对步骤…"
              : "正在处理…"}
        </div>
      )}
      {ready && user && <TutorDock key={user.id} archiveKey={drafts.chatPrefix} hidden={sidebar || page==='practice'}
        topic={page==='workspace' && exercise
          ? exerciseTopic(exercise,steps,!!uploadId && !confirmed,guideVisit,uploadId) : undefined}/>}
      {sourceModal}
      {settings && (
        <Modal title="账号与设置" close={() => setSettings(false)}>
          <div className="settings-section">
            <h3>学习账号</h3>
            {user && (
              <div className="avatar-editor">
                <Avatar name={user.name} url={avatarUrl} />
                <div className="avatar-editor-copy">
                  <strong>头像</strong>
                  <small>上传到本账号，居中裁切。PNG、JPEG 或 WebP，最大 5 MB。</small>
                </div>
                <div className="button-row">
                  <button
                    type="button"
                    className="button secondary"
                    disabled={!!busy}
                    onClick={() => avatarInput.current?.click()}
                  >
                    <Upload size={15} />
                    上传头像
                  </button>
                  {user.has_avatar && (
                    <button
                      type="button"
                      className="button secondary"
                      disabled={!!busy}
                      onClick={() => void removeAvatar()}
                    >
                      移除
                    </button>
                  )}
                </div>
                <input
                  ref={avatarInput}
                  type="file"
                  accept="image/png,image/jpeg,image/webp"
                  hidden
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    e.target.value = "";
                    if (file) void uploadAvatar(file);
                  }}
                />
              </div>
            )}
            {needsServer ? <p className="subtle">请先连接下方的学习服务，再登录或注册。</p> : user && !user.guest ? (
              <div className="registered-user">
                <Avatar name={user.name} url={avatarUrl} />
                <div>
                  <strong>{user.name}</strong>
                  <small>@{user.username}</small>
                  <small>退出会清除本机草稿与 AI 对话，已同步的云端记录保留</small>
                </div>
                <button
                  className="button secondary"
                  disabled={!!busy}
                  onClick={() =>
                    void run("logout", async () => {
                      await api("/auth/logout", "POST", {});
                      drafts.clean(true);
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
                  {startupFailure === "expired" ? (
                    <button disabled={!!busy} onClick={() => void run("guest", async () => {
                      await startGuest();
                      window.location.reload();
                    })}>以新访客继续</button>
                  ) : <button
                    className={authMode === "register" ? "active" : ""}
                    onClick={() => setAuthMode("register")}
                  >
                    注册并保留记录
                  </button>}
                  <button
                    className={authMode === "login" ? "active" : ""}
                    onClick={() => setAuthMode("login")}
                  >
                    登录已有账号
                  </button>
                </div>
                <p className="subtle">
                  {startupFailure === "expired"
                    ? "登录已过期。请登录原账号恢复记录，也可以选择新访客，从空白空间开始。原账号数据仍按保留期保存。"
                    : "访客记录保存在当前浏览器身份下。注册后可在其他设备登录查看。"}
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
            <h3>学习服务</h3>
            <p className="subtle">
              {bundledApp ? "可使用云端，也可以填写电脑启动脚本显示的局域网地址。" : "留空使用当前网站。"}
              切换服务后需要重新登录。
            </p>
            <form onSubmit={saveServer}>
              <label htmlFor="server-url">后端服务地址</label>
              {fillCloud}
              <div className="inline-form">
                <input
                  id="server-url"
                  disabled={!!busy}
                  value={server}
                  onChange={(e) => setServer(e.target.value)}
                  placeholder={bundledApp ? "http://192.168.1.10:8765" : "留空使用当前网站"}
                />
                <button className="button secondary" type="submit" disabled={!!busy}>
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
                    ? (health.providers.formula_ocr_isolated ? "按需启动" : "已安装")
                    : "未启用"}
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
              图片识别由当前学习服务器处理。数学规则可独立核验，云端 AI 讲解需单独确认。
            </p>
          </div>
          {user && (
            <div className="settings-section">
              <h3>你的数据，你做主</h3>
              <p className="subtle">
                本站保留最近 30 天的原稿、答卷和学习记录。导出包含文字记录，原图可在原稿区保存。
              </p>
              <p className="subtle">
                「AI 辅助讲解」需单题确认。「AI 答疑」可自由提问或附带题目和文字步骤。
                主动发送时，所选内容和最近最多 4 轮问答会交给 UniPortAI 的 DeepSeek。
                不附原图，请先移除姓名、学号等信息。对话和输入草稿默认保存在本机，退出会清除本机副本。
                注册后可在「AI 答疑 → 历史对话」开启云同步。同步记录保留 30 天，可导出、删除或关闭并清空云端。
                第三方按其服务条款处理收到的文字。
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
                        drafts.clean(true);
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
              disabled={!!busy && !confirm.localSwitch}
              onClick={() => {
                if (confirm.localSwitch) {
                  // resetWork advances workVersion before any pending response can be applied.
                  void confirm.action();
                  setConfirm(null);
                  return;
                }
                void run("confirm", async () => {
                  await confirm.action();
                  setConfirm(null);
                });
              }}
            >
              确认
            </button>
          </div>
        </Modal>
      )}
    </div>
    </ChatSyncProvider>
  );
}
