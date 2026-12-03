export type User = {
  id: string;
  email: string;
  nickname: string;
};

export type RecoveryCodeResult = { recovery_code: string };
export type SignupResult = User & { recovery_code: string };

export const SUBJECTS = ["Python", "AI/ML", "Deep Learning", "RAG/LLM", "Computer Vision", "기타"] as const;
export type Subject = (typeof SUBJECTS)[number];

export type DocStatus = "processing" | "completed" | "failed";

export type DocumentItem = {
  id: string;
  title: string;
  file_type: "pdf" | "txt";
  subject: string;
  status: DocStatus;
  error_message: string | null;
  can_retry: boolean; // 실패했지만 원본이 남아 있어 '다시 시도' 가능
  chunk_count: number;
  concepts: string[];
  summary_status: SummaryStatus | null;
  created_at: string;
};

export type SummaryStatus = "processing" | "completed" | "failed";

export type DocumentDetail = DocumentItem & {
  summary: string | null;
  summary_error: string | null;
};

export type Difficulty = "easy" | "medium" | "hard";
export const DIFFICULTY_LABEL: Record<Difficulty, string> = { easy: "쉬움", medium: "보통", hard: "어려움" };

export type QuizItem = {
  id: string;
  document_id: string | null;
  title: string;
  difficulty: Difficulty;
  question_count: number;
  status: "generating" | "completed" | "failed";
  error: string | null;
  created_at: string;
};

export type QuizQuestion = {
  id: string;
  position: number;
  question_text: string;
  options: string[];
  concept: string;
};

export type QuizDetail = QuizItem & { questions: QuizQuestion[] };

export type AttemptSummary = {
  id: string;
  quiz_id: string;
  score: number;
  total: number;
  submitted_at: string;
};

export type ResultItem = {
  question_id: string;
  position: number;
  question_text: string;
  options: string[];
  concept: string;
  selected: number;
  correct_answer: number;
  is_correct: boolean;
  explanation: string | null;
  source: { document_title: string | null; page: number | null } | null;
};

export type AttemptResult = AttemptSummary & { items: ResultItem[] };

export type Note = {
  id: string;
  document_id: string | null;
  title: string;
  content: string;
  note_type: "summary" | "memo";
  created_at: string;
  updated_at: string;
};

export const MAX_NOTE_CHARS = 20000;

// 서버(max_upload_mb)와 동일하게 유지
export const MAX_UPLOAD_MB = 20;

export type Source = {
  document_id: string;
  title: string;
  page: number | null;
  snippet: string;
  score: number;
};

export type ChatStatus = "answered" | "no_evidence" | "no_documents";

export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  status: ChatStatus | null;
  sources: Source[];
};

export type SessionItem = {
  id: string;
  title: string;
  created_at: string;
  last_message_at: string;
};

export type ChatReply = {
  session_id: string;
  status: ChatStatus;
  answer: string;
  sources: Source[];
  top_score: number | null;
};

export const MAX_QUESTION_CHARS = 1000;

export type WrongNote = {
  question_id: string;
  quiz_id: string;
  quiz_title: string;
  document_id: string | null;
  question_text: string;
  options: string[];
  concept: string;
  correct_answer: number;
  explanation: string | null;
  source: { document_title: string | null; page: number | null } | null;
  last_selected: number;
  wrong_count: number;
  attempt_count: number;
  last_attempted_at: string;
  resolved: boolean;
};

export type WrongState = "open" | "resolved";

export type WrongNoteList = {
  counts: { open: number; resolved: number };
  concepts: string[];
  total: number;
  items: WrongNote[];
};

export type RetryResult = { score: number; total: number; items: ResultItem[] };

export type ConceptStat = {
  concept: string;
  attempts: number;
  correct: number;
  accuracy: number;
  last_attempted_at: string;
  weak: boolean;
  enough_data: boolean;
};

export type Stats = {
  overview: {
    total_answers: number;
    correct_answers: number;
    accuracy: number | null;
    quiz_attempts: number;
    documents: number;
    quizzes: number;
    open_wrong: number;
  };
  concepts: ConceptStat[];
  documents: { document_id: string | null; title: string; attempts: number; correct: number; accuracy: number }[];
  trend: { attempt_set_id: string; score: number; total: number; accuracy: number; submitted_at: string }[];
  thresholds: { weak_accuracy: number; weak_min_attempts: number; advice_min_answers: number };
};

export type Advice = {
  advice: { summary: string; weak_points: { concept: string; advice: string }[]; next_steps: string[] };
  generated_at: string;
  answers_at_generation: number;
  stale: boolean;
};
